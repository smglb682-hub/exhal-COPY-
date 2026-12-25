#!/usr/bin/env python3
"""exhal - decompressor for Kirby's Avalanche (SNES) graphics/data.

Usage: exhal romfile offset outfile      (offset: 0xB00C4 or decimal)

The game does NOT use HAL's usual Kirby compression. Stream format:
  00        end of data
  01..7F    copy that many literal bytes from the stream
  80..FF d  copy (ctrl & 0x7F) + 3 bytes from d + 1 bytes back (may overlap)
"""
import sys

MAX_OUTPUT = 0x10000


def decompress(data, offset=0):
    """Return (decompressed bytes, compressed size). Raise ValueError if invalid."""
    out = bytearray()
    pos = offset
    try:
        if pos < 0:
            raise ValueError("negative offset")
        while True:
            ctrl = data[pos]
            pos += 1
            if ctrl == 0:
                return bytes(out), pos - offset
            if ctrl < 0x80:
                if pos + ctrl > len(data):
                    raise IndexError
                out += data[pos:pos + ctrl]
                pos += ctrl
            else:
                dist = data[pos] + 1
                pos += 1
                if dist > len(out):
                    raise ValueError("back-reference before start of data")
                for _ in range((ctrl & 0x7F) + 3):
                    out.append(out[-dist])
            if len(out) > MAX_OUTPUT:
                raise ValueError("output exceeds 64 KB")
    except IndexError:
        raise ValueError("data ends before the end marker") from None


def main(argv):
    if len(argv) != 3:
        sys.exit("Usage: exhal romfile offset outfile")
    romfile, offset_text, outfile = argv
    try:
        offset = int(offset_text, 0)
        with open(romfile, "rb") as f:
            out, size = decompress(f.read(), offset)
        with open(outfile, "wb") as f:
            f.write(out)
    except (ValueError, OSError) as e:
        sys.exit(f"exhal: error: {e}")
    print(f"Compressed: {size} bytes, decompressed: {len(out)} bytes -> {outfile}")


if __name__ == "__main__":
    main(sys.argv[1:])
