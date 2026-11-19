"""装载机自己的招式：玩家只替 AI 决定出哪一招、往哪打，招式本身照 AI 原样执行。

AI 出一招时做三件事，这里按同样的顺序做一遍：
1. 身体挂着 AI 控制器，AI 组件里有攻击目标。眼部激光、手雷、火箭、臂炮这些"朝目标扔东西"的行为
   靠它算弹道，近战靠它认出手的人。目标用准星对着的敌人；没对着敌人，就用放在准星点上的隐形目标。
2. 播放动作定义里的动画。伤害、子弹、音效、自爆都挂在动画的事件上。
3. 在开始、出招、循环、结束这些节点，触发 AI 行为定义里这个动作的事件输出
   （持盾装载机收放盾、喷火音效、过热、叉臂旋转标记、飞行标记都在这里）。

按键：左键 主攻击（有枪开枪，没枪放招牌远程），右键 眼部激光，G 手雷，F 大招（有冷却），
空格 起飞/降落/飞扑，C 蹲下眼部激光，V 近战（飞行中俯冲）。
"""

from __future__ import annotations

import math

import unrealsdk
from mods_base import hook
from unrealsdk.hooks import Block, Type
from unrealsdk.unreal import UObject, WeakPointer

from .util import alive, forward, is_a, log, place, rot, tell, trace_world, v3, vec, warn, warn_once

# 动作的行为输出编号，就是各动作类 BehaviorOutputs 里的顺序
OUT_START, OUT_STOP, OUT_ATTACK = 0, 1, 2
LOOP_START_ANIM, LOOP_LOOP_ANIM, LOOP_STOP_ANIM = 3, 4, 5
CHARGE_GO, CHARGE_HIT, CHARGE_WALL, CHARGE_MISS = 2, 3, 4, 5
FLIGHT_SET_PHYSICS = 2
SWOOP_TURN = 3

PHYS_WALKING, PHYS_FALLING, PHYS_FLYING = 1, 2, 4

ANIM_CLASSES = ("Action_AnimAttack", "Action_FlyAnimAttack")
MELEE_WORDS = ("melee", "stomp", "axe", "punch", "smash", "slam")

COOLDOWN = {"charge": 8.0, "flame": 10.0, "ion": 15.0, "backpod": 10.0, "spin": 8.0}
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
LAND_GAP = 60.0
LAND_MAX = 3.0
SWOOP_DIVE = 1.2
SWOOP_CLIMB = 0.8
SUICIDE_WINDOW = 15.0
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

    def pick(self, moving: bool) -> _Variant | None:
        live = [v for v in self.variants if v.smd() is not None]
        full = [v for v in live if not v.torso]
        torso = [v for v in live if v.torso]
        order = torso + full if moving else full + torso
        return order[0] if order else None


class Kit:
    def __init__(self) -> None:
        self.melee: list[Move] = []
        self.eye: Move | None = None
        self.armshot: Move | None = None
        self.grenade: Move | None = None
        self.crouch: Move | None = None
        self.explode: Move | None = None
        self.arm: Move | None = None
        self.arm_crawl: Move | None = None
        self.armgun: Move | None = None
        self.skill: Move | None = None
        self.leap: Move | None = None
        self.takeoff: Move | None = None
        self.land: Move | None = None
        self.swoop: Move | None = None
        self.unknown: list[str] = []

    def left(self, has_weapon: bool) -> Move | None:
        if has_weapon:
            return None
        return next((m for m in (self.armgun, self.explode, self.eye, self.armshot) if m is not None), None)

    def right(self, has_weapon: bool) -> Move | None:
        left = self.left(has_weapon)
        return next((m for m in (self.eye, self.armshot) if m is not None and m is not left), None)

    def describe(self, has_weapon: bool) -> str:
        def k(m: Move | None) -> str:
            return m.key if m is not None else "无"

        left = "开枪" if has_weapon else k(self.left(False))
        if self.explode is not None and self.arm is not None and not has_weapon:
            left = f"{k(self.arm)}→{left}"
        jump = "、".join(m.key for m in (self.takeoff, self.land, self.leap) if m is not None) or "无"
        melee = "、".join(m.key for m in self.melee) or "无"
        text = (
            f"左键={left} 右键={k(self.right(has_weapon))} G={k(self.grenade)} F={k(self.skill)} "
            f"空格={jump} C={k(self.crouch)} V={melee} 俯冲={k(self.swoop)}"
        )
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


