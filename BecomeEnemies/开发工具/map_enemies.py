"""列出本体每张地图的包里出现的刷怪平衡定义（PawnBalance_*），用来规划按地图扩充可操控的敌人。

用法：python map_enemies.py > map_enemies.txt
地图的包 = 地图名去掉 _P 后同前缀的所有包（Ice_P、Ice_Dynamic、Ice_Combat…），不含更长前缀的别的地图。
"""

import re
from pathlib import Path

from dump_upk import COOKED
from scan_names import names

BALANCE = re.compile(r"^PawnBalance_\w+$", re.I)


def main() -> None:
    files = sorted(COOKED.glob("*.upk"))
    bases = sorted({p.stem[:-2] for p in files if p.stem.endswith("_P")}, key=len, reverse=True)
    for base in sorted(bases):
        longer = [b for b in bases if b != base and b.startswith(base + "_")]
        pkgs = [p for p in files if p.stem.startswith(base + "_") and not any(p.stem.startswith(b + "_") for b in longer)]
        found: set[str] = set()
        for p in pkgs:
            try:
                found.update(n for n in names(p) if BALANCE.match(n))
            except Exception as e:  # noqa: BLE001
                print(f"# 读不出 {p.name}: {e}")
        print(f"== {base}_P（{len(pkgs)} 个包）")
        for n in sorted(found, key=str.lower):
            print(f"  {n}")


if __name__ == "__main__":
    main()
