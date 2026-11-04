import struct
import sys
from pathlib import Path

COOKED = Path(r"C:\downloadapps\sssteam\steamapps\common\Borderlands 2\WillowGame\CookedPCConsole")
OUT = Path(__file__).resolve().parent


def lzo1x_decompress(src: bytes, out_len: int) -> bytes:
    dst = bytearray()
    ip = 0

    def ext(base: int) -> int:
        nonlocal ip
        t = base
        while src[ip] == 0:
            t += 255
            ip += 1
        t += src[ip]
        ip += 1
        return t

    def copy_match(m_pos: int, n: int) -> None:
        for _ in range(n):
            dst.append(dst[m_pos])
            m_pos += 1

    state = "loop"
    t = 0
    if src[0] > 17:
        t = src[0] - 17
        ip = 1
        if t < 4:
            state = "match_next"
        else:
            dst += src[ip:ip + t]
            ip += t
            state = "first_literal_run"

    while True:
        if state == "loop":
            t = src[ip]
            ip += 1
            if t >= 16:
                state = "match"
                continue
            if t == 0:
                t = ext(15)
            dst += src[ip:ip + t + 3]
            ip += t + 3
            state = "first_literal_run"
            continue
        if state == "first_literal_run":
            t = src[ip]
            ip += 1
            if t >= 16:
                state = "match"
                continue
            m_pos = len(dst) - (1 + 0x0800) - (t >> 2) - (src[ip] << 2)
            ip += 1
            copy_match(m_pos, 3)
            state = "match_done"
            continue
        if state == "match":
            if t >= 64:
                m_pos = len(dst) - 1 - ((t >> 2) & 7) - (src[ip] << 3)
                ip += 1
                copy_match(m_pos, (t >> 5) - 1 + 2)
            elif t >= 32:
                t &= 31
                if t == 0:
                    t = ext(31)
                m_pos = len(dst) - 1 - ((src[ip] | (src[ip + 1] << 8)) >> 2)
                ip += 2
                copy_match(m_pos, t + 2)
            elif t >= 16:
                m_pos = len(dst) - ((t & 8) << 11)
                t &= 7
                if t == 0:
                    t = ext(7)
                m_pos -= (src[ip] | (src[ip + 1] << 8)) >> 2
                ip += 2
                if m_pos == len(dst):
                    break
                m_pos -= 0x4000
                copy_match(m_pos, t + 2)
            else:
                m_pos = len(dst) - 1 - (t >> 2) - (src[ip] << 2)
                ip += 1
                copy_match(m_pos, 2)
            state = "match_done"
            continue
        if state == "match_done":
            t = src[ip - 2] & 3
            if t == 0:
                state = "loop"
                continue
            state = "match_next"
            continue
        if state == "match_next":
            dst += src[ip:ip + t]
            ip += t
            t = src[ip]
            ip += 1
            state = "match"
            continue
    if len(dst) != out_len:
        raise ValueError(f"lzo size mismatch {len(dst)} != {out_len}")
    return bytes(dst)


class Reader:
    def __init__(self, data: bytes, pos: int = 0):
        self.d = data
        self.p = pos

    def i32(self):
        v = struct.unpack_from("<i", self.d, self.p)[0]
        self.p += 4
        return v

    def u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]
        self.p += 4
        return v

    def u16(self):
        v = struct.unpack_from("<H", self.d, self.p)[0]
        self.p += 2
        return v

    def u64(self):
        v = struct.unpack_from("<Q", self.d, self.p)[0]
        self.p += 8
        return v

    def fstring(self):
        n = self.i32()
        if n == 0:
            return ""
        if n > 0:
            s = self.d[self.p:self.p + n - 1].decode("latin-1")
            self.p += n
        else:
            n = -n
            s = self.d[self.p:self.p + 2 * n - 2].decode("utf-16-le")
            self.p += 2 * n
        return s


def whole_decompress(raw: bytes) -> bytes:
    cr = Reader(raw)
    cr.u32()
    cr.i32()
    cr.i32()
    total = cr.i32()
    blocks = []
    left = total
    while left > 0:
        bc = cr.i32()
        bu = cr.i32()
        blocks.append((bc, bu))
        left -= bu
    pos = cr.p
    out = bytearray()
    for bc, bu in blocks:
        out += lzo1x_decompress(raw[pos:pos + bc], bu)
        pos += bc
    return bytes(out)


