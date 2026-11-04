"""把行为表（BehaviorProviderDefinition / AIBehaviorProviderDefinition）展开成“事件 → 输出编号 → 行为链”。

用法：python bpd.py 包名 路径正则
输出里每个事件后面是它的输出，形如 “输出1 → Behavior_X（延迟0.5）→ …”。
输出编号对应动作的 BehaviorOutputs 下标（例如攻击循环：0 Start，1 Stop，2 Attack，3 StartAnim，4 LoopAnim，5 StopAnim）。
"""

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
        return None

    def cls_name(idx):
        if idx > 0:
            return exports[idx - 1][2]
        if idx < 0:
            return imports[-idx - 1][2]
        return "Class"

    def tagged(start, end):
        r = Reader(data, start)
        out = {}
        while r.p < end:
            name = nm(r.i32(), r.i32())
            if name == "None":
                return out, r.p
            typ = nm(r.i32(), r.i32())
            sz = r.i32()
            r.i32()
            if typ == "BoolProperty":
                out[name] = data[r.p] != 0
                r.p += 1
                continue
            if typ in ("StructProperty", "ByteProperty"):
                r.i32(); r.i32()
            at = r.p
            r.p += sz
            out[name] = value(typ, at, sz)
        return out, r.p

    def value(typ, at, sz):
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
        if typ == "StructProperty":
            try:
                return tagged(at, at + sz)[0]
            except Exception:  # noqa: BLE001
                return raw
        if typ == "ArrayProperty":
            n = struct.unpack_from("<i", raw)[0]
            if n == 0:
                return []
            if (sz - 4) == n * 4:
                return [full(struct.unpack_from("<i", raw, 4 + 4 * k)[0]) for k in range(n)]
            items, pos = [], at + 4
            try:
                for _ in range(n):
                    item, pos = tagged(pos, at + sz)
                    items.append(item)
                return items
            except Exception:  # noqa: BLE001
                return raw
        return raw

    def props(i):
        _, _, _, size, off = exports[i]
        return tagged(off + 4, off + size)[0]

    return exports, full, cls_name, props


def span(v):
    v = int(v or 0)
    return (v >> 16) & 0xFFFF, v & 0xFFFF


def main():
    pkg, pat = sys.argv[1], sys.argv[2]
    exports, full, cls_name, props = open_pkg(pkg)
    for i, (cls, outer, on, size, off) in enumerate(exports):
        path = full(i + 1)
        if "BehaviorProviderDefinition" not in cls_name(cls) or not re.search(pat, path):
            continue
        print(f"== {cls_name(cls)} {path}")
        try:
            p = props(i)
        except Exception as e:  # noqa: BLE001
            print("   !", e)
            continue
        for seq in p.get("BehaviorSequences", []) or []:
            behaviors = seq.get("BehaviorData2", []) or []
            links = seq.get("ConsolidatedOutputLinkData", []) or []

            def bname(k):
                try:
                    return (behaviors[k].get("Behavior") or "?").rsplit(".", 1)[-1]
                except Exception:  # noqa: BLE001
                    return f"#{k}"

            def chain(k, depth, seen):
                if depth > 6 or k in seen:
                    return []
                seen = seen | {k}
                out = []
                start, length = span(behaviors[k].get("OutputLinks", {}).get("ArrayIndexAndLength"))
                for j in range(start, start + length):
                    ld = links[j]
                    v = ld.get("LinkIdAndLinkedBehavior", 0) & 0xFFFFFFFF
                    lid, tgt = (v >> 24) & 0xFF, v & 0xFFFFFF
                    lid = -1 if lid == 0xFF else lid
                    out.append(("  " * depth) + f"[{lid}] {bname(tgt)} 延迟{ld.get('ActivateDelay', 0)}")
                    out += chain(tgt, depth + 1, seen)
                return out

            print(f"   序列 {seq.get('BehaviorSequenceName')}")
            for ev in seq.get("EventData2", []) or []:
                name = ev.get("UserData", {}).get("EventName")
                start, length = span(ev.get("OutputLinks", {}).get("ArrayIndexAndLength"))
                print(f"     事件 {name}")
                for j in range(start, start + length):
                    ld = links[j]
                    v = ld.get("LinkIdAndLinkedBehavior", 0) & 0xFFFFFFFF
                    lid, tgt = (v >> 24) & 0xFF, v & 0xFFFFFF
                    lid = -1 if lid == 0xFF else lid
                    print(f"       输出{lid} → {bname(tgt)} 延迟{ld.get('ActivateDelay', 0)}")
                    for line in chain(tgt, 4, set()):
                        print("       " + line)


if __name__ == "__main__":
    main()
