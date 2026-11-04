import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
names = set()
for p in ("Engine", "GearboxFramework", "WillowGame", "Startup"):
    for ln in (D / f"{p}.txt").read_text(encoding="utf-8").splitlines():
        parts = ln.split(" ", 1)
        if len(parts) == 2:
            names.add(parts[1].rsplit(".", 1)[-1])
# Core.Object 的常用成员（Core.upk 没有导出）
names |= {"Name", "Class", "Outer", "ObjectFlags", "X", "Y", "Z", "Pitch", "Yaw", "Roll"}

src = Path(sys.argv[1])
used = {}
for f in src.glob("*.py"):
    for i, ln in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        if ln.lstrip().startswith(("#", "from", "import")):
            continue
        for m in re.finditer(r"\.([A-Z]\w*|b[A-Z]\w*)\b", ln):
            used.setdefault(m.group(1), []).append(f"{f.name}:{i}")
        for m in re.finditer(r"\b([A-Z]\w*|b[A-Z]\w*)=", ln):
            used.setdefault(m.group(1), []).append(f"{f.name}:{i}")
for n in sorted(used):
    if n not in names:
        print(n, used[n][:4])
