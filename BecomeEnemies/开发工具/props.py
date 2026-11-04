import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dump_upk import COOKED, Reader, load  # noqa: E402


def open_pkg(pkg):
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
        r.i32(); r.i32()
        cn = nm(r.i32(), r.i32())
        outer = r.i32()
        on = nm(r.i32(), r.i32())
        imports.append((cn, outer, on))
    r = Reader(data, hdr["export_off"])
    exports = []
    for _ in range(hdr["export_count"]):
        cls = r.i32(); r.i32()
        outer = r.i32()
        on = nm(r.i32(), r.i32())
        r.i32(); r.u64()
        size = r.i32()
        off = r.i32() if size > 0 else 0
        r.u32()
        cnt = r.i32()
        r.p += cnt * 4 + 16
        r.u32()
        exports.append((cls, outer, on, size, off))

    def full(idx):
        if idx > 0:
            _, outer, on, _, _ = exports[idx - 1]
            return (full(outer) + "." if outer else "") + on
        if idx < 0:
            _, outer, on = imports[-idx - 1]
            return (full(outer) + "." if outer else "") + on
        return "None"

    def cls_name(idx):
        if idx > 0:
            return exports[idx - 1][2]
        if idx < 0:
            return imports[-idx - 1][2]
        return "Class"

    def nested(start, end, depth=0):
        """嵌套的非原生结构体也是带标签的属性列表，以 None 结尾。解析失败返回 None。"""
        try:
            out = parse(start, end, depth + 1)
        except Exception:  # noqa: BLE001
            return None
        return "{" + ", ".join(f"{n}{'' if i == 0 else f'[{i}]'}={v}" for n, i, _, v in out) + "}"

    def struct_array(start, end, n, depth):
        """结构体数组：每个元素都是以 None 结尾的带标签属性列表。"""
        if depth >= 6 or n <= 0:
            return None
        items = []
        pos = start
        try:
            for _ in range(n):
                out, pos = parse_at(pos, end, depth + 1)
                items.append("{" + ", ".join(f"{a}{'' if i == 0 else f'[{i}]'}={v}" for a, i, _, v in out) + "}")
        except Exception:  # noqa: BLE001
            return None
        return "[" + ", ".join(items) + "]" if pos == end else None

    def parse_at(start, end, depth):
        r = Reader(data, start)
        out = []
        while r.p < end:
            name = nm(r.i32(), r.i32())
            if name == "None":
                return out, r.p
            typ = nm(r.i32(), r.i32())
            sz = r.i32()
            r.i32()
            if typ == "BoolProperty":
                r.p += 1
                out.append((name, 0, typ, data[r.p - 1] != 0))
                continue
            if typ in ("StructProperty", "ByteProperty"):
                r.i32(); r.i32()
            raw_at = r.p
            r.p += sz
            out.append((name, 0, typ, value_of(typ, raw_at, sz, depth)))
        raise ValueError("no None terminator")

    def value_of(typ, at, sz, depth):
        raw = data[at:at + sz]
        if typ in ("ObjectProperty", "ClassProperty", "ComponentProperty"):
            return full(struct.unpack_from("<i", raw)[0])
        if typ == "NameProperty":
            return nm(*struct.unpack_from("<ii", raw))
        if typ == "FloatProperty":
            return round(struct.unpack_from("<f", raw)[0], 3)
        if typ == "IntProperty":
            return struct.unpack_from("<i", raw)[0]
        if typ == "ByteProperty":
            return nm(*struct.unpack_from("<ii", raw)) if sz == 8 else raw[0]
        if typ == "ArrayProperty":
            n = struct.unpack_from("<i", raw)[0]
            if (sz - 4) == n * 4 and n > 0:
                return [full(struct.unpack_from("<i", raw, 4 + 4 * k)[0]) for k in range(n)]
            return struct_array(at + 4, at + sz, n, depth) or f"<array n={n} bytes={sz}>"
        if typ == "StructProperty":
            return nested(at, at + sz, depth) or f"<struct {sz}b>"
        return f"<{typ} {sz}b>"

    def props(i):
        cls, outer, on, size, off = exports[i]
        return parse(off + 4, off + size, 0)

    def parse(start, end, depth):
        r = Reader(data, start)
        out = []
        while r.p < end:
            name = nm(r.i32(), r.i32())
            if name == "None":
                break
            typ = nm(r.i32(), r.i32())
            sz = r.i32()
            idx = r.i32()
            extra = ""
            if typ == "BoolProperty":
                val = data[r.p] != 0
                r.p += 1
                out.append((name, idx, typ, val))
                continue
            if typ == "StructProperty":
                extra = nm(r.i32(), r.i32())
            if typ == "ByteProperty":
                extra = nm(r.i32(), r.i32())
            raw = data[r.p:r.p + sz]
            raw_at = r.p
            r.p += sz
            if typ == "ObjectProperty" or typ == "ClassProperty" or typ == "ComponentProperty":
                val = full(struct.unpack_from("<i", raw)[0])
            elif typ == "NameProperty":
                val = nm(*struct.unpack_from("<ii", raw))
            elif typ == "FloatProperty":
                val = round(struct.unpack_from("<f", raw)[0], 3)
            elif typ == "IntProperty":
                val = struct.unpack_from("<i", raw)[0]
            elif typ == "ByteProperty" and sz == 8:
                val = nm(*struct.unpack_from("<ii", raw))
            elif typ == "ArrayProperty":
                n = struct.unpack_from("<i", raw)[0]
                if (sz - 4) == n * 4 and n > 0:
                    ints = [struct.unpack_from("<i", raw, 4 + 4 * k)[0] for k in range(n)]
                    if all(-len(imports) <= v <= len(exports) for v in ints):
                        val = [full(v) for v in ints]
                    else:
                        val = [round(struct.unpack_from("<f", raw, 4 + 4 * k)[0], 3) for k in range(n)]
                elif (sz - 4) == n * 8 and n > 0 and all(
                    0 <= struct.unpack_from("<i", raw, 4 + 8 * k)[0] < len(names) for k in range(n)
                ):
                    val = [nm(*struct.unpack_from("<ii", raw, 4 + 8 * k)) for k in range(n)]
                else:
                    val = struct_array(raw_at + 4, raw_at + sz, n, depth) or f"<array n={n} bytes={sz}>"
            elif typ == "StructProperty" and extra in ("Vector", "Rotator") and sz == 12:
                a, b2, c = struct.unpack_from("<iii" if extra == "Rotator" else "<fff", raw)
                val = f"{extra}({a:.6g}, {b2:.6g}, {c:.6g})"
            elif typ == "StructProperty" and depth < 4:
                val = nested(raw_at, raw_at + sz, depth) or f"<{typ} {extra} {sz}b>"
            else:
                val = f"<{typ} {extra} {sz}b>"
            out.append((name, idx, typ, val))
        return out

    return exports, full, cls_name, props


if __name__ == "__main__":
    pkg, cls_pat, path_pat = sys.argv[1], sys.argv[2], sys.argv[3]
    exports, full, cls_name, props = open_pkg(pkg)
    for i, (cls, outer, on, size, off) in enumerate(exports):
        if re.search(cls_pat, cls_name(cls)) and re.search(path_pat, full(i + 1)):
            print(f"== {cls_name(cls)} {full(i + 1)}")
            try:
                for name, idx, typ, val in props(i):
                    print(f"   {name}{'' if idx == 0 else f'[{idx}]'} = {val}")
            except Exception as e:  # noqa: BLE001
                print("   !", e)
