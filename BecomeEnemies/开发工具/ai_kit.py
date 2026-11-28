"""列出包里 AI 定义下的全部动作（Action_*）和关键参数，研究新敌人的招式时用。

用法：python ai_kit.py 包名 AI定义名的正则
例：python ai_kit.py Glacial_Dynamic AIDef_PrimalBeast$
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from props import open_pkg  # noqa: E402

KEYS = (
    "AttackAnim", "SpecialMove", "LoopSMD", "StartSMD", "StopSMD", "LoopCount",
    "ChargeStart", "ChargeStrike", "ChargeHitWall", "ChargeStop", "StrikeDistance", "MissDistance",
    "LaunchAnimation", "InAirAttackIdleAnimation", "LandAnimation", "Anim", "bFlying",
    "Range", "Cooldown", "AimType", "BehaviorName", "Projectile", "AttackDefinition",
)


def main() -> None:
    pkg, pat = sys.argv[1], re.compile(sys.argv[2])
    exports, full, cls_name, props = open_pkg(pkg)
    by_def: dict[str, list[int]] = defaultdict(list)
    defs = {}
    for i, (cls, outer, on, size, off) in enumerate(exports):
        if cls_name(cls).startswith("Action_") and outer > 0 and pat.search(exports[outer - 1][2]):
            by_def[full(outer)].append(i)
            defs[full(outer)] = outer - 1
    for path, i in sorted(defs.items()):
        print(f"## {cls_name(exports[i][0])} {path}")
        try:
            for n, idx, _t, v in props(i):
                if n in ("RootNode", "BehaviorProviderDefinition", "AIBehaviorProviderDefinition", "ChildDefinitions"):
                    print(f"   {n} = {v}")
        except Exception as e:  # noqa: BLE001
            print("   !", e)
        for j in sorted(by_def.get(path, []), key=lambda k: (cls_name(exports[k][0]), exports[k][2])):
            print(f"  - {cls_name(exports[j][0])} {exports[j][2]}")
            try:
                for n, idx, _t, v in props(j):
                    if n in KEYS:
                        s = str(v)
                        print(f"      {n} = {s if len(s) < 160 else s[:160] + '…'}")
            except Exception as e:  # noqa: BLE001
                print("      !", e)


if __name__ == "__main__":
    main()
