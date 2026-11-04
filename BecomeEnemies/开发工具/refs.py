"""粗看一个 UnrealScript 函数调用了哪些函数、用了哪些属性：扫它导出数据里的字节码引用。

用法：python refs.py 包名 函数路径正则
结果是启发式的（按字节码操作码猜），只用来判断“这个函数大概会去调谁”。
"""

import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dump_upk import COOKED, Reader, load  # noqa: E402

VIRTUAL = 0x1B
FINAL = 0x1C
NAME_CONST = 0x21
OBJ_TOKENS = {0x00: "局部", 0x01: "成员", 0x02: "默认", 0x48: "输出", 0x12: "类上下文"}


def open_pkg(pkg):
    hdr, data = load(COOKED / f"{pkg}.upk")
    r = Reader(data, hdr["name_off"])
    names = []
    for _ in range(hdr["name_count"]):
        names.append(r.fstring())
        r.u64()
    r = Reader(data, hdr["import_off"])
    imports = []
    for _ in range(hdr["import_count"]):
        r.i32(); r.i32()
        cn = names[r.i32()]; r.i32()
        outer = r.i32()
        on = names[r.i32()]; r.i32()
        imports.append((cn, outer, on))
    r = Reader(data, hdr["export_off"])
    exports = []
    for _ in range(hdr["export_count"]):
        cls = r.i32(); r.i32()
        outer = r.i32()
        on = names[r.i32()]; r.i32()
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

    def cls_of(idx):
        if idx > 0:
            c = exports[idx - 1][0]
            return exports[c - 1][2] if c > 0 else (imports[-c - 1][2] if c < 0 else "Class")
        if idx < 0:
            return imports[-idx - 1][0]
        return ""

    return data, names, exports, imports, full, cls_of


def main():
    pkg, pat = sys.argv[1], sys.argv[2]
    data, names, exports, imports, full, cls_of = open_pkg(pkg)
    lo, hi = -len(imports), len(exports)
    for i, (cls, outer, on, size, off) in enumerate(exports):
        path = full(i + 1)
        if not re.search(pat, path):
            continue
        c = exports[cls - 1][2] if cls > 0 else (imports[-cls - 1][2] if cls < 0 else "Class")
        if c not in ("Function", "State"):
            continue
        blob = data[off:off + size]
        calls, props = [], []
        for p in range(len(blob) - 8):
            op = blob[p]
            if op == VIRTUAL:
                ni, nn = struct.unpack_from("<ii", blob, p + 1)
                if 0 <= ni < len(names) and nn == 0 and re.fullmatch(r"[A-Za-z_]\w{2,}", names[ni]):
                    calls.append("虚 " + names[ni])
            elif op == NAME_CONST:
                ni, nn = struct.unpack_from("<ii", blob, p + 1)
                if 0 <= ni < len(names) and nn == 0 and re.fullmatch(r"[A-Za-z_]\w{1,}", names[ni]):
                    calls.append("名 " + names[ni])
            elif op == FINAL:
                oi = struct.unpack_from("<i", blob, p + 1)[0]
                if oi != 0 and lo <= oi <= hi and cls_of(oi) == "Function":
                    calls.append("定 " + full(oi))
            elif op in OBJ_TOKENS:
                oi = struct.unpack_from("<i", blob, p + 1)[0]
                if oi != 0 and lo <= oi <= hi and cls_of(oi).endswith("Property") and OBJ_TOKENS[op] == "成员":
                    props.append(full(oi).rsplit(".", 1)[-1])
        seen = set()
        print(f"== {path}  ({size} 字节)")
        for x in calls:
            if x not in seen:
                seen.add(x)
                print("   " + x)
        ps = [p for p in dict.fromkeys(props)]
        if ps:
            print("   成员: " + ", ".join(ps))


if __name__ == "__main__":
    main()
