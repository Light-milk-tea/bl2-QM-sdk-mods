import struct
import sys
from pathlib import Path

from dump_upk import COOKED, Reader, lzo1x_decompress


def _head(path: Path, need: int = 4 << 20) -> bytes | None:
    """The package's uncompressed start (enough for the header and name table)."""
    with open(path, "rb") as f:
        raw = f.read(min(path.stat().st_size, 64 << 20))
    if struct.unpack_from("<I", raw, 0)[0] != 0x9E2A83C1:
        return None
    if struct.unpack_from("<I", raw, 4)[0] == 0x20000:
        cr = Reader(raw)
        cr.u32(); cr.i32(); cr.i32()
        total = cr.i32()
        blocks = []
        left = total
        while left > 0:
            bc = cr.i32(); bu = cr.i32()
            blocks.append((bc, bu)); left -= bu
        pos = cr.p
        out = bytearray()
        for bc, bu in blocks:
            out += lzo1x_decompress(raw[pos:pos + bc], bu)
            pos += bc
            if len(out) >= need:
                break
        return bytes(out)
    return raw


def names(path: Path) -> list[str]:
    data = _head(path)
    if data is None:
        return []
    r = Reader(data)
    r.u32(); r.u16(); r.u16(); r.i32()
    r.fstring()
    r.u32()
    count = r.i32()
    off = r.i32()
    r.i32(); r.i32(); r.i32(); r.i32(); r.i32()
    r.i32(); r.i32(); r.i32(); r.i32()
    r.p += 16
    gens = r.i32()
    r.p += gens * 12
    r.i32(); r.i32()
    comp = r.u32()
    nchunks = r.i32()
    if nchunks:
        chunks = [(r.i32(), r.i32(), r.i32(), r.i32()) for _ in range(nchunks)]
        u_off, u_size, c_off, c_size = chunks[0]
        raw = path.read_bytes()
        cr = Reader(raw, c_off)
        cr.u32(); cr.i32(); cr.i32(); cr.i32()
        blocks = []
        left = u_size
        while left > 0:
            bc = cr.i32(); bu = cr.i32()
            blocks.append((bc, bu)); left -= bu
        pos = cr.p
        body = bytearray()
        for bc, bu in blocks:
            body += lzo1x_decompress(raw[pos:pos + bc], bu)
            pos += bc
        data = bytes(data[:u_off]) + bytes(body)
    r = Reader(data, off)
    out = []
    try:
        for _ in range(count):
            out.append(r.fstring())
            r.u64()
    except Exception:
        pass
    return out


if __name__ == "__main__":
    want = [w.lower() for w in sys.argv[1:]]
    for p in sorted(COOKED.glob("*.upk")):
        try:
            ns = names(p)
        except Exception as e:
            print("ERR", p.name, e)
            continue
        hits = [n for n in ns if any(w in n.lower() for w in want)]
        if hits:
            print(p.name, p.stat().st_size // 1024, "KB", hits[:12])
