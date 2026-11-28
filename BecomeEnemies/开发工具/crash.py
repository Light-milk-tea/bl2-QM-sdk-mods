"""读游戏崩溃转储：异常代码、出事地址落在哪个模块，以及崩溃线程栈上能对上模块的返回地址。
用法：python crash.py <dmp 文件>"""
import struct
import sys

from minidump.minidumpfile import MinidumpFile


def main(path: str) -> None:
    mf = MinidumpFile.parse(path)
    reader = mf.get_reader()
    mods = sorted((m.baseaddress, m.baseaddress + m.size, m.name.split("\\")[-1]) for m in mf.modules.modules)

    def where(addr: int) -> str:
        for lo, hi, name in mods:
            if lo <= addr < hi:
                return f"{name}+0x{addr - lo:X}"
        return "?"

    exc = mf.exception.exception_records[0]
    rec = exc.ExceptionRecord
    code = rec.ExceptionCode
    addr = rec.ExceptionAddress
    print(f"异常 0x{int(getattr(code, 'value', code)):08X} 地址 0x{addr:X} = {where(addr)}")
    print("参数", [hex(x) for x in rec.ExceptionInformation[: rec.NumberParameters]])
    tid = exc.ThreadId
    th = next(t for t in mf.threads.threads if t.ThreadId == tid)
    esp = th.Stack.StartOfMemoryRange
    size = th.Stack.MemoryLocation.DataSize
    ctx = mf.exception.exception_records[0].ThreadContext
    try:
        raw = reader.read(ctx.Rva, ctx.DataSize)
        eip, esp_ctx = struct.unpack_from("<I", raw, 0xB8)[0], struct.unpack_from("<I", raw, 0xC4)[0]
        print(f"EIP 0x{eip:X} = {where(eip)}  ESP 0x{esp_ctx:X}")
        start = esp_ctx
    except Exception as e:  # noqa: BLE001
        print("读不到线程上下文", e)
        start = esp
    data = reader.read(start, min(0x4000, esp + size - start))
    import re
    for t in mf.threads.threads:
        try:
            raw = reader.read(t.Stack.StartOfMemoryRange, t.Stack.MemoryLocation.DataSize)
        except Exception:  # noqa: BLE001
            continue
        texts = [m.group().decode("ascii") for m in re.finditer(rb"[\x20-\x7e]{12,}", raw)]
        texts += [m.group().decode("utf-16-le") for m in re.finditer(rb"(?:[\x20-\x7e]\x00){12,}", raw)]
        keep = [x for x in texts if any(k in x for k in ("rror", "ssert", "ailed", "Script", "Function", "Accessed", "None", "Critical", "::"))]
        if keep:
            print(f"线程 {t.ThreadId} 栈上的文字：")
            for x in keep[:30]:
                print("   ", x[:300])
    hits = 0
    for off in range(0, len(data) - 3, 4):
        v = struct.unpack_from("<I", data, off)[0]
        w = where(v)
        if w != "?" and not w.startswith(("ntdll", "KERNEL", "kernel")):
            print(f"  栈+0x{off:04X}: 0x{v:08X} {w}")
            hits += 1
            if hits >= 60:
                break


if __name__ == "__main__":
    main(sys.argv[1])