def _scan(b: UObject) -> Kit:
    kit = Kit()
    ai = _ai_def(b)
    if ai is None:
        warn_once(f"noai:{b.Class.Name}", "读不到这台装载机的 AI 定义，找不到它的招式")
        return kit
    for cls in ANIM_CLASSES:
        for a in _children(cls, ai):
            smd = getattr(a, "AttackAnim", None)
            if smd is None:
                continue
            low = str(smd.Name).lower()
            if any(w in low for w in MELEE_WORDS):
                key = _base_key(str(smd.Name))
                move = next((m for m in kit.melee if _base_key(m.key) == key), None)
                if move is None:
                    kit.melee.append(_add_variant(None, a, smd))
                else:
                    _add_variant(move, a, smd)
            elif "grenade" in low:
                kit.grenade = _add_variant(kit.grenade, a, smd)
            elif "eyeblastcrouched" in low:
                kit.crouch = _add_variant(kit.crouch, a, smd)
            elif "eyeblast" in low:
                kit.eye = _add_variant(kit.eye, a, smd)
            elif "armshot" in low:
                kit.armshot = _add_variant(kit.armshot, a, smd)
            elif "explode" in low:
                kit.explode = _add_variant(kit.explode, a, smd)
                kit.explode.suicide = True
            else:
                kit.unknown.append(str(smd.Name))
    for a in _children("Action_AttackLoop", ai):
        loop = getattr(a, "LoopSMD", None)
        if loop is None:
            continue
        m = _loop_move(a, loop)
        low = m.key.lower()
        if "armgun" in low:
            m.hold = True
            kit.armgun = m
            continue
        if "flamethrower" in low:
            m.hold, m.max_time, m.cooldown = True, FLAME_MAX, COOLDOWN["flame"]
        elif "ion" in low:
            m.cooldown = COOLDOWN["ion"]
        elif "backpod" in low:
            m.cooldown = COOLDOWN["backpod"]
        else:
            m.cooldown = COOLDOWN["backpod"]
        kit.skill = kit.skill or m
    for a in _children("Action_ChargeTarget", ai):
        m = Move("charge", str(a.Name), a)
        m.cooldown = COOLDOWN["charge"]
        kit.skill = kit.skill or m
    for a in _children("Action_LeapAtTarget", ai):
        kit.leap = kit.leap or Move("leap", str(a.Name), a)
        kit.leap.suicide = True
    for a in _children("Action_SetFlight", ai):
        anim = getattr(a, "Anim", None)
        low = str(getattr(anim, "Name", "")).lower()
        kind = "takeoff" if "takeoff" in low else "land" if "land" in low else None
        if kind is None:
            kit.unknown.append(str(a.Name))
            continue
        m = Move(kind, str(anim.Name), a)
        m.start = WeakPointer(anim)
        setattr(kit, kind, getattr(kit, kind) or m)
    for a in _children("Action_SwoopAttack", ai):
        kit.swoop = kit.swoop or Move("swoop", str(a.Name), a)
    for a in _children("Action_PlayCustomAnimation", ai):
        # 自爆装载机引爆前的预热：举手示警、亮红光、报警声，并立起 Flag_SelfDestruct。断腿后换爬行版
        smd = getattr(a, "SpecialMove", None)
        low = str(getattr(smd, "Name", "")).lower()
        if smd is None or "selfdestruct" not in low:
            continue
        m = _add_variant(None, a, smd)
        m.attack_out = False
        if "legsgone" in low:
            kit.arm_crawl = kit.arm_crawl or m
        else:
            kit.arm = kit.arm or m
    kit.arm = kit.arm or kit.arm_crawl
    if kit.skill is None and _weapon(b) is None:
        # 没有枪的装载机（叉臂装载机）的"通用攻击"不是开枪，是它的招牌旋转
        for a in _children("Action_GenericAttack", ai):
            m = Move("spin", str(a.Name), a)
            m.cooldown = COOLDOWN["spin"]
            kit.skill = m
            break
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
    ("flamethrower", "喷火（按住，最长 10 秒，必定点燃）"),
    ("loaderion", "离子放电"),
    ("backpod", "背包火箭齐射"),
    ("takeoff", "起飞"),
    ("land", "降落"),
)
KIND_NAMES = {
    "charge": "举盾冲锋：冲向准星（最远约 2000），撞到敌人出拳（近战 ×3），撞墙会踉跄；冲锋中再按 F 提前收步",
    "spin": "叉臂旋转：贴身绞杀，旋转期间叉臂反弹子弹",
    "leap": "飞扑：跳向准星，落地就自爆",
    "swoop": "俯冲：从空中冲向准星并发火箭",
}


