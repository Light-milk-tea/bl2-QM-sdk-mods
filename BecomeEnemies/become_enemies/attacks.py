"""身体（装载机、霸王猿……）自己的招式：玩家只替 AI 决定出哪一招、往哪打，招式本身照 AI 原样执行。

AI 出一招时做三件事，这里按同样的顺序做一遍：
1. 身体挂着 AI 控制器，AI 组件里有攻击目标。眼部激光、手雷、火箭、臂炮这些"朝目标扔东西"的行为
   靠它算弹道，近战靠它认出手的人。目标用准星对着的敌人；没对着敌人，就用放在准星点上的隐形目标。
2. 播放动作定义里的动画。伤害、子弹、音效、自爆都挂在动画的事件上。
3. 在开始、出招、循环、结束这些节点，触发 AI 行为定义里这个动作的事件输出
   （持盾装载机收放盾、喷火音效、过热、叉臂旋转标记、飞行标记都在这里）。

按键：左键 主攻击（有枪开枪，没枪放第一种远程），右键 第二种远程，G 手雷，F 大招（有冷却，多个就轮流），
空格 起飞/降落/飞扑，C 蹲下眼部激光，V 近战（飞行中俯冲）。
有两种模式的敌人（掠夺者冲锋、火蜘蛛蚁钻地）按 F 或空格切换模式，模式里换一套招；
巨人的狂暴不由玩家切：头盔被打掉后照原版自动变身。一直在飞的敌人（拉克）空格 / C 调高度。
招式按 AI 定义里的动作认：先看动作类型，动画攻击先查这种敌人自己的用途表，再按动画名分（手雷、自爆、蹲射、远程、近战），
名字认不出来的按有没有瞄准方式分成远程或近战。
"""

from __future__ import annotations

import math

import unrealsdk
from mods_base import hook
from unrealsdk.hooks import Block, Type
from unrealsdk.unreal import UObject, WeakPointer

from . import species, summons
from .util import alive, find, forward, is_a, log, place, rot, tell, trace_world, v3, vec, warn, warn_once

# 动作的行为输出编号，就是各动作类 BehaviorOutputs 里的顺序
OUT_START, OUT_STOP, OUT_ATTACK = 0, 1, 2
LOOP_START_ANIM, LOOP_LOOP_ANIM, LOOP_STOP_ANIM = 3, 4, 5
CHARGE_GO, CHARGE_HIT, CHARGE_WALL, CHARGE_MISS = 2, 3, 4, 5
FLIGHT_SET_PHYSICS = 2
SWOOP_TURN = 3

PHYS_WALKING, PHYS_FALLING, PHYS_FLYING = 1, 2, 4

ANIM_CLASSES = ("Action_AnimAttack", "Action_FlyAnimAttack")
MELEE_WORDS = ("melee", "stomp", "axe", "punch", "smash", "slam", "bite", "claw", "swipe", "grab", "headbutt")
RANGED_WORDS = ("eyeblast", "armshot", "throw", "spit", "shoot", "blast", "beam", "laser", "barf")

COOLDOWN = {"charge": 8.0, "flame": 10.0, "ion": 15.0, "backpod": 10.0, "spin": 8.0, "eyelaser": 10.0}
FLAME_MAX = 10.0
SPIN_TIME = 5.0
MIN_PLAY = 0.2
UNKNOWN_MAX = 3.0
ATTACH_GRACE = 1.5
LEAP_RANGE = 1024.0
LEAP_MAX = 4.0
CHARGE_RANGE = (900.0, 1536.0)
CHARGE_SLACK = 1.5
CHARGE_BRAKE = 0.5
CHARGE_PUSH = 750.0
HOVER = 400.0
HOVER_MIN, HOVER_MAX = 150.0, 2000.0
HOVER_RATE = 400.0
LAND_GAP = 60.0
LAND_MAX = 3.0
SWOOP_DIVE = 1.2
SWOOP_CLIMB = 0.8
SUICIDE_WINDOW = 15.0
AUTO_POLL = 0.5
CLOAK_POLL = 0.25
DIAG_TIMES = 3


# --- 招式 ---------------------------------------------------------------------------------------------
def _event_name(action: UObject | None) -> str:
    try:
        return str(action.BehaviorName)
    except Exception:  # noqa: BLE001
        return "None"


class _Variant:
    """同一招的一个版本（整身或只动上半身），带它自己动作的事件名。"""

    def __init__(self, action: UObject, smd: UObject) -> None:
        self.name = str(smd.Name)
        self.smd = WeakPointer(smd)
        self.event = _event_name(action)
        self.torso = "torso" in self.name.lower()


class Move:
    def __init__(self, kind: str, key: str, action: UObject | None = None) -> None:
        self.kind = kind
        self.key = key
        self.action = WeakPointer(action)
        self.event = _event_name(action) if action is not None else "None"
        self.variants: list[_Variant] = []
        self.start: WeakPointer | None = None
        self.loop: WeakPointer | None = None
        self.stop: WeakPointer | None = None
        self.loops = 1
        self.hold = False
        self.max_time = 0.0
        self.cooldown = 0.0
        self.suicide = False
        self.attack_out = True
        # 跑动中起跳的飞扑（狂暴犬的 Leap_LaunchSpeed）
        self.run = False

    def pick(self, moving: bool) -> _Variant | None:
        live = [v for v in self.variants if v.smd() is not None]
        full = [v for v in live if not v.torso]
        torso = [v for v in live if v.torso]
        order = torso + full if moving else full + torso
        return order[0] if order else None


class Kit:
    def __init__(self) -> None:
        self.melee: list[Move] = []
        # 远程招按优先级排：左键（没枪时）用第一个，右键用下一个
        self.ranged: list[Move] = []
        self.grenade: Move | None = None
        self.crouch: Move | None = None
        self.explode: Move | None = None
        self.arm: Move | None = None
        self.arm_crawl: Move | None = None
        self.armgun: Move | None = None
        self.skills: list[Move] = []
        self.leap: Move | None = None
        self.leap_run: Move | None = None
        # 全部飞扑：射程不同的（小蜘蛛蚁有近、中、远三种）按准星距离选，同距离的移动中用跑动版
        self.leaps: list[Move] = []
        self.takeoff: Move | None = None
        self.land: Move | None = None
        self.swoop: Move | None = None
        # 有两种模式的敌人（掠夺者收枪冲锋）：播 mode_on / mode_off 切换，模式里用 alt 这套招。
        # 没有 mode_off 的回不去；auto 的由原版条件触发（巨人掉头盔）
        self.alt: Kit | None = None
        self.mode_on: Move | None = None
        self.mode_off: Move | None = None
        self.mode_name = ""
        self.mode_key = "skill"
        self.auto = ""
        self.flies = False
        self.fixed = False
        self.unknown: list[str] = []

    @property
    def skill(self) -> Move | None:
        return self.skills[0] if self.skills else None

    def left(self, has_weapon: bool) -> Move | None:
        if has_weapon:
            return None
        return next((m for m in (self.armgun, self.explode, *self.ranged) if m is not None), None)

    def right(self, has_weapon: bool) -> Move | None:
        left = self.left(has_weapon)
        return next((m for m in self.ranged if m is not left), None)

    def describe(self, has_weapon: bool) -> str:
        def k(m: Move | None) -> str:
            return m.key if m is not None else "无"

        left = "开枪" if has_weapon else k(self.left(False))
        if self.explode is not None and self.arm is not None and not has_weapon:
            left = f"{k(self.arm)}→{left}"
        leaps = self.leaps or ([self.leap] if self.leap is not None else [])
        jump = "、".join(m.key for m in (self.takeoff, self.land, *leaps) if m is not None) or "无"
        melee = "、".join(m.key for m in self.melee) or "无"
        skills = "、".join(m.key for m in self.skills) or "无"
        toggle = f"{k(self.mode_on)}/{k(self.mode_off)}" if self.mode_on is not None else ""
        if toggle and self.mode_key == "skill" and not self.auto:
            skills = toggle
        if toggle and self.mode_key == "jump":
            jump = toggle
        text = (
            f"左键={left} 右键={k(self.right(has_weapon))} G={k(self.grenade)} F={skills} "
            f"空格={jump} C={k(self.crouch)} V={melee} 俯冲={k(self.swoop)}"
        )
        if self.flies:
            text += " 一直飞"
        if self.fixed:
            text += " 地面上不能走"
        if self.auto and self.mode_on is not None:
            text += f" 自动={k(self.mode_on)}（{self.auto} 被打掉）"
        if self.alt is not None:
            text += f" | {self.mode_name}：{self.alt.describe(False)}"
        return text + (f" 没认出的={'、'.join(self.unknown)}" if self.unknown else "")


def _ai_def(b: UObject | None) -> UObject | None:
    try:
        return b.AIClass.AIDef
    except Exception:  # noqa: BLE001
        return None


def _children(cls: str, outer: UObject) -> list[UObject]:
    """AI 定义下某个动作类的动作。只要这个类本身：Action_AnimAttack 也是 Action_GenericAttack 的子类。"""
    try:
        objs = unrealsdk.find_all(cls, exact=True)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for o in objs:
        try:
            if o.Outer == outer and str(o.Class.Name) == cls:
                out.append(o)
        except Exception:  # noqa: BLE001
            pass
    return out


def _base_key(name: str) -> str:
    return name.lower().replace("_torso_", "_").replace("torso_", "")


def _add_variant(move: Move | None, action: UObject, smd: UObject, kind: str = "anim") -> Move:
    if move is None:
        move = Move(kind, str(smd.Name), action)
    v = _Variant(action, smd)
    if all(x.name != v.name for x in move.variants):
        move.variants.append(v)
    if not v.torso:
        move.key = v.name
        move.event = v.event
    return move


