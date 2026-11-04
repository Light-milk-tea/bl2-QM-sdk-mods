import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
LINES = []
for p in ("Engine", "GearboxFramework", "WillowGame"):
    LINES += (D / f"{p}.txt").read_text(encoding="utf-8").splitlines()

for q in sys.argv[1:]:
    print(f"=== {q}")
    rx = re.compile(q)
    for ln in LINES:
        if rx.search(ln):
            print("  " + ln)