def _loader_code(b: UObject) -> str:
    from . import body as B

    name = B.session.loader_path if B.session is not None else ""
    try:
        name += str(b.BalanceDefinitionState.BalanceDefinition.Name)
    except Exception:  # noqa: BLE001
        pass
    up = name.upper()
    return next((code for code in LOADER_NAMES if f"LOADER{code}" in up), "")


def move_name(move: Move | None) -> str:
    if move is None:
        return ""
    if move.kind in KIND_NAMES:
        text = KIND_NAMES[move.kind]
    else:
        low = move.key.lower()
        text = next((t for word, t in MOVE_NAMES if word in low), move.key)
    if move.cooldown > 0.0:
        text += f"，冷却 {move.cooldown:.0f} 秒"
    return text


def help_text(b: UObject) -> tuple[str, str]:
    """变身后按说明键弹出的内容：这台装载机是谁、每个键放什么招。"""
    from .control import key_label

    kit = kit_for(b)
    code = _loader_code(b)
    title = LOADER_NAMES.get(code, "装载机") + " 的招式"
    armed = _weapon(b) is not None
    lines: list[str] = []

    def row(key: str, text: str) -> None:
        if text:
            lines.append(f"{key}：{text}")

    left = kit.left(armed)
    if armed:
        row("左键", "用它自己的武器开火（按住连发）")
    elif left is kit.explode and kit.arm is not None:
        row("左键", f"第一次按 {move_name(kit.arm)}，之后照原版进入自杀冲刺；再按一次 {move_name(kit.explode)}")
    else:
        row("左键", move_name(left))
    g, f, c, v = key_label("grenade"), key_label("skill"), key_label("crouch"), key_label("melee")
    row("右键", move_name(kit.right(armed)))
    row(g, move_name(kit.grenade))
    row(f, move_name(kit.skill))
    if kit.takeoff is not None or kit.land is not None:
        row(key_label("jump"), "起飞 / 降落（飞行中 WASD 照常移动）")
    elif kit.leap is not None:
        row(key_label("jump"), move_name(kit.leap))
    row(c, move_name(kit.crouch))
    if kit.melee:
        names = []
        for m in kit.melee:
            n = move_name(m)
            if n not in names:
                names.append(n)
        row(v, "、".join(names) + ("（左右轮流）" if len(kit.melee) > 1 else ""))
    if kit.swoop is not None:
        row(f"{v}（飞行中）", move_name(kit.swoop))
    absent = [k for k, m in (("右键", kit.right(armed)), (g, kit.grenade), (f, kit.skill), (c, kit.crouch)) if m is None]
    if not kit.melee:
        absent.append(v)
    if absent:
        lines.append(f"这台装载机原生没有的招：{'、'.join(absent)}")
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
_flying = False
_landing = False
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
    global _kit, _melee_next
    if _kit is None or _kit_for() != b:
        _kit = _scan(b)
        _kit_for.replace(b)
        _melee_next = 0
        log(f"{b.Class.Name} 的招式：{_kit.describe(_weapon(b) is not None)}")
    return _kit