def _weapon(b: UObject) -> UObject | None:
    try:
        return b.Weapon
    except Exception:  # noqa: BLE001
        return None


def _loop_move(a: UObject, loop: UObject) -> Move:
    m = Move("loop", str(loop.Name), a)
    m.start = WeakPointer(a.StartSMD) if getattr(a, "StartSMD", None) is not None else None
    m.loop = WeakPointer(loop)
    m.stop = WeakPointer(a.StopSMD) if getattr(a, "StopSMD", None) is not None else None
    try:
        m.loops = max(1, int(float(a.LoopCount.MaxVal)))
    except Exception:  # noqa: BLE001
        m.loops = 1
    return m


def _species(b: UObject) -> species.Species:
    from . import body as B

    if B.session is not None:
        return B.session.species
    try:
        return species.of_balance(b.BalanceDefinitionState.BalanceDefinition) or species.LOADER
    except Exception:  # noqa: BLE001
        return species.LOADER


def _merge(moves: list[Move], a: UObject, smd: UObject) -> None:
    """同一招的整身和上半身版本合成一招。"""
    key = _base_key(str(smd.Name))
    move = next((m for m in moves if _base_key(m.key) == key), None)
    if move is None:
        moves.append(_add_variant(None, a, smd))
    else:
        _add_variant(move, a, smd)


def _aimed(a: UObject) -> bool:
    try:
        return "none" not in str(a.AimType).lower()
    except Exception:  # noqa: BLE001
        return False


def _sort_ranged(moves: list[Move]) -> None:
    """装载机的眼部激光排在手臂射击前面（离子装载机：左键激光、右键手臂射击）；别的保持 AI 定义里的顺序。"""
    def rank(m: Move) -> int:
        low = m.key.lower()
        return 0 if "eyeblast" in low else 1 if "armshot" in low else 2

    moves.sort(key=rank)


def _balance_name(b: UObject) -> str:
    from . import body as B

    if B.session is not None:
        return species.balance_key(B.session.enemy_path)
    try:
        return species.balance_key(str(b.BalanceDefinitionState.BalanceDefinition.Name))
    except Exception:  # noqa: BLE001
        return ""


def _anim_role(sp: species.Species, low: str, a: UObject) -> str:
    """动画攻击放哪个键：先看这种敌人自己的用途表，再按动画名的通用规则，名字认不出来按有没有瞄准分。"""
    own = next((r for w, r in sp.roles if w in low), None)
    if own is not None:
        return own
    if "grenade" in low:
        return "grenade"
    if "explode" in low:
        return "explode"
    if "eyeblastcrouched" in low:
        return "crouch"
    if any(w in low for w in RANGED_WORDS):
        return "ranged"
    if any(w in low for w in MELEE_WORDS):
        return "melee"
    return "ranged" if _aimed(a) else "melee"


def _place_anim(kit: Kit, role: str, a: UObject, smd: UObject) -> None:
    if role == "skill":
        _merge(kit.skills, a, smd)
    elif role in ("grenade", "explode", "crouch"):
        move = _add_variant(getattr(kit, role), a, smd)
        setattr(kit, role, move)
        if role == "explode":
            move.suicide = True
    else:
        _merge(kit.ranged if role == "ranged" else kit.melee, a, smd)


def _fold_moving(kit: Kit, sp: species.Species) -> None:
    """跑动版的动作并进站立版那一招，当作移动中的版本。"""
    for run_word, still_word in sp.moving:
        for moves in (kit.ranged, kit.melee):
            run = next((m for m in moves if run_word in m.key.lower()), None)
            still = next((m for m in moves if still_word in m.key.lower() and m is not run), None)
            if run is None or still is None:
                continue
            for v in run.variants:
                v.torso = True
                still.variants.append(v)
            moves.remove(run)


def _settle(kit: Kit, armed: bool, sp: species.Species) -> None:
    """左右键放不下的远程招：先给 G（没有手雷时），再给 F。"""
    _fold_moving(kit, sp)
    _sort_ranged(kit.ranged)
    if sp.order:
        kit.ranged.sort(key=lambda m: next((i for i, w in enumerate(sp.order) if w in m.key.lower()), len(sp.order)))
    if armed and kit.armgun is not None:
        # 有枪又有臂炮（精英装载机）：左键开枪，臂炮放右键
        kit.ranged.insert(0, kit.armgun)
        kit.armgun = None
    room = 1 if armed or kit.armgun is not None or kit.explode is not None else 2
    for m in kit.ranged[room:]:
        if kit.grenade is None:
            kit.grenade = m
        else:
            m.cooldown = m.cooldown or COOLDOWN["backpod"]
            kit.skills.append(m)
    kit.ranged = kit.ranged[:room]
    for m in kit.skills:
        m.cooldown = m.cooldown or COOLDOWN["backpod"]


def _find_smd(path: str) -> UObject | None:
    for cls in ("SpecialMove_Cloak", "SpecialMoveDefinition"):
        obj = find(cls, path)
        if obj is not None:
            return obj
    return None


def _has(word: str, low: str) -> bool:
    return bool(word) and word in low


def _scan(b: UObject) -> Kit:
    kit = Kit()
    sp = _species(b)
    kit.flies = sp.flies
    kit.fixed = sp.fixed
    ai = _ai_def(b)
    if ai is None:
        warn_once(f"noai:{b.Class.Name}", "读不到身体的 AI 定义，找不到它的招式")
        return kit
    who = _balance_name(b)
    mode = sp.mode
    if mode is not None:
        kit.alt = Kit()
        kit.mode_name = mode[3]
        kit.mode_key = sp.mode_key
        kit.auto = sp.auto

    def mode_move(a: UObject, smd: UObject, low: str) -> bool:
        """切模式的动作（退出词先认：钻地的退出动画名里也含进入词）。"""
        if mode is None:
            return False
        if _has(mode[1], low):
            kit.mode_off = kit.mode_off or _add_variant(None, a, smd)
        elif _has(mode[0], low):
            kit.mode_on = kit.mode_on or _add_variant(None, a, smd)
        else:
            return False
        return True

    def skipped(name: str) -> bool:
        low = name.lower()
        # only 里同一个动画词可以写几条：平衡定义名含其中任何一条就用，一条都不含才跳过
        blocked = False
        for word in {w for w, _need in sp.only}:
            if word in low and not any(need in who for w, need in sp.only if w == word):
                blocked = True
        if any(w in low for w in sp.skip) or blocked:
            kit.unknown.append(f"{name}（不给玩家用）")
            return True
        return False

    for cls in ANIM_CLASSES:
        for a in _children(cls, ai):
            smd = getattr(a, "AttackAnim", None)
            if smd is None or skipped(str(smd.Name)):
                continue
            low = str(smd.Name).lower()
            if mode_move(a, smd, low):
                continue
            dest = kit.alt if mode is not None and _has(mode[2], low) else kit
            _place_anim(dest, _anim_role(sp, low, a), a, smd)
    loops: dict[str, Move] = {}
    for a in _children("Action_AttackLoop", ai):
        loop = getattr(a, "LoopSMD", None)
        if loop is None or skipped(str(loop.Name)):
            continue
        m = _loop_move(a, loop)
        low = m.key.lower()
        # 同一套循环动画的几个动作只差循环次数（蜘蛛蚁士兵的腹部射击 2～3 / 4～11 次）：留次数多的
        same = loops.get(low)
        if same is not None:
            same.loops = max(same.loops, m.loops)
            continue
        loops[low] = m
        role = next((r for w, r in sp.loops if w in low), None)
        if role in ("ranged", "melee"):
            (kit.ranged if role == "ranged" else kit.melee).append(m)
            continue
        if role == "grenade" and kit.grenade is None:
            kit.grenade = m
            continue
        if "armgun" in low:
            m.hold = True
            kit.armgun = kit.armgun or m
            continue
        if "flamethrower" in low:
            m.hold, m.max_time, m.cooldown = True, FLAME_MAX, COOLDOWN["flame"]
        elif "ion" in low:
            m.cooldown = COOLDOWN["ion"]
        elif "eyelaser" in low:
            m.cooldown = COOLDOWN["eyelaser"]
        else:
            m.cooldown = COOLDOWN["backpod"]
        kit.skills.append(m)
    for a in _children("Action_ChargeTarget", ai):
        m = Move("charge", str(a.Name), a)
        m.cooldown = COOLDOWN["charge"]
        kit.skills.append(m)
    for a in _children("Action_LeapAtTarget", ai):
        launch = str(getattr(getattr(a, "LaunchAnimation", None), "Name", "")).lower()
        m = Move("leap", str(a.Name), a)
        m.run = "speed" in launch
        kit.leaps.append(m)
        if m.run:
            kit.leap_run = kit.leap_run or m
        else:
            kit.leap = kit.leap or m
    kit.leap = kit.leap or kit.leap_run
    for a in _children("Action_SetFlight", ai):
        anim = getattr(a, "Anim", None)
        low = str(getattr(anim, "Name", "")).lower()
        # 异变虫叫 FlightStart / FlightStop
        # 血翼起降叫 GroundToFlight / FlightToGround，名字里没有 takeoff / land
        kind = ("takeoff" if "takeoff" in low or "flightstart" in low or "groundtoflight" in low
                else "land" if "land" in low or "flightstop" in low or "flighttoground" in low else None)
        if kind is None:
            kit.unknown.append(str(a.Name))
            continue
        m = Move(kind, str(anim.Name), a)
        m.start = WeakPointer(anim)
        setattr(kit, kind, getattr(kit, kind) or m)
    swoops = _children("Action_SwoopAttack", ai)
    for a in swoops:
        ev = _event_name(a)
        if any(e == ev and r == "ranged" and need in who for e, r, need in sp.swoops):
            kit.ranged.append(Move("swoop", f"Swoop_{ev}", a))
    first = None if sp.swoops or not swoops else swoops[0]
    pick = next((a for a in swoops if sp.swoop and _event_name(a) == sp.swoop), first)
    if pick is not None:
        kit.swoop = Move("swoop", str(pick.Name), pick)
    for a in _children("Action_PlayCustomAnimation", ai):
        smd = getattr(a, "SpecialMove", None)
        low = str(getattr(smd, "Name", "")).lower()
        if smd is not None and mode_move(a, smd, low):
            for m in (kit.mode_on, kit.mode_off):
                if m is not None and m.action() == a:
                    m.attack_out = False
            continue
        # 自爆装载机引爆前的预热：举手示警、亮红光、报警声，并立起 Flag_SelfDestruct。断腿后换爬行版
        if smd is None or "selfdestruct" not in low:
            continue
        m = _add_variant(None, a, smd)
        m.attack_out = False
        if "legsgone" in low:
            kit.arm_crawl = kit.arm_crawl or m
        else:
            kit.arm = kit.arm or m
    kit.arm = kit.arm or kit.arm_crawl
    if mode is not None and kit.mode_on is None:
        for word, on, off in sp.mode_anims:
            if word and word not in who:
                continue
            smds = [_find_smd(path) for path in (on, off)]
            if None in smds:
                warn_once(f"modeanim:{on}", f"找不到{mode[3]}动画 {on} / {off}")
                continue
            kit.mode_on, kit.mode_off = (_add_variant(None, None, smd) for smd in smds)
            break
    if kit.explode is not None:
        # 自爆装载机的飞扑落地就炸（落地动画里带自爆）
        for m in kit.leaps:
            m.suicide = True
    armed = _weapon(b) is not None
    if not kit.skills and not armed and sp is species.LOADER:
        # 没有枪的装载机（叉臂装载机）的"通用攻击"不是开枪，是它的招牌旋转
        for a in _children("Action_GenericAttack", ai):
            m = Move("spin", str(a.Name), a)
            m.cooldown = COOLDOWN["spin"]
            kit.skills.append(m)
            break
    _settle(kit, armed, sp)
    if kit.alt is not None:
        # 模式里可以一招都没有（钻在地里），但进得去还得出得来，除非是回不去的模式
        if kit.mode_on is None or (kit.mode_off is None and mode is not None and mode[1]):
            kit.alt = kit.mode_on = kit.mode_off = None
        else:
            _settle(kit.alt, False, sp)
    return kit