def load(path: Path) -> tuple[dict, bytes]:
    raw = path.read_bytes()
    if struct.unpack_from("<I", raw, 4)[0] == 0x20000:
        raw = whole_decompress(raw)
    r = Reader(raw)
    assert r.u32() == 0x9E2A83C1
    ver = r.u16()
    lic = r.u16()
    hdr = {"ver": ver, "lic": lic}
    hdr["header_size"] = r.i32()
    hdr["folder"] = r.fstring()
    hdr["pkg_flags"] = r.u32()
    hdr["name_count"] = r.i32()
    hdr["name_off"] = r.i32()
    hdr["export_count"] = r.i32()
    hdr["export_off"] = r.i32()
    hdr["import_count"] = r.i32()
    hdr["import_off"] = r.i32()
    hdr["depends_off"] = r.i32()
    r.i32(); r.i32(); r.i32(); r.i32()
    r.p += 16
    gens = r.i32()
    r.p += gens * 12
    r.i32(); r.i32()
    comp_flags = r.u32()
    nchunks = r.i32()
    chunks = [(r.i32(), r.i32(), r.i32(), r.i32()) for _ in range(nchunks)]
    if not chunks:
        return hdr, raw
    total = max(u_off + u_size for u_off, u_size, _, _ in chunks)
    data = bytearray(total)
    data[:chunks[0][0]] = raw[:chunks[0][0]]
    for u_off, u_size, c_off, c_size in chunks:
        cr = Reader(raw, c_off)
        cr.u32()
        cr.i32()
        cr.i32()
        cr.i32()
        blocks = []
        left = u_size
        while left > 0:
            bc = cr.i32()
            bu = cr.i32()
            blocks.append((bc, bu))
            left -= bu
        pos = cr.p
        out = u_off
        for bc, bu in blocks:
            if comp_flags == 2:
                chunk = lzo1x_decompress(raw[pos:pos + bc], bu)
            else:
                raise ValueError(f"unsupported compression {comp_flags}")
            data[out:out + bu] = chunk
            out += bu
            pos += bc
    return hdr, bytes(data)


def dump(pkg: str) -> None:
    hdr, data = load(COOKED / f"{pkg}.upk")
    r = Reader(data, hdr["name_off"])
    names = []
    for _ in range(hdr["name_count"]):
        names.append(r.fstring())
        r.u64()

    def nm(idx, num):
        s = names[idx]
        return s if num == 0 else f"{s}_{num - 1}"

    r = Reader(data, hdr["import_off"])
    imports = []
    for _ in range(hdr["import_count"]):
        cp = nm(r.i32(), r.i32())
        cn = nm(r.i32(), r.i32())
        outer = r.i32()
        on = nm(r.i32(), r.i32())
        imports.append((cn, outer, on))

    r = Reader(data, hdr["export_off"])
    exports = []
    for _ in range(hdr["export_count"]):
        cls = r.i32()
        sup = r.i32()
        outer = r.i32()
        on = nm(r.i32(), r.i32())
        r.i32()
        r.u64()
        size = r.i32()
        off = r.i32() if size > 0 else 0
        if size <= 0:
            pass
        r.u32()
        cnt = r.i32()
        r.p += cnt * 4
        r.p += 16
        r.u32()
        exports.append((cls, outer, on, size, off))

    def full(idx):
        if idx > 0:
            _, outer, on, _, _ = exports[idx - 1]
            return (full(outer) + "." if outer else "") + on
        if idx < 0:
            _, outer, on = imports[-idx - 1]
            return (full(outer) + "." if outer else "") + on
        return ""

    def cls_name(idx):
        if idx > 0:
            return exports[idx - 1][2]
        if idx < 0:
            return imports[-idx - 1][2]
        return "Class"

    with open(OUT / f"{pkg}.txt", "w", encoding="utf-8") as f:
        for i, (cls, outer, on, size, off) in enumerate(exports):
            f.write(f"{cls_name(cls)} {pkg}.{full(i + 1)}\n")
    (OUT / f"{pkg}.bin").write_bytes(data)
    print(pkg, hdr["ver"], hdr["lic"], len(exports), "exports")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        dump(p)