def reset() -> None:
    global _kit, _run, _run_move, _rooted, _steer, _attached, _attached_until, _flying, _landing
    global _suicide_until, _frozen, _armed
    _kit = None
    _kit_for.replace(None)
    _run = None
    _run_move = None
    _rooted = _steer = _attached = _flying = _landing = _frozen = _armed = False
    _attached_until = _suicide_until = 0.0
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


def flying() -> bool:
    return _flying


def hover_height() -> float | None:
    """飞行中离地要保持的高度；正在降落时是 0；不在飞时是 None。"""
    if not _flying:
        return None
    return 0.0 if _landing else HOVER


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
        warn_once("noaibpd", "这台装载机没有 AI 行为定义，招式的 AI 事件不会触发")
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


def _via_play(b: UObject, smd: UObject) -> float:
    smc = _smc(b)
    try:
        return _number(smc.Play(smd))
    except TypeError:
        return _number(smc.Play(smd, None, None, "None", 0.0, 1.0))


def _via_server(b: UObject, smd: UObject) -> float:
    return _number(
        b.ServerSpecialMove_Play(
            NewSMD=smd, Data=None, CallbackObject=None, CallbackName="None", Duration=0.0, PlayRateScale=1.0
        )
    )


_METHODS = (("Play", _via_play), ("ServerSpecialMove_Play", _via_server))