# --- 招式说明 -----------------------------------------------------------------------------------------
LOADER_NAMES = {
    "GUN": "GUN 装载机（持枪）",
    "BUL": "BUL 装载机（持盾）",
    "EXP": "EXP 装载机（自爆）",
    "HOT": "HOT 装载机（火焰）",
    "ION": "ION 装载机（离子）",
    "JET": "JET 装载机（喷气）",
    "PWR": "PWR 装载机（叉臂）",
    "WAR": "WAR 装载机（大型战争装载机）",
}
# 按动作名里的关键词认招式（先长后短）
MOVE_NAMES = (
    ("selfdestructlegsgone", "自爆预热（断腿爬行版）"),
    ("selfdestructlegs", "自爆预热：举手示警、亮红光、报警"),
    ("explode", "自爆：半径 512 爆炸，伤友军，本体死亡"),
    ("eyeblastcrouched", "蹲下眼部激光"),
    ("eyeblast", "眼部激光"),
    ("armshot", "手臂射击"),
    ("grenade", "扔手雷（移动中用上半身版本）"),
    ("meleeaxe", "斧击"),
    ("stomp", "跺脚：半径 1024 全方位"),
    ("melee", "拳击"),
    ("armgun", "臂炮连射（按住）"),
    ("eyelasersweep", "眼部激光横扫"),
    ("eyelaser", "持续眼部激光"),
    ("flamethrower", "喷火（按住，最长 10 秒，必定点燃）"),
    ("loaderion", "离子放电"),
    ("backpod", "背包火箭齐射"),
    ("takeoff", "起飞"),
    ("land", "降落"),
)
KIND_NAMES = {
    "charge": "举盾冲锋：冲向准星（最远约 2000），撞到敌人出拳（近战 ×3），撞墙会踉跄；冲锋中再按 F 提前收步",
    "spin": "叉臂旋转：贴身绞杀，旋转期间叉臂反弹子弹",
    "leap": "飞扑：跳向准星",
    "swoop": "俯冲：从空中冲向准星，按原版距离出招",
}


def _loader_code(b: UObject) -> str:
    from . import body as B

    name = B.session.enemy_path if B.session is not None else ""
    try:
        name += str(b.BalanceDefinitionState.BalanceDefinition.Name)
    except Exception:  # noqa: BLE001
        pass
    up = name.upper()
    return next((code for code in LOADER_NAMES if f"LOADER{code}" in up), "")


def _leap_range(a: UObject | None) -> tuple[float, float]:
    """原版飞扑只扑这个距离内的目标：动作自己的 Range；没写最远的按 1024（只写了最近的，最远取最近的两倍）。"""
    try:
        near, far = float(a.Range.MinVal), float(a.Range.MaxVal)
    except Exception:  # noqa: BLE001
        return 0.0, LEAP_RANGE
    return (near, far) if far > 0.0 else (near, max(LEAP_RANGE, near * 2.0))


def move_name(move: Move | None, sp: species.Species | None = None) -> str:
    if move is None:
        return ""
    low = move.key.lower()
    own = next((t for word, t in (sp.moves if sp is not None else ()) if word in low), None)
    if own is not None:
        text = own
    elif move.kind == "leap":
        near, far = _leap_range(move.action())
        text = "飞扑：跳向准星，落地就自爆" if move.suicide else f"飞扑：跳向准星（{near:.0f}～{far:.0f} 之间）"
        if move.run and not move.suicide:
            text += "，跑动中起跳"
    elif move.kind in KIND_NAMES:
        text = KIND_NAMES[move.kind]
    else:
        text = next((t for word, t in MOVE_NAMES if word in low), move.key)
    if move.cooldown > 0.0:
        text += f"，冷却 {move.cooldown:.0f} 秒"
    return text


def help_text(b: UObject) -> tuple[str, str]:
    """变身后按说明键弹出的内容：身体是谁、每个键放什么招。"""
    from . import body as B
    from .control import key_label

    kit = kit_for(b)
    sp = _species(b)
    code = _loader_code(b) if sp is species.LOADER else ""
    shown = B.session.display if B.session is not None else sp.name
    title = LOADER_NAMES.get(code, shown) + " 的招式"
    armed = _weapon(b) is not None
    lines: list[str] = []

    def row(key: str, text: str) -> None:
        if text:
            lines.append(f"{key}：{text}")

    def name(m: Move | None) -> str:
        return move_name(m, sp)

    def names(moves: list[Move]) -> str:
        out: list[str] = []
        for m in moves:
            n = name(m)
            if n not in out:
                out.append(n)
        return "、".join(out)

    left = kit.left(armed)
    if armed:
        row("左键", "用它自己的武器开火（按住连发）" + (f"，{kit.mode_name}里不能开枪" if kit.alt is not None else ""))
    elif left is kit.explode and kit.arm is not None:
        row("左键", f"第一次按 {name(kit.arm)}，之后照原版进入自杀冲刺；再按一次 {name(kit.explode)}")
    else:
        row("左键", name(left))
    g, f, c, v = key_label("grenade"), key_label("skill"), key_label("crouch"), key_label("melee")
    jump = key_label("jump")
    row("右键", name(kit.right(armed)))
    row(g, name(kit.grenade))
    toggle = kit.alt is not None and not kit.auto
    toggle_text = f"{name(kit.mode_on)} / {name(kit.mode_off)}（来回切换）"
    if toggle and kit.mode_key == "skill":
        row(f, toggle_text)
    elif kit.skills:
        row(f, names(kit.skills) + ("（轮流放）" if len(kit.skills) > 1 else ""))
    leaps = kit.leaps or ([kit.leap] if kit.leap is not None else [])
    if kit.flies:
        row(f"{jump} / {c}", "按住升高 / 降低（一直在飞，不能降落）")
    elif toggle and kit.mode_key == "jump":
        row(jump, toggle_text)
    elif kit.takeoff is not None or kit.land is not None:
        row(jump, "起飞 / 降落（飞行中 WASD 照常移动）")
    elif leaps:
        ranges = {_leap_range(m.action()) for m in leaps}
        if len(ranges) > 1:
            row(jump, names(sorted(leaps, key=lambda m: _leap_range(m.action()))) + "（按准星距离选）")
        else:
            row(jump, names(leaps))
    if not kit.flies:
        row(c, name(kit.crouch))
    if kit.melee:
        row(v, names(kit.melee) + ("（轮流）" if len(kit.melee) > 1 else ""))
    if kit.swoop is not None:
        row(v if kit.flies else f"{v}（飞行中）", name(kit.swoop))
    if kit.alt is not None:
        alt = kit.alt
        if kit.auto:
            lines.append(f"原版条件：{name(kit.mode_on)}（自动，不由玩家放），之后一直是{kit.mode_name}")
        lines.append(f"{kit.mode_name}里：")
        if _empty(alt):
            lines.append("  不能出招")
        else:
            row(f"  {g}", name(alt.grenade))
            row("  左键", name(alt.left(False)) or "不能开枪")
            row("  右键", name(alt.right(False)))
            row(f"  {f}", names(alt.skills))
            row(f"  {v}", names(alt.melee or kit.melee))
    if kit.fixed:
        lines.append("移动：" + (f"在地面上不能走，只能转身；{kit.mode_name}后才能移动" if kit.alt is not None else "不能走，只能转身"))
    if sp.sprint and not kit.flies:
        from .control import ai_sprint_stance

        if ai_sprint_stance(b) is not None:
            row(key_label("sprint"), "移动中按住：换成原版追人时的冲刺姿态（冲刺动画，速度照原版系数）")
    if sp.summons:
        lines.append("召唤出来的东西和你一个阵营（原版里它们和召唤者一伙）")
    return title, "\n".join(lines)


