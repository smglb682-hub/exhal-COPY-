#!/usr/bin/env python3
"""inhal - compressor/injector for Kirby's Avalanche (SNES). Needs exhal.py.

Usage: inhal [-fast] infile romfile offset     insert into a ROM
       inhal [-fast] -n infile outfile         write to a new file
       -force  allow overwriting data past the original compressed block
"""
import os
import sys

from exhal import MAX_OUTPUT, decompress

MIN_MATCH, MAX_MATCH, WINDOW, MAX_LITERAL = 3, 130, 256, 127


def longest_match(data, pos):
    best_len, best_dist = 0, 0
    limit = min(MAX_MATCH, len(data) - pos)
    for dist in range(1, min(WINDOW, pos) + 1):
        n = 0
        while n < limit and data[pos + n] == data[pos + n - dist]:
            n += 1
        if n > best_len:
            best_len, best_dist = n, dist
            if n == limit:
                break
    return best_len, best_dist


def compress(data, fast=False):
    """fast = greedy parsing; default = smallest possible output (slower)."""
    size = len(data)
    steps = [None] * size  # (length, distance); distance 0 means literals
    if fast:
        pos = start = 0
        while pos < size:
            length, dist = longest_match(data, pos)
            if length >= MIN_MATCH:
                steps[pos] = (length, dist)
                pos += length
            else:
                run = 1
                while (run < MAX_LITERAL and pos + run < size
                       and longest_match(data, pos + run)[0] < MIN_MATCH):
                    run += 1
                steps[pos] = (run, 0)
                pos += run
    else:
        cost = [0] * (size + 1)
        for pos in range(size - 1, -1, -1):
            options = [(1 + n + cost[pos + n], n, 0)
                       for n in range(1, min(MAX_LITERAL, size - pos) + 1)]
            length, dist = longest_match(data, pos)
            options += [(2 + cost[pos + n], n, dist)
                        for n in range(MIN_MATCH, length + 1)]
            cost[pos], n, d = min(options)
            steps[pos] = (n, d)

    out = bytearray()
    pos = 0
    while pos < size:
        length, dist = steps[pos]
        if dist:
            out += bytes((0x80 | (length - MIN_MATCH), dist - 1))
        else:
            out.append(length)
            out += data[pos:pos + length]
        pos += length
    out.append(0)
    return bytes(out)


def inject(packed, romfile, offset, force):
    with open(romfile, "rb") as f:
        rom = bytearray(f.read())
    end = offset + len(packed)
    if offset < 0 or end > len(rom):
        raise ValueError("data does not fit inside the ROM at that offset")
    try:
        old_size = decompress(rom, offset)[1]
    except ValueError:
        old_size = 0
    extra = rom[offset + old_size:end]
    is_free = len(set(extra)) <= 1 and set(extra) <= {0x00, 0xFF}
    if not is_free and not force:
        raise ValueError(
            f"new data is {len(packed)} bytes but the block there is "
            f"{old_size}; it would overwrite other data (use -force to allow)")
    if offset >> 15 != (end - 1) >> 15:
        print("warning: data crosses a 32 KB LoROM bank boundary")
    rom[offset:end] = packed
    with open(romfile, "r+b") as f:
        f.write(rom)
    print(f"Inserted at 0x{offset:X} (original block: {old_size} bytes)")


def rejoin_names(args):
    """Repair file names with spaces that were typed without quotes."""
    names, offset = args[:-1], args[-1:]
    for i in range(1, len(names)):
        infile, romfile = " ".join(names[:i]), " ".join(names[i:])
        if os.path.isfile(infile) and os.path.isfile(romfile):
            return [infile, romfile] + offset
    return args


def main(argv):
    flags = {a.lower() for a in argv if a.lower() in ("-fast", "-n", "-force")}
    args = [a for a in argv if a.lower() not in flags]
    new_file = "-n" in flags
    if not new_file and len(args) > 3:
        args = rejoin_names(args)
    expected = 2 if new_file else 3
    if len(args) != expected:
        sys.exit(f"{__doc__}\ninhal: error: expected {expected} arguments, "
                 f"got {len(args)}: {args}\n"
                 'Put quotes around file names that contain spaces.')
    try:
        with open(args[0], "rb") as f:
            data = f.read()
        if len(data) > MAX_OUTPUT:
            raise ValueError("input is larger than 64 KB")
        packed = compress(data, "-fast" in flags)
        if decompress(packed)[0] != data:
            raise ValueError("internal round-trip check failed")
        print(f"{len(data)} -> {len(packed)} bytes")
        if new_file:
            with open(args[1], "wb") as f:
                f.write(packed)
        else:
            inject(packed, args[1], int(args[2], 0), "-force" in flags)
    except (ValueError, OSError) as e:
        sys.exit(f"inhal: error: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