def _play(b: UObject, smd: UObject | None) -> float | None:
    """播放一个动作。返回 Play 报的时长（常常是 0），没放出来返回 None。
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
            duration = fn(b, smd)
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


def _leap_target(b: UObject) -> UObject | None:
    actor = _aim_actor()
    bx, by, bz = v3(b.Location)
    if _hostile(b, actor):
        x, y, _ = v3(actor.Location)
        if math.hypot(x - bx, y - by) <= LEAP_RANGE * 1.5:
            return actor
    dx, dy = _aim[0] - bx, _aim[1] - by
    d = math.hypot(dx, dy)
    if d < 1.0:
        fx, fy, _ = forward(b.Rotation)
        dx, dy, d = fx, fy, 1.0
    reach = min(d, LEAP_RANGE)
    tx, ty = bx + dx / d * reach, by + dy / d * reach
    tz = bz
    try:
        hit, point = trace_world(b, (tx, ty, bz - 2000.0), (tx, ty, bz + 300.0), (1.0, 1.0, 1.0))
        if hit and point is not None:
            tz = point[2] + 10.0
    except Exception:  # noqa: BLE001
        pass
    return _dummy_at(b, (tx, ty, tz))


def _g_leap(b: UObject, move: Move, moving: bool):
    global _rooted, _steer, _frozen
    a = move.action()
    if a is None:
        return
    _rooted = _steer = True
    target = _leap_target(b)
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
        _play(b, getattr(a, "InAirAttackIdleAnimation", None))
        t0, air = _now, False
        while _now - t0 < LEAP_MAX:
            yield
            if int(b.Physics) == PHYS_FALLING:
                air = True
            elif air or _now - t0 > max(t, 0.3) + 0.5:
                break
        land = getattr(a, "LandAnimation", None)
        if _play(b, land) is not None:
            yield from _wait(b, land)
    finally:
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


def _g_swoop(b: UObject, move: Move, moving: bool):
    global _steer
    ev = move.event
    target = _target()
    tx, ty, tz = v3(target.Location) if target is not None else _aim
    _steer = True
    _event(b, ev, OUT_START)
    try:
        _event(b, ev, OUT_ATTACK)
        try:
            speed = float(b.AirSpeed) * 2.5
        except Exception:  # noqa: BLE001
            speed = 750.0
        t0 = _now
        while _now - t0 < SWOOP_DIVE:
            yield
            x, y, z = v3(b.Location)
            gz = z - _height(b)
            dz_goal = max(tz, gz) + 150.0
            dx, dy, dz = tx - x, ty - y, dz_goal - z
            d = math.sqrt(dx * dx + dy * dy + dz * dz)
            if d < 300.0:
                break
            b.Velocity = vec(dx / d * speed, dy / d * speed, dz / d * speed)
        _event(b, ev, SWOOP_TURN)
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
    global _run, _run_move, _run_role, _cancel, _rooted, _steer, _suicide_until
    _rooted = _steer = _cancel = False
    _attach(b)
    _ensure_ai(b)
    _track_target(b)
    if move.suicide:
        _suicide_until = _now + SUICIDE_WINDOW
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


def _ready(move: Move) -> bool:
    global _cool_said_at
    left = _cool.get(move.key, 0.0) - _now
    if left <= 0.0:
        return True
    if _now - _cool_said_at > 1.0:
        _cool_said_at = _now
        tell(f"大招冷却中，还剩 {math.ceil(left)} 秒")
    return False


def _missing(role: str, text: str) -> None:
    key = f"missing:{role}:{_kit_for()}"
    if key not in _said:
        _said.add(key)
        tell(text)


def _choose(b: UObject, kit: Kit, held: dict[str, bool], pressed: set[str], has_weapon: bool) -> tuple[Move, str] | None:
    global _melee_next
    if "jump" in pressed:
        move = (kit.land if _flying else kit.takeoff) or kit.leap
        if move is not None:
            return move, "jump"
        _missing("jump", "这台装载机原生没有跳跃类动作，空格不做")
    if "skill" in pressed:
        if kit.skill is None:
            _missing("skill", "这台装载机没有专属大招，F 不做")
        elif _ready(kit.skill):
            return kit.skill, "skill"
    if "melee" in pressed:
        if _flying:
            if kit.swoop is not None:
                return kit.swoop, "melee"
        elif kit.melee:
            move = kit.melee[_melee_next % len(kit.melee)]
            _melee_next += 1
            return move, "melee"
        else:
            _missing("melee", "这台装载机没有近战，V 不做")
    if "grenade" in pressed:
        if kit.grenade is not None:
            return kit.grenade, "grenade"
        _missing("grenade", "这台装载机没有扔手雷的动作")
    if "crouch" in pressed:
        if kit.crouch is not None:
            return kit.crouch, "crouch"
        _missing("crouch", "这台装载机原生没有蹲姿，C 不做")
    if held.get("alt"):
        move = kit.right(has_weapon)
        if move is not None:
            return move, "alt"
        if "alt" in pressed:
            _missing("alt", "这台装载机没有第二种远程攻击，右键不做")
    if held.get("fire") and not has_weapon:
        move = kit.left(False)
        if move is not None:
            move = _arm_or_explode(b, kit, move, pressed)
            return (move, "fire") if move is not None else None
        if "fire" in pressed:
            _missing("fire", "这台装载机没有远程攻击，用 V 近战")
    return None


def update(b: UObject, clock: float, keys: dict[str, tuple[bool, bool]], moving: bool, has_weapon: bool,
           aim_point: tuple[float, float, float], aim_actor: UObject | None) -> None:
    """每帧：正在出的招往下走一步；没在出招就按按键决定出哪一招。keys：按键用途 → (按住, 刚按下)。"""
    global _now, _dt, _aim, _cancel
    _dt = max(0.0, clock - _now)
    _now = clock
    _body.replace(b)
    _aim = aim_point
    _aim_actor.replace(aim_actor)
    _held.clear()
    _held.update({k: v[0] for k, v in keys.items()})
    pressed = {k for k, v in keys.items() if v[1]}
    kit = kit_for(b)
    if _run is not None or _now < _attached_until:
        _track_target(b)
    if _run is not None:
        if _run_role in pressed and _run_move is not None and not _run_move.hold and _run_move.kind in ("loop", "spin", "charge"):
            _cancel = True
        _step()
        return
    choice = _choose(b, kit, _held, pressed, has_weapon)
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