# --- 状态 ---------------------------------------------------------------------------------------------
_kit: Kit | None = None
_kit_for = WeakPointer()
_body = WeakPointer()
_now = 0.0
_dt = 0.0
_run = None
_run_move: Move | None = None
_run_role = ""
_rooted = False
_steer = False
_cancel = False
_frozen = False
_attached = False
_attached_until = 0.0
_cool: dict[str, float] = {}
_held: dict[str, bool] = {}
_melee_next = 0
_skill_next = 0
_flying = False
_landing = False
_hover = HOVER
_mode = False
_auto_next = 0.0
_cloak_next = 0.0
_cloaked: bool | None = None
_armed = False
_suicide_until = 0.0
_aim: tuple[float, float, float] = (0.0, 0.0, 0.0)
_aim_actor = WeakPointer()
_target = WeakPointer()
_dummy = WeakPointer()
_comp = WeakPointer()
_ai_ready = WeakPointer()
_kernel_ref = WeakPointer()
_lengths: dict[str, float] = {}
_said: set[str] = set()
_diag: dict[str, int] = {}
_cool_said_at = -100.0
_method: str | None = None
_unplayable: set[str] = set()


def kit_for(b: UObject) -> Kit:
    global _kit, _melee_next, _skill_next
    if _kit is None or _kit_for() != b:
        _kit = _scan(b)
        _kit_for.replace(b)
        _melee_next = _skill_next = 0
        log(f"{b.Class.Name} 的招式：{_kit.describe(_weapon(b) is not None)}")
        if _kit.fixed:
            log(f"地面上不能走的身体：原生地面速度 {getattr(b, 'GroundSpeed', None)}（钻在地里按它移动）")
    return _kit


def reset() -> None:
    global _kit, _run, _run_move, _rooted, _steer, _attached, _attached_until, _flying, _landing
    global _suicide_until, _frozen, _armed, _mode, _hover, _auto_next, _cloak_next, _cloaked
    _kit = None
    _cloaked = None
    _kit_for.replace(None)
    _run = None
    _run_move = None
    _rooted = _steer = _attached = _flying = _landing = _frozen = _armed = _mode = False
    _hover = HOVER
    _attached_until = _suicide_until = _auto_next = _cloak_next = 0.0
    _cool.clear()
    _held.clear()
    _target.replace(None)
    _comp.replace(None)
    _ai_ready.replace(None)


def busy(clock: float) -> bool:
    return _run is not None


def rooted(clock: float) -> bool:
    """正在出整身的招，这时不推着身体走。"""
    return _run is not None and _rooted


def steering() -> bool:
    """招式自己在管身体的移动（冲锋、飞扑、俯冲），这时别写身体的速度。"""
    return _run is not None and _steer


def leaping() -> bool:
    """正在飞扑。这段时间物理和朝向都交给飞扑，别改回行走，也别每帧掰身体。"""
    return _run_move is not None and _run_move.kind == "leap"


def flying() -> bool:
    return _flying


def hover_height() -> float | None:
    """飞行中离地要保持的高度；正在降落时是 0；不在飞时是 None。"""
    if not _flying:
        return None
    return 0.0 if _landing else _hover


def in_mode() -> bool:
    """在第二种模式里（掠夺者冲锋、火蜘蛛蚁钻地、巨人狂暴）：身体处在模式自己的姿态，不能开枪。"""
    return _mode


def gun_allowed() -> bool:
    return not _mode


def held_in_place() -> bool:
    """在地面上不能走的身体（打谷兽、触手）：没钻进地里时只能转身。"""
    return _kit is not None and _kit.fixed and not _mode


def _active(kit: Kit) -> Kit:
    return kit.alt if _mode and kit.alt is not None else kit


def _empty(kit: Kit) -> bool:
    return not (kit.melee or kit.ranged or kit.grenade or kit.skills or kit.crouch)


def suicide_pending() -> bool:
    """刚放过自爆或飞扑：这时身体死掉是招式本身的结果，要按原生死亡处理。"""
    return _now < _suicide_until


# --- 和游戏打交道 -------------------------------------------------------------------------------------
def _mind() -> UObject | None:
    from . import body as B

    return B.session.mind() if B.session is not None else None


def _player() -> UObject | None:
    from . import body as B

    return B.session.player() if B.session is not None else None


def _kernel() -> UObject | None:
    k = _kernel_ref()
    if k is None:
        try:
            k = unrealsdk.find_class("GearboxGlobals").ClassDefaultObject.GetGearboxGlobals().GetBehaviorKernel()
        except Exception as e:  # noqa: BLE001
            warn_once("kernel", f"拿不到行为内核，招式的 AI 事件触发不了: {e!r}")
            return None
        _kernel_ref.replace(k)
    return k


def _bpd(b: UObject) -> UObject | None:
    """AI 定义的行为定义。装载机的写在 BehaviorProviderDefinition 里，AIBehaviorProviderDefinition 是空的。"""
    ai = _ai_def(b)
    if ai is None:
        return None
    for name in ("BehaviorProviderDefinition", "AIBehaviorProviderDefinition"):
        try:
            bpd = getattr(ai, name)
        except Exception:  # noqa: BLE001
            continue
        if bpd is not None:
            return bpd
    return None


def _ensure_ai(b: UObject) -> None:
    """招式的 AI 事件挂在身体的"AI"行为序列上。摘掉控制器后这个序列要是被关了，事件就不响，先打开。"""
    if _ai_ready() == b:
        return
    _ai_ready.replace(b)
    k, bpd = _kernel(), _bpd(b)
    if k is None or bpd is None:
        warn_once("noaibpd", "身体没有 AI 行为定义，招式的 AI 事件不会触发")
        return
    try:
        on = bool(k.IsBehaviorSequenceEnabled(ConsumerHandle=b.ConsumerHandle, ProviderDefinition=bpd, BehaviorSequenceName="AI"))
    except Exception as e:  # noqa: BLE001
        warn(f"查不到 AI 行为序列状态: {e!r}")
        return
    if on:
        log(f"AI 行为序列已开（{bpd.Name}）")
        return
    def enable() -> bool:
        k.ChangeBehaviorSequenceActivationStatus(
            ConsumerHandle=b.ConsumerHandle, ProviderDefinition=bpd, SequenceName="AI", ActivationStatusChanage=0
        )
        return bool(k.IsBehaviorSequenceEnabled(ConsumerHandle=b.ConsumerHandle, ProviderDefinition=bpd, BehaviorSequenceName="AI"))

    try:
        on = enable()
        if not on:
            # AI 定义的行为没登记到身体上（身体生成后 AI 没接手过）：照 AI 接手时那样登记一次
            k.IntializeBehaviorProviderForConsumer(ConsumerHandle=b.ConsumerHandle, ProviderDefinition=bpd)
            on = enable()
            log(f"AI 行为定义重新登记到身体上，AI 行为序列：{'已打开' if on else '仍然关着'}")
        else:
            log("AI 行为序列原本关着，已打开")
    except Exception as e:  # noqa: BLE001
        warn(f"打开 AI 行为序列失败: {e!r}")


def _event(b: UObject, name: str, output: int) -> None:
    """触发身体 AI 行为定义里某个动作事件的一个输出，和 AI 自己的 TriggerBehavior 一样。"""
    if not name or name == "None" or not alive(b):
        return
    k, bpd = _kernel(), _bpd(b)
    if k is None or bpd is None:
        return
    try:
        k.ActivateBehaviorEventFromScript(
            ConsumerHandle=b.ConsumerHandle, ProviderDefinition=bpd, EventName=name, EventOutputToActivate=output, Parameters=[]
        )
    except Exception as e:  # noqa: BLE001
        warn_once(f"event:{name}:{output}", f"触发 AI 事件 {name} 输出{output} 失败: {e!r}")
        return
    key = f"{name}:{output}"
    if key not in _said:
        _said.add(key)
        log(f"触发 AI 事件 {name} 输出{output}")


def _attach(b: UObject) -> None:
    """出招期间把 AI 控制器接回身体（只接上，不恢复 AI 的思考）。"""
    global _attached
    mind = _mind()
    if mind is None:
        warn_once("nomind", "身体没有 AI 控制器，朝目标发射的招式和近战伤害可能不生效")
        return
    try:
        if b.Controller != mind:
            b.Controller = mind
    except Exception as e:  # noqa: BLE001
        warn_once("attach", f"出招时接上 AI 控制器失败: {e!r}")
        return
    for name in ("Pawn", "MyGearboxPawn", "MyWillowPawn"):
        try:
            if getattr(mind, name) != b:
                setattr(mind, name, b)
        except Exception:  # noqa: BLE001
            pass
    if not _attached and "attach" not in _said:
        _said.add("attach")
        log("出招时接上 AI 控制器")
    _attached = True


def _detach(b: UObject) -> None:
    global _attached
    _attached = False
    try:
        if b.Controller is not None:
            b.Controller = None
        b.bRunPhysicsWithNoController = True
    except Exception as e:  # noqa: BLE001
        warn_once("detach", f"出招后摘掉 AI 控制器失败: {e!r}")


def _hostile(b: UObject, actor: UObject | None) -> bool:
    if actor is None or not alive(actor) or actor == b or actor == _player():
        return False
    if not is_a(actor, "Pawn"):
        return False
    try:
        if float(actor.Health) <= 0.0:
            return False
        return bool(b.IsEnemy(actor))
    except Exception:  # noqa: BLE001
        return False


def _dummy_at(b: UObject, point: tuple[float, float, float]) -> UObject | None:
    """准星没对着敌人时的目标：一个看不见的空粒子发射器，放在准星点上。"""
    d = _dummy()
    if d is None or not alive(d):
        try:
            d = b.Spawn(
                SpawnClass=unrealsdk.find_class("EmitterSpawnable"),
                SpawnLocation=vec(*point),
                SpawnRotation=rot(0, 0),
                bNoCollisionFail=True,
            )
        except Exception as e:  # noqa: BLE001
            warn_once("dummy", f"生成准星目标失败: {e!r}")
            return None
        if d is None:
            warn_once("dummy-none", "准星目标没生成出来")
            return None
        _dummy.replace(d)
        try:
            d.SetCollision(bNewColActors=False, bNewBlockActors=False)
            d.bCollideWorld = False
        except Exception:  # noqa: BLE001
            pass
        log("生成了准星目标")
    try:
        place(d, *point)
    except Exception:  # noqa: BLE001
        pass
    return d


def _destroy_dummy() -> None:
    d = _dummy()
    _dummy.replace(None)
    if d is not None and alive(d):
        try:
            d.Destroy()
        except Exception:  # noqa: BLE001
            pass


def _ai_component(mind: UObject) -> UObject | None:
    try:
        comp = mind.AIComponent
        if comp is not None:
            return comp
    except Exception:  # noqa: BLE001
        pass
    try:
        return mind.GetAIComponent()
    except Exception:  # noqa: BLE001
        return None


def _set_target(actor: UObject) -> None:
    if _target() == actor:
        return
    _target.replace(actor)
    mind = _mind()
    comp = _ai_component(mind) if mind is not None else None
    if comp is None:
        warn_once("nocomp", "AI 控制器没有 AI 组件，朝目标发射的招式找不到目标")
        return
    _comp.replace(comp)
    try:
        comp.SetScriptedTarget(actor)
    except Exception as e:  # noqa: BLE001
        warn_once("scripted", f"给 AI 组件设目标失败（还有钩子兜底）: {e!r}")


def _track_target(b: UObject) -> None:
    if _frozen:
        return
    actor = _aim_actor()
    if not _hostile(b, actor):
        actor = _dummy_at(b, _aim)
    if actor is not None:
        _set_target(actor)


def _smc(b: UObject) -> UObject | None:
    try:
        return b.SMComponent
    except Exception:  # noqa: BLE001
        return None


def _number(result: object) -> float:
    if isinstance(result, tuple):
        result = result[0] if result else None
    try:
        return float(result)
    except (TypeError, ValueError):
        return 0.0


def _current(b: UObject) -> UObject | None:
    smc = _smc(b)
    try:
        return smc.GetCurrent() if smc is not None else None
    except Exception:  # noqa: BLE001
        return None


def _playing(b: UObject, smd: UObject | None = None) -> bool:
    smc = _smc(b)
    if smc is None:
        return False
    try:
        return bool(smc.IsPlaying(smd)) if smd is not None else bool(smc.IsPlayingAny())
    except Exception:  # noqa: BLE001
        return False


def _via_play(b: UObject, smd: UObject, duration: float = 0.0) -> float:
    smc = _smc(b)
    try:
        return _number(smc.Play(smd, Duration=duration) if duration > 0.0 else smc.Play(smd))
    except TypeError:
        return _number(smc.Play(smd, None, None, "None", duration, 1.0))


def _via_server(b: UObject, smd: UObject, duration: float = 0.0) -> float:
    return _number(
        b.ServerSpecialMove_Play(
            NewSMD=smd, Data=None, CallbackObject=None, CallbackName="None", Duration=duration, PlayRateScale=1.0
        )
    )


_METHODS = (("Play", _via_play), ("ServerSpecialMove_Play", _via_server))


def _play(b: UObject, smd: UObject | None, hold: float = 0.0) -> float | None:
    """播放一个动作。返回 Play 报的时长（常常是 0），没放出来返回 None。
    hold 大于 0 时照原版作为持续时间传给 Play（飞扑的空中姿势要撑满滞空）。
    哪种调用方式放得出来事先不知道：依次试，试成了就记住。"""
    global _method
    if smd is None:
        return None
    if _smc(b) is None:
        warn_once("nosmc", "身体没有动作组件，放不了招式动画")
        return None
    name = str(smd.Name)
    if name in _unplayable:
        return None
    before = _current(b)
    order = [m for m in _METHODS if m[0] == _method] + [m for m in _METHODS if m[0] != _method]
    for label, fn in order:
        try:
            duration = fn(b, smd, hold)
        except Exception as e:  # noqa: BLE001
            warn_once(f"play:{label}:{name}", f"{label} 放 {name} 出错: {e!r}")
            continue
        cur = _current(b)
        if duration > 0.0 or (cur is not None and (cur == smd or cur != before)) or _playing(b, smd):
            if _method != label:
                log(f"招式动画用 {label} 放（{name}）")
            _method = label
            return duration
    _unplayable.add(name)
    warn(f"{name} 用哪种方式都放不出来")
    return None


def _stop_smd(b: UObject, smd: UObject | None) -> None:
    smc = _smc(b)
    if smc is None:
        return
    try:
        if smd is not None:
            smc.Stop(OldSMD=smd, bInterrupted=True)
        else:
            smc.StopAny(bInterrupted=True)
    except Exception:  # noqa: BLE001
        try:
            smc.StopAny(bInterrupted=True)
        except Exception as e:  # noqa: BLE001
            warn_once("stopsm", f"停不下招式动画: {e!r}")


def _length(smd: UObject | None) -> float:
    """动作动画的时长（秒）：动画序列长度 ÷ 播放速度。随机动作取最长的那个。读不出来是 0。"""
    if smd is None:
        return 0.0
    try:
        key = smd._path_name()
    except Exception:  # noqa: BLE001
        key = str(getattr(smd, "Name", ""))
    if key in _lengths:
        return _lengths[key]
    value = 0.0
    try:
        options = list(smd.RandomList)
    except Exception:  # noqa: BLE001
        options = None
    if options:
        value = max((_length(o.SMD) for o in options), default=0.0)
    else:
        try:
            want = str(smd.AnimName)
            for seq in smd.AnimSet.Sequences:
                if str(seq.SequenceName) == want:
                    rate = float(getattr(smd, "PlayRate", 1.0) or 1.0) * float(seq.RateScale or 1.0)
                    value = float(seq.SequenceLength) / max(0.05, rate)
                    break
        except Exception:  # noqa: BLE001
            value = 0.0
    _lengths[key] = value
    log(f"{getattr(smd, 'Name', key)} 动画时长 {value:.2f} 秒" if value > 0 else f"{getattr(smd, 'Name', key)} 读不出动画时长，看播放状态")
    return value


def _wait(b: UObject, smd: UObject, until=None):
    """等一个动作放完。读得出时长就按时长，读不出就等动作组件说放完了。"""
    length = _length(smd)
    t0 = _now
    while True:
        el = _now - t0
        if until is not None and until():
            return
        if length > 0.0:
            if el >= length:
                return
        elif el >= UNKNOWN_MAX or (el >= MIN_PLAY and not _playing(b, smd)):
            return
        yield


def _height(b: UObject) -> float:
    """身体脚下离地面多高。"""
    x, y, z = v3(b.Location)
    try:
        h = float(b.CylinderComponent.CollisionHeight)
    except Exception:  # noqa: BLE001
        h = 80.0
    try:
        hit, point = trace_world(b, (x, y, z - 5000.0), (x, y, z), (1.0, 1.0, 1.0))
    except Exception:  # noqa: BLE001
        return 0.0
    if not hit or point is None:
        return 5000.0
    return max(0.0, z - h - point[2])


ground_gap = _height


def _pawns(b: UObject):
    try:
        p = b.WorldInfo.PawnList
    except Exception:  # noqa: BLE001
        return
    n = 0
    while p is not None and n < 512:
        n += 1
        yield p
        try:
            p = p.NextPawn
        except Exception:  # noqa: BLE001
            return


def _enemy_in_front(b: UObject, radius: float, cone: float) -> UObject | None:
    bx, by, bz = v3(b.Location)
    fx, fy, _ = forward(b.Rotation)
    half = math.radians(cone) / 2.0
    for p in _pawns(b):
        if not _hostile(b, p):
            continue
        x, y, z = v3(p.Location)
        dx, dy = x - bx, y - by
        d = math.hypot(dx, dy)
        if d > radius or abs(z - bz) > 256.0:
            continue
        if d > 1.0 and math.acos(max(-1.0, min(1.0, (dx * fx + dy * fy) / d))) > half:
            continue
        return p
    return None


def _wall_ahead(b: UObject) -> bool:
    x, y, z = v3(b.Location)
    fx, fy, _ = forward(b.Rotation)
    try:
        r = float(b.CylinderComponent.CollisionRadius)
    except Exception:  # noqa: BLE001
        r = 60.0
    try:
        hit, _ = trace_world(b, (x + fx * (r + 80.0), y + fy * (r + 80.0), z + 30.0), (x, y, z + 30.0), (r * 0.5, r * 0.5, 20.0))
    except Exception:  # noqa: BLE001
        return False
    return hit


def _watch_cloak(b: UObject) -> None:
    """隐身是身体自己做的（潜猎者按护盾、钻地动作里的 SpecialMove_Cloak），只记下变化，方便对照原版。"""
    global _cloaked
    try:
        now = bool(b.bCloaked)
    except Exception:  # noqa: BLE001
        return
    if now != _cloaked:
        if _cloaked is not None or now:
            log(f"身体{'隐身' if now else '现身'}")
        _cloaked = now


def _region_list(b: UObject) -> list[UObject]:
    try:
        res = b.GetHitRegions()
    except Exception as e:  # noqa: BLE001
        warn_once("regions", f"读不到身体的受击部位: {e!r}")
        return []
    out: list[UObject] = []
    for item in res if isinstance(res, tuple) else (res,):
        if hasattr(item, "Name"):
            out.append(item)
            continue
        try:
            out.extend(x for x in item if hasattr(x, "Name"))
        except TypeError:
            pass
    return out


def _region_health(b: UObject, region: UObject) -> tuple[float, float] | None:
    try:
        res = b.GetHitRegionHealthValues(region)
    except Exception as e:  # noqa: BLE001
        warn_once("regionhp", f"读不到受击部位血量: {e!r}")
        return None
    nums = [float(x) for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, float)]
    return (nums[-2], nums[-1]) if len(nums) >= 2 else None


def _region_gone(b: UObject, word: str) -> bool:
    """名字含 word 的受击部位（巨人的头盔）血量归零了。"""
    found = False
    for r in _region_list(b):
        name = str(getattr(r, "Name", ""))
        hp = _region_health(b, r)
        key = f"region:{name}"
        if key not in _said:
            _said.add(key)
            log(f"受击部位 {name} 血量={hp}")
        if word not in name.lower():
            continue
        found = True
        if hp is not None and hp[1] > 0.0 and hp[0] <= 0.0:
            log(f"受击部位 {name} 被打掉了")
            return True
    if not found:
        warn_once(f"noregion:{word}", f"身体没有名字含 {word} 的受击部位，不会自动变身")
    return False


# --- 各类招式（生成器：每帧走一步）------------------------------------------------------------------
def _g_anim(b: UObject, move: Move, moving: bool):
    global _rooted
    v = move.pick(moving)
    smd = v.smd() if v is not None else None
    if smd is None:
        return
    _rooted = not v.torso
    _event(b, v.event, OUT_START)
    try:
        if _play(b, smd) is None:
            return
        if move.attack_out:
            _event(b, v.event, OUT_ATTACK)
        yield from _wait(b, smd)
    finally:
        _event(b, v.event, OUT_STOP)


def _still(move: Move, t0: float) -> bool:
    if move.hold and not _held.get(_run_role):
        return False
    return move.max_time <= 0.0 or _now - t0 < move.max_time


def _g_loop(b: UObject, move: Move, moving: bool):
    global _rooted
    _rooted = True
    ev = move.event
    loop = None
    finished = False
    _event(b, ev, OUT_START)
    try:
        start = move.start() if move.start is not None else None
        if start is not None and _play(b, start) is not None:
            _event(b, ev, LOOP_START_ANIM)
            yield from _wait(b, start)
        _event(b, ev, OUT_ATTACK)
        t0, n = _now, 0
        while n < move.loops and not _cancel and _still(move, t0):
            loop = move.loop() if move.loop is not None else None
            if loop is None or _play(b, loop) is None:
                break
            _event(b, ev, LOOP_LOOP_ANIM)
            n += 1
            yield from _wait(b, loop, until=lambda: _cancel or not _still(move, t0))
        if loop is not None:
            _stop_smd(b, loop)
        _event(b, ev, LOOP_STOP_ANIM)
        stop = move.stop() if move.stop is not None else None
        if stop is not None and _play(b, stop) is not None:
            yield from _wait(b, stop)
        finished = True
        log(f"{move.key} 循环了 {n} 次")
    finally:
        if not finished:
            _stop_smd(b, loop)
            _event(b, ev, LOOP_STOP_ANIM)
        _event(b, ev, OUT_STOP)


def _charge_range(a: UObject) -> tuple[float, float]:
    """原版冲锋只对这个距离内的目标出招：动作自己的 Range 最近值，射程限制里的最远值。"""
    near, far = CHARGE_RANGE
    try:
        near = max(near, float(a.Range.MinVal))
    except Exception:  # noqa: BLE001
        pass
    for limit in getattr(a, "Limits", None) or ():
        try:
            if limit is not None and float(limit.Range.MaxVal) > 0.0:
                far = float(limit.Range.MaxVal)
        except Exception:  # noqa: BLE001
            pass
    return near, max(near, far)


def _g_charge(b: UObject, move: Move, moving: bool):
    """原生冲锋：起步动画 → 冲刺姿态（持盾装载机的动画树在这个姿态下循环播 Charge_Loop）一路冲 →
    撞到敌人出拳 / 撞墙踉跄 / 冲过目标 MissDistance 落空收步。原版没有时间上限；
    准星目标的距离夹在原版出招距离内，再按一次 F 提前收招。"""
    from . import control

    global _rooted, _steer
    a = move.action()
    if a is None:
        return
    _rooted = _steer = True
    ev = move.event
    bx, by, _ = v3(b.Location)
    target = _aim_actor()
    tx, ty = (v3(target.Location)[:2]) if _hostile(b, target) else _aim[:2]
    near, far = _charge_range(a)
    goal = max(near, min(far, math.hypot(tx - bx, ty - by)))
    strike = float(getattr(a, "StrikeDistance", 0.0) or 300.0)
    miss = float(getattr(a, "MissDistance", 0.0) or 500.0)
    _event(b, ev, OUT_START)
    try:
        if _play(b, a.ChargeStart) is None:
            return
        _event(b, ev, CHARGE_GO)
        sprint = control.sprint_stance(b)
        control.hold_stance(b, sprint)
        stance = getattr(b, "CurrentStance", None)
        speed = control.native_speed(b) if sprint is not None and stance == sprint else CHARGE_PUSH
        if speed <= 0.0:
            speed = CHARGE_PUSH
        limit = (goal + miss) / speed + CHARGE_SLACK
        log(f"冲锋姿态 {getattr(stance, 'Name', None)}，速度 {speed:.0f}，冲 {goal + miss:.0f}（目标 {goal:.0f} + 冲过 {miss:.0f}）")
        t0, origin, last = _now, (bx, by), (bx, by)
        pushing = False
        outcome = "落空"
        while True:
            yield
            x, y, z = v3(b.Location)
            step = math.hypot(x - last[0], y - last[1])
            last = (x, y)
            el = _now - t0
            if not pushing and el > 0.3 and _dt > 0.0 and step / _dt < 150.0:
                pushing = True
                log("冲锋动画本身不带位移，由模组照冲刺姿态的速度推着走")
            if pushing:
                fx, fy, _ = forward(b.Rotation)
                b.Velocity = vec(fx * speed, fy * speed, float(b.Velocity.Z))
            if _enemy_in_front(b, strike, 80.0) is not None:
                outcome = "撞到敌人"
                break
            if _wall_ahead(b):
                outcome = "撞墙"
                break
            if _cancel:
                outcome = "收招"
                break
            if el >= limit or math.hypot(x - origin[0], y - origin[1]) >= goal + miss:
                break
        brake = speed if pushing and outcome != "撞墙" else 0.0
        if not brake:
            b.Velocity = vec(0.0, 0.0, float(b.Velocity.Z))
        smd, out = {
            "撞到敌人": (a.ChargeStrike, CHARGE_HIT),
            "撞墙": (a.ChargeHitWall, CHARGE_WALL),
            "落空": (a.ChargeStop, CHARGE_MISS),
            "收招": (a.ChargeStop, CHARGE_MISS),
        }[outcome]
        log(f"冲锋：{outcome}")
        # 收步动画播完才切回战斗姿态，速度在收步里慢慢降下来；先切姿态、速度一下归零，看起来像被打断
        if _play(b, smd) is not None:
            _event(b, ev, out)
            t1 = _now
            for _ in _wait(b, smd):
                if brake:
                    k = max(0.0, 1.0 - (_now - t1) / CHARGE_BRAKE)
                    fx, fy, _ = forward(b.Rotation)
                    b.Velocity = vec(fx * brake * k, fy * brake * k, float(b.Velocity.Z))
                yield
        else:
            _event(b, ev, out)
        b.Velocity = vec(0.0, 0.0, float(b.Velocity.Z))
        control.hold_stance(b, None)
    finally:
        if control._stance_hold is not None:
            control.hold_stance(b, None)
        _event(b, ev, OUT_STOP)


def _leap_target(b: UObject, a: UObject) -> UObject | None:
    """飞扑的落点：准星对着射程内的敌人就扑它，不然扑向准星点，距离夹在原版飞扑射程内。"""
    near, far = _leap_range(a)
    actor = _aim_actor()
    bx, by, bz = v3(b.Location)
    if _hostile(b, actor):
        x, y, _ = v3(actor.Location)
        if math.hypot(x - bx, y - by) <= far * 1.5:
            return actor
    dx, dy = _aim[0] - bx, _aim[1] - by
    d = math.hypot(dx, dy)
    if d < 1.0:
        fx, fy, _ = forward(b.Rotation)
        dx, dy, d = fx, fy, 1.0
    reach = max(near, min(d, far))
    tx, ty = bx + dx / d * reach, by + dy / d * reach
    tz = bz
    try:
        hit, point = trace_world(b, (tx, ty, bz - 2000.0), (tx, ty, bz + 300.0), (1.0, 1.0, 1.0))
        if hit and point is not None:
            tz = point[2] + 10.0
    except Exception:  # noqa: BLE001
        pass
    return _dummy_at(b, (tx, ty, tz))


def _aim_distance(b: UObject) -> float:
    bx, by, _ = v3(b.Location)
    actor = _aim_actor()
    x, y = v3(actor.Location)[:2] if _hostile(b, actor) else _aim[:2]
    return math.hypot(x - bx, y - by)


def _pick_leap(b: UObject, kit: Kit, moving: bool) -> Move | None:
    """按准星距离选原版会用的那种飞扑：距离落在谁的射程里用谁，都不在就用射程最近的；同样合适的，移动中用跑动版。"""
    leaps = kit.leaps or ([kit.leap] if kit.leap is not None else [])
    if not leaps:
        return None
    d = _aim_distance(b)

    def gap(m: Move) -> float:
        near, far = _leap_range(m.action())
        return max(0.0, near - d, d - far)

    best = min(gap(m) for m in leaps)
    pool = [m for m in leaps if gap(m) == best]
    return next((m for m in pool if m.run == moving), pool[0])


def _g_leap(b: UObject, move: Move, moving: bool):
    global _rooted, _steer, _frozen
    a = move.action()
    if a is None:
        return
    _rooted = _steer = True
    target = _leap_target(b, a)
    if target is None:
        warn("飞扑找不到落点")
        return
    _frozen = True
    _set_target(target)
    ev = move.event
    _event(b, ev, OUT_START)
    try:
        launch = getattr(a, "LaunchAnimation", None)
        if _play(b, launch) is not None:
            yield from _wait(b, launch)
        try:
            t = _number(b.StartLeapAtActor(Target=target, Options=a.Options))
        except Exception as e:  # noqa: BLE001
            warn(f"飞扑起跳失败: {e!r}")
            return
        log(f"飞扑起跳，预计 {t:.2f} 秒落地")
        # 原版空中只播没有根运动的姿势，弧线完全交给 StartLeapAtActor。
        # 每帧把根运动关掉、或把落点再放一次，都会和这段弧线对抢，于是全程抽搐。这里什么都不写。
        t0 = _now
        limit = min(LEAP_MAX, max(t, 0.35) + 0.5)
        state = {"air": False, "down": 0}

        def landed() -> bool:
            if int(b.Physics) == PHYS_FALLING:
                state["air"], state["down"] = True, 0
                return False
            if not state["air"]:
                return False
            state["down"] += 1
            return state["down"] >= 3 and (_height(b) <= 140.0 or _now - t0 > 0.3)

        # 原版（Action_LeapAtTarget.PlayIdle）把滞空时间作为持续时间传给空中姿势，空中姿势撑到落地；
        # 它放完、或提前落地（Landed 事件停掉它）才接落地动画。落地动画一开始就打范围伤害、炸起积雪，
        # 早放会在半空炸；空中姿势放完却不接，动画树又会按飞扑速度放跑步，腿快放成抽搐。
        idle = getattr(a, "InAirAttackIdleAnimation", None)
        replays = 0
        if _play(b, idle, t) is not None:
            while not landed():
                el = _now - t0
                if el >= limit or el >= t + 0.2:
                    break
                if el >= MIN_PLAY and not _playing(b, idle):
                    if el >= t - 0.15 or replays >= 3:
                        break
                    replays += 1
                    log(f"空中姿势在起跳后 {el:.2f} 秒就停了（预计 {t:.2f} 秒落地），续放")
                    _play(b, idle, t - el)
                yield
        land = getattr(a, "LandAnimation", None)
        log(f"飞扑接落地动画：起跳后 {_now - t0:.2f} 秒，离地 {_height(b):.0f}，"
            f"{'还在空中' if int(b.Physics) == PHYS_FALLING else '已落地'}")
        if _play(b, land) is not None:
            yield from _wait(b, land)
        while _now - t0 < limit and int(b.Physics) == PHYS_FALLING:
            yield
        log(f"飞扑结束：起跳后 {_now - t0:.2f} 秒，{'还在空中' if int(b.Physics) == PHYS_FALLING else '已落地'}")
    finally:
        _rooted = _steer = False
        _event(b, ev, OUT_STOP)


def _set_flying(b: UObject, on: bool) -> None:
    global _flying
    _flying = on
    try:
        if on:
            b.bCanFly = True
            b.SetPhysics(PHYS_FLYING)
            if int(b.Physics) != PHYS_FLYING:
                b.Physics = PHYS_FLYING
        else:
            b.SetPhysics(PHYS_FALLING)
        log(f"身体物理={int(b.Physics)}（{'起飞' if on else '降落'}）")
    except Exception as e:  # noqa: BLE001
        warn(f"切换飞行物理失败: {e!r}")


def _g_takeoff(b: UObject, move: Move, moving: bool):
    ev = move.event
    anim = move.start() if move.start is not None else None
    _event(b, ev, OUT_START)
    try:
        _event(b, ev, FLIGHT_SET_PHYSICS)
        _set_flying(b, True)
        if _play(b, anim) is not None:
            yield from _wait(b, anim)
        else:
            yield
    finally:
        _event(b, ev, OUT_STOP)


def _g_land(b: UObject, move: Move, moving: bool):
    global _landing
    ev = move.event
    anim = move.start() if move.start is not None else None
    _event(b, ev, OUT_START)
    try:
        _landing = True
        t0 = _now
        while _now - t0 < LAND_MAX and _height(b) > LAND_GAP:
            yield
        _landing = False
        _event(b, ev, FLIGHT_SET_PHYSICS)
        _set_flying(b, False)
        if _play(b, anim) is not None:
            yield from _wait(b, anim)
    finally:
        _landing = False
        _event(b, ev, OUT_STOP)


def _swoop_plan(a: UObject | None) -> tuple[int, list[float], float]:
    """俯冲的转向输出编号、各次出招的触发距离（第 i 个触发 Attack 之后第 i 个输出）、收尾距离。
    动作自己写了 BehaviorOutputs 的（拉克有 Attack2），转向的编号跟着变。"""
    if a is None:
        return SWOOP_TURN, [], 0.0
    try:
        names = [str(n) for n in a.BehaviorOutputs]
    except Exception:  # noqa: BLE001
        names = []
    turn = names.index("Turn") if "Turn" in names else SWOOP_TURN
    dists: list[float] = []
    for entry in getattr(a, "SwoopAttackDistances", None) or ():
        try:
            dists.append(float(entry.Distance))
        except Exception:  # noqa: BLE001
            pass
    try:
        close = float(a.SwoopCloseDistance)
    except Exception:  # noqa: BLE001
        close = 0.0
    return turn, dists, close


def _g_swoop(b: UObject, move: Move, moving: bool):
    """原生俯冲：开始 → 转向（切俯冲姿势）→ 冲向目标，离目标进入第几个出招距离就触发第几个出招输出 → 拉起 → 结束。"""
    global _steer
    ev = move.event
    turn, dists, close = _swoop_plan(move.action())
    fired = [False] * len(dists)
    target = _target()
    tx, ty, tz = v3(target.Location) if target is not None else _aim
    _steer = True
    _event(b, ev, OUT_START)
    try:
        _event(b, ev, turn)
        if not dists:
            _event(b, ev, OUT_ATTACK)
        try:
            speed = float(b.AirSpeed) * 2.5
        except Exception:  # noqa: BLE001
            speed = 750.0
        t0 = _now
        while _now - t0 < SWOOP_DIVE:
            yield
            x, y, z = v3(b.Location)
            reach = math.sqrt((tx - x) ** 2 + (ty - y) ** 2 + (tz - z) ** 2)
            for i, dist in enumerate(dists):
                if not fired[i] and reach <= dist:
                    fired[i] = True
                    _event(b, ev, OUT_ATTACK + i)
            gz = z - _height(b)
            dz_goal = max(tz, gz) + 150.0
            dx, dy, dz = tx - x, ty - y, dz_goal - z
            d = math.sqrt(dx * dx + dy * dy + dz * dz)
            if d < max(300.0, close):
                break
            b.Velocity = vec(dx / d * speed, dy / d * speed, dz / d * speed)
        _steer = False
        t1 = _now
        while _now - t1 < SWOOP_CLIMB:
            yield
    finally:
        _event(b, ev, OUT_STOP)


def _g_spin(b: UObject, move: Move, moving: bool):
    ev = move.event
    _event(b, ev, OUT_START)
    try:
        t0 = _now
        while _now - t0 < SPIN_TIME and not _cancel:
            yield
    finally:
        _event(b, ev, OUT_STOP)


_RUNNERS = {
    "anim": _g_anim,
    "loop": _g_loop,
    "charge": _g_charge,
    "leap": _g_leap,
    "takeoff": _g_takeoff,
    "land": _g_land,
    "swoop": _g_swoop,
    "spin": _g_spin,
}


# --- 出招 ---------------------------------------------------------------------------------------------
def _begin(b: UObject, move: Move, role: str, moving: bool) -> None:
    global _run, _run_move, _run_role, _cancel, _rooted, _steer, _suicide_until, _mode
    _rooted = _steer = _cancel = False
    _attach(b)
    _ensure_ai(b)
    _track_target(b)
    if move.suicide:
        _suicide_until = _now + SUICIDE_WINDOW
    kit = _kit
    if kit is not None and kit.alt is not None and move in (kit.mode_on, kit.mode_off):
        # 切模式的姿态在动作的开始输出里就换了，模式跟着它一起切
        from .control import key_label

        _mode = move is kit.mode_on
        if not _mode:
            tell(f"离开{kit.mode_name}")
        elif kit.mode_off is None:
            tell(f"进入{kit.mode_name}")
        else:
            tell(f"进入{kit.mode_name}，再按 {key_label(kit.mode_key)} 回来")
    spec = _summon(move)
    if spec is not None:
        summons.expect(b, spec[1])
    _run = _RUNNERS[move.kind](b, move, moving)
    _run_move, _run_role = move, role
    target = _target()
    log(f"出招 {move.key}（{role}），目标={getattr(target, 'Name', None)}")
    _step()


def _step() -> None:
    if _run is None:
        return
    try:
        next(_run)
    except StopIteration:
        _finish()
    except Exception as e:  # noqa: BLE001
        warn(f"招式 {getattr(_run_move, 'key', '?')} 出错: {e!r}")
        try:
            _run.close()
        except Exception:  # noqa: BLE001
            pass
        _finish(done=False)


def _finish(done: bool = True) -> None:
    global _run, _run_move, _rooted, _steer, _attached_until, _frozen, _armed
    move = _run_move
    _run = None
    _run_move = None
    _rooted = _steer = _frozen = False
    _attached_until = _now + ATTACH_GRACE
    summons.settle()
    if move is not None and move.cooldown > 0.0:
        _cool[move.key] = _now + move.cooldown
    kit = _kit
    if done and move is not None and kit is not None and move in (kit.arm, kit.arm_crawl) and not _armed:
        _armed = True
        tell("自爆已启动：再按一次左键引爆")


def _crawling(b: UObject) -> bool:
    try:
        return "crawl" in str(b.CurrentStance.Name).lower()
    except Exception:  # noqa: BLE001
        return False


def _arm_or_explode(b: UObject, kit: Kit, move: Move, pressed: set[str]) -> Move | None:
    """自爆装载机照原生先预热（示警、亮红光、立起自爆标记），预热完再按左键才引爆。"""
    if move is not kit.explode or kit.arm is None:
        return move
    if not _armed:
        return (kit.arm_crawl if _crawling(b) else None) or kit.arm
    return move if "fire" in pressed else None


def _cool_left(move: Move) -> float:
    return _cool.get(move.key, 0.0) - _now


def _ready(move: Move) -> bool:
    global _cool_said_at
    left = _cool_left(move)
    if left <= 0.0:
        return True
    if _now - _cool_said_at > 1.0:
        _cool_said_at = _now
        tell(f"大招冷却中，还剩 {math.ceil(left)} 秒")
    return False


def _summon(move: Move) -> tuple[str, str, int] | None:
    """这一招召唤什么：(动画词, 召唤物平衡词, 同时最多几个)。"""
    b = _body()
    if b is None:
        return None
    low = move.key.lower()
    return next((s for s in _species(b).summons if s[0] in low), None)


def _blocked(move: Move) -> str:
    """召唤物到了原版的上限就不能再放，返回原因。"""
    spec = _summon(move)
    if spec is None or spec[2] <= 0 or summons.count(spec[1]) < spec[2]:
        return ""
    return f"原版同时只有 {spec[2]} 个，等它被打掉再放"


def _next_skill(kit: Kit) -> Move | None:
    """F 有多个大招时轮流放；轮到的还在冷却或召唤物满了，就放下一个能放的。"""
    global _skill_next, _cool_said_at
    n = len(kit.skills)
    for i in range(n):
        idx = (_skill_next + i) % n
        m = kit.skills[idx]
        if _cool_left(m) <= 0.0 and not _blocked(m):
            _skill_next = idx + 1
            return m
    free = [m for m in kit.skills if not _blocked(m)]
    if free:
        _ready(min(free, key=_cool_left))
    elif _now - _cool_said_at > 1.0:
        _cool_said_at = _now
        tell(_blocked(kit.skills[0]))
    return None


def _choose(b: UObject, base: Kit, held: dict[str, bool], pressed: set[str], has_weapon: bool,
            moving: bool = False) -> tuple[Move, str] | None:
    global _melee_next
    kit = _active(base)
    for role in ("jump", "skill"):
        if role in pressed and base.alt is not None and not base.auto and base.mode_key == role:
            return (base.mode_off if _mode else base.mode_on), role
    if kit is not base and _empty(kit):
        return None
    if "jump" in pressed and not base.flies:
        move = (kit.land if _flying else kit.takeoff) or _pick_leap(b, kit, moving)
        if move is not None:
            return move, "jump"
    if "skill" in pressed and kit.skills:
        move = _next_skill(kit)
        if move is not None:
            return move, "skill"
    if "melee" in pressed:
        # 模式里没有自己的近战（掠夺者小兵没有冲锋近战），用平常那套
        melee = kit.melee or base.melee
        if _flying:
            if base.swoop is not None:
                return base.swoop, "melee"
        elif melee:
            move = melee[_melee_next % len(melee)]
            _melee_next += 1
            return move, "melee"
    if "grenade" in pressed and kit.grenade is not None:
        return kit.grenade, "grenade"
    if "crouch" in pressed and not base.flies and kit.crouch is not None:
        return kit.crouch, "crouch"
    if held.get("alt"):
        move = kit.right(has_weapon)
        if move is not None:
            return move, "alt"
    if held.get("fire") and not has_weapon:
        move = kit.left(False)
        if move is not None:
            move = _arm_or_explode(b, kit, move, pressed)
            return (move, "fire") if move is not None else None
    return None


def update(b: UObject, clock: float, keys: dict[str, tuple[bool, bool]], moving: bool, has_weapon: bool,
           aim_point: tuple[float, float, float], aim_actor: UObject | None) -> None:
    """每帧：正在出的招往下走一步；没在出招就按按键决定出哪一招。keys：按键用途 → (按住, 刚按下)。"""
    global _now, _dt, _aim, _cancel, _hover, _auto_next, _cloak_next
    _dt = max(0.0, clock - _now)
    _now = clock
    _body.replace(b)
    _aim = aim_point
    _aim_actor.replace(aim_actor)
    _held.clear()
    _held.update({k: v[0] for k, v in keys.items()})
    pressed = {k for k, v in keys.items() if v[1]}
    kit = kit_for(b)
    if kit.flies:
        if not _flying:
            _set_flying(b, True)
        climb = (1.0 if _held.get("jump") else 0.0) - (1.0 if _held.get("crouch") else 0.0)
        _hover = max(HOVER_MIN, min(HOVER_MAX, _hover + climb * HOVER_RATE * _dt))
    if _run is not None or _now < _attached_until:
        _track_target(b)
    if _run is not None:
        if _run_role in pressed and _run_move is not None and not _run_move.hold and _run_move.kind in ("loop", "spin", "charge"):
            _cancel = True
        _step()
        return
    if _now >= _cloak_next:
        _cloak_next = _now + CLOAK_POLL
        _watch_cloak(b)
    choice = _choose(b, kit, _held, pressed, has_weapon, moving)
    if kit.auto and kit.mode_on is not None and not _mode and _now >= _auto_next:
        _auto_next = _now + AUTO_POLL
        if _region_gone(b, kit.auto):
            choice = (kit.mode_on, "auto")
    if choice is not None:
        _begin(b, choice[0], choice[1], moving)
    elif _attached and _now >= _attached_until:
        _detach(b)


def release(b: UObject | None, clock: float | None = None) -> None:
    """收招（变回玩家、倒地、身体死亡时）：正在出的招按原生收尾，摘掉控制器，删掉准星目标。"""
    global _flying, _landing, _armed
    if _run is not None:
        try:
            _run.close()
        except Exception as e:  # noqa: BLE001
            warn_once("close", f"收招出错: {e!r}")
        _finish(done=False)
    if b is not None and alive(b):
        if _flying:
            _set_flying(b, False)
        _detach(b)
    _flying = _landing = _armed = False
    _destroy_dummy()
    _target.replace(None)


# --- 钩子 ---------------------------------------------------------------------------------------------
@hook("GearboxFramework.AIComponent:GetTarget", Type.PRE)
def _get_target(comp: UObject, _args, _ret, _func):
    """身体的 AI 组件被问"打谁"时，回答准星对着的敌人或准星目标。"""
    mine = _comp()
    if mine is None or comp != mine:
        return None
    t = _target()
    if t is None or not alive(t):
        return None
    return Block, t


def _diag_note(kind: str, beh: UObject, ctx: UObject) -> None:
    b = _body()
    if b is None or ctx is None or ctx != b:
        return
    name = str(getattr(beh, "Name", kind))
    n = _diag.get(name, 0)
    if n >= DIAG_TIMES:
        return
    _diag[name] = n + 1
    t = _target()
    log(f"原生{kind} {name} 触发：控制器={'在' if b.Controller is not None else '无'} 目标={getattr(t, 'Name', None)}")


@hook("WillowGame.Behavior_AIThrowProjectileAtTarget:ApplyBehaviorToContext", Type.PRE)
def _throw_diag(beh: UObject, args, _ret, _func) -> None:
    _diag_note("投射", beh, args.ContextObject)


@hook("WillowGame.Behavior_MeleeAttack:ApplyBehaviorToContext", Type.PRE)
def _melee_diag(beh: UObject, args, _ret, _func) -> None:
    _diag_note("近战", beh, args.ContextObject)


HOOKS = [_get_target, _throw_diag, _melee_diag]
