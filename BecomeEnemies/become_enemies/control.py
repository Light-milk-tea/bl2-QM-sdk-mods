from __future__ import annotations

import math
import re

import unrealsdk
from mods_base import get_pc, hook
from unrealsdk.hooks import Block, Type
from unrealsdk.unreal import UObject, WeakPointer

from . import aggro, attacks
from . import body as B
from .util import (
    first_struct,
    forward,
    is_a,
    log,
    look_rot,
    place,
    rad_to_uu,
    rot,
    tell,
    trace_world,
    turn,
    v3,
    vec,
    warn_once,
)

RANGE = 30000.0
# 玩家键位里各动作的命令名 → 变身后的用途；读不到键位时用默认键
ROLE_COMMANDS = {
    "GBA_MELEE": "melee",
    "GBA_THROWGRENADE": "grenade",
    "GBA_USEACTIONSKILL": "skill",
    "GBA_DUCK": "crouch",
    "GBA_CROUCH": "crouch",
    "GBA_SPRINT": "sprint",
    "GBA_JUMP": "jump",
}
DEFAULT_KEYS = {
    "melee": {"V"},
    "grenade": {"G"},
    "skill": {"F"},
    "crouch": {"C"},
    "sprint": {"LeftShift"},
    "jump": {"SpaceBar"},
}
FLY_CLIMB = 400.0
REFIRE_EVERY = 0.1
BINDS_EVERY = 5.0
STEP_UP = 40.0
STUCK_FRAMES = 20
DIAG_AFTER = 3.0
FACE_MIN = 250.0

_binds: dict[str, set[str]] = {}
_binds_at = -100.0
_clock = 0.0
_fire_at = -1.0
_firing = False
_aim_point: tuple[float, float, float] | None = None
_aim_actor = WeakPointer()
_axes = (0.0, 0.0)
_moving = False
_down: dict[str, bool] = {}
_stance_hold: UObject | None = None
_sprint_told = False
_stance_at = -100.0
STANCE_EVERY = 0.0
STANCE_FIELDS = ("bCanUseAimOffsets", "RotationScale", "MovementStyle", "Turns", "bCanUseTurns")
_patched: dict[str, tuple[WeakPointer, dict[str, object]]] = {}
_run_fast: tuple[str, WeakPointer] | None = None
_stance_given_up = False
_want_yaw: int | None = None
_off_since: float | None = None
FACE_OFF = 3000
FACE_GIVE_UP = 1.0
_diag_body: UObject | None = None
_diag_at = 0.0
_walked = 0.0
_move_ok = 0
_move_calls = 0
_teleports = 0
_stuck = 0
_blockers_seen: set[str] = set()
_seen_body: UObject | None = None
_after_loc: tuple[float, float, float] | None = None
_physics_ok = False
_was_moving = False
_moving_time = 0.0
_phys_total = 0.0


# --- 输入 ---------------------------------------------------------------------------------------------
def _find_binds(pc: UObject) -> dict[str, set[str]]:
    """按游戏自己的键位找出前后左右（aBaseY 前后，aStrafe 左右）和近战、手雷、技能、蹲、冲刺、跳的键。"""
    try:
        binds = [(str(b.Name), str(b.Command)) for b in pc.PlayerInput.Bindings]
    except Exception:  # noqa: BLE001
        return {}
    which: dict[str, str] = {}
    for name, cmd in binds:
        low = cmd.lower()
        m = re.search(r"speed\s*=\s*([-+]?[0-9]*\.?[0-9]+)", low)
        sign = float(m.group(1)) if m else 1.0
        if "abasey" in low:
            which[name] = "forward" if sign > 0 else "back"
        elif "astrafe" in low:
            which[name] = "right" if sign > 0 else "left"
    out: dict[str, set[str]] = {k: set() for k in ("forward", "back", "left", "right", *DEFAULT_KEYS)}
    for name, cmd in binds:
        if name.upper().startswith("GBA_"):
            continue
        d = which.get(cmd.strip())
        role = ROLE_COMMANDS.get(cmd.strip().upper())
        if d:
            out[d].add(name)
        elif name in which:
            out[which[name]].add(name)
        elif role:
            out[role].add(name)
    return out if any(out.values()) else {}


def _held_keys(pc: UObject) -> set[str]:
    try:
        return {str(k) for k in pc.PlayerInput.PressedKeys}
    except Exception:  # noqa: BLE001
        return set()


KEY_LABELS = {"SpaceBar": "空格", "LeftShift": "左Shift", "RightShift": "右Shift", "LeftControl": "左Ctrl",
              "LeftAlt": "左Alt", "MiddleMouseButton": "鼠标中键", "ThumbMouseButton": "鼠标侧键",
              "ThumbMouseButton2": "鼠标侧键2"}


def key_label(role: str) -> str:
    """招式说明里显示的键名：玩家自己绑的键，读不到就用默认键。"""
    keys = (_binds.get(role) if _binds else None) or DEFAULT_KEYS.get(role, set())
    return " / ".join(KEY_LABELS.get(k, k) for k in sorted(keys)) or "?"


def key_state(pc: UObject, role: str, held: set[str] | None = None) -> tuple[bool, bool]:
    """(按住, 刚按下)。玩家本体藏起来后游戏自己的近战、手雷、技能都不会触发，所以直接看绑给它们的键。"""
    keys = (_binds.get(role) if _binds else None) or DEFAULT_KEYS.get(role, set())
    down = bool(keys & (held if held is not None else _held_keys(pc)))
    pressed = down and not _down.get(role, False)
    _down[role] = down
    return down, pressed


def melee_pressed(pc: UObject) -> bool:
    return key_state(pc, "melee")[1]


def move_input(pc: UObject) -> tuple[float, float]:
    """(前后, 左右)，各在 -1..1。先看按住的键，读不到再看输入轴。"""
    global _binds, _binds_at
    if _clock - _binds_at >= BINDS_EVERY or _clock < _binds_at:
        _binds = _find_binds(pc)
        _binds_at = _clock
    if _binds:
        try:
            held = {str(k) for k in pc.PlayerInput.PressedKeys}
            fwd = (1.0 if _binds["forward"] & held else 0.0) - (1.0 if _binds["back"] & held else 0.0)
            right = (1.0 if _binds["right"] & held else 0.0) - (1.0 if _binds["left"] & held else 0.0)
            return fwd, right
        except Exception:  # noqa: BLE001
            pass
    fwd, right = _axes
    return max(-1.0, min(1.0, fwd)), max(-1.0, min(1.0, right))


# --- 准星 ---------------------------------------------------------------------------------------------
def _camera(pc: UObject, pawn: UObject) -> tuple[float, float, float]:
    try:
        cam = v3(pawn.Cached3rdPersonCamLoc)
        if cam != (0.0, 0.0, 0.0):
            return cam
    except Exception:  # noqa: BLE001
        pass
    try:
        loc = first_struct(pc.GetPlayerViewPoint(), "X")
        if loc is not None:
            return v3(loc)
    except Exception:  # noqa: BLE001
        pass
    x, y, z = v3(pawn.Location)
    return x, y, z + float(pawn.BaseEyeHeight)


def crosshair(pc: UObject, pawn: UObject, b: UObject) -> tuple[tuple[float, float, float], UObject | None]:
    """准星对着的点和物体：从镜头沿视线打一条射线（从身体发出，忽略身体自己和藏起来的玩家）。"""
    start = _camera(pc, pawn)
    d = forward(pc.Rotation)
    end = tuple(s + x * RANGE for s, x in zip(start, d))
    for _ in range(3):
        try:
            result = b.Trace(
                vec(0.0, 0.0, 0.0),
                vec(0.0, 0.0, 0.0),
                vec(*end),
                vec(*start),
                True,
            )
        except Exception as e:  # noqa: BLE001
            warn_once("trace", f"准星射线不可用，按视线方向开火: {e!r}")
            return end, None
        items = result if isinstance(result, tuple) else (result,)
        hit_actor = items[0] if items and not hasattr(items[0], "X") else None
        hit = first_struct(result, "X")
        if hit is None or (hit_actor is None and v3(hit) == (0.0, 0.0, 0.0)):
            return end, None
        point = v3(hit)
        if hit_actor is not None and hit_actor == pawn:
            start = tuple(p + x * 5.0 for p, x in zip(point, d))
            continue
        return point, hit_actor
    return end, None


def crosshair_point(pc: UObject, pawn: UObject, b: UObject) -> tuple[float, float, float]:
    return crosshair(pc, pawn, b)[0]


def aim_for(start_fire) -> object:
    """从枪口指向准星点。用眼睛或身体中心算方向时，枪在身侧偏低，弹着点就会偏到准星左下方。"""
    pc = get_pc()
    point = _aim_point
    origin = None
    try:
        b = B.body()
        if b is not None:
            origin = B.gun_point(b)
    except Exception:  # noqa: BLE001
        origin = None
    if origin is None:
        try:
            origin = v3(start_fire)
        except Exception:  # noqa: BLE001
            origin = None
    if point is None or origin is None:
        return pc.Rotation
    d = forward(pc.Rotation)
    ahead = sum((p - o) * x for p, o, x in zip(point, origin, d))
    if ahead < 50.0:
        return pc.Rotation
    return look_rot(origin, point)


# --- 开火 ---------------------------------------------------------------------------------------------
def _weapon(b: UObject) -> UObject | None:
    try:
        return b.Weapon
    except Exception:  # noqa: BLE001
        return None


def _fire(b: UObject, on: bool) -> None:
    """有枪的身体左键开枪（没枪的左键在 attacks 里放招牌招式）。"""
    global _firing
    weapon = _weapon(b)
    if weapon is None:
        _firing = False
        return
    try:
        if on:
            b.StartFire(0)
        else:
            b.StopFire(0)
    except Exception:  # noqa: BLE001
        try:
            weapon.StartFire(0) if on else weapon.StopFire(0)
        except Exception as e:  # noqa: BLE001
            warn_once("fire", f"身体开火失败: {e!r}")
    _firing = on


def _aim(b: UObject, point: tuple[float, float, float]) -> None:
    """让身体的上半身和枪口对着准星点，不再按丢失目标前的方向歪着。"""
    bx, by, bz = v3(b.Location)
    try:
        eye = bz + float(b.BaseEyeHeight)
    except Exception:  # noqa: BLE001
        eye = bz
    try:
        b.SetAimAtVector(vec(*point))
        b.bShouldUseAimAtVector = True
    except Exception as e:  # noqa: BLE001
        warn_once("aimat", f"写入身体瞄准点失败: {e!r}")
    try:
        b.SetRemoteViewPitch(int(look_rot((bx, by, eye), point).Pitch))
    except Exception as e:  # noqa: BLE001
        warn_once("aimpitch", f"写入身体俯仰失败: {e!r}")


def _body_stance(b: UObject, field: str) -> UObject | None:
    """体型定义里的某个姿态。持枪装载机的体型定义里没写，要顺着“动画父体型”往上找。"""
    try:
        body_class = b.BodyClass
    except Exception:  # noqa: BLE001
        return None
    for _ in range(4):
        if body_class is None:
            return None
        stance = getattr(body_class, field, None)
        if stance is not None:
            return stance
        body_class = getattr(body_class, "AnimationParentBody", None)
    return None


def _tree_stance(b: UObject, field: str) -> UObject | None:
    """动画树登记的是父体型那份姿态。掠夺者自己还有一份同名的，不在名单里，换上去树仍播散步。"""
    try:
        body = b.BodyClass
    except Exception:  # noqa: BLE001
        return None
    own = getattr(body, field, None)
    parent = getattr(body, "AnimationParentBody", None)
    shared = getattr(parent, field, None) if parent is not None else None
    try:
        scraped = list(getattr(body, "ScrapedStances", ()) or ())
    except Exception:  # noqa: BLE001
        scraped = []
    if shared is not None and scraped and shared in scraped and own not in scraped:
        return shared
    return _body_stance(b, field)


def _run_stance(b: UObject) -> UObject | None:
    return _tree_stance(b, "RunStance")


def sprint_stance(b: UObject) -> UObject | None:
    """体型自己的冲刺姿态。装载机原版没有主动冲刺，只有持盾装载机冲锋时用它（动画树里它对应 Charge_Loop）。"""
    return _body_stance(b, "SprintStance")


def ai_sprint_stance(b: UObject) -> UObject | None:
    """原版 AI 追人时换的冲刺姿态（疯子、霸王猿的 Stance_SprintRun）：AI 定义里 Behavior_SetStance 换上的那个。
    体型里的 SprintStance 不行：疯子的动画树不认它，换上后照别的姿态配迈腿节奏。幼崽另有 Stance_SprintRunBaby。"""
    global _run_fast
    ai = attacks._ai_def(b)
    if ai is None:
        return None
    try:
        key = ai._path_name()
    except Exception:  # noqa: BLE001
        return None
    if _run_fast is not None and _run_fast[0] == key:
        return _run_fast[1]()
    found = []
    try:
        for o in unrealsdk.find_all("Behavior_SetStance", exact=True):
            stance = getattr(o, "StanceType", None)
            if stance is None or "sprintrun" not in str(stance.Name).lower():
                continue
            # AI 定义下的子对象路径是 AIDef_X:AIBehaviorProviderDefinition_0.…，分隔符是冒号
            path = o._path_name()
            if path.startswith(key) and path[len(key):len(key) + 1] in (".", ":"):
                found.append(stance)
    except Exception as e:  # noqa: BLE001
        warn_once("aisprint", f"找原版冲刺姿态失败: {e!r}")
    baby = "baby" in str(ai.Name).lower()
    found.sort(key=lambda st: ("baby" in str(st.Name).lower()) != baby)
    stance = found[0] if found else None
    if stance is None:
        return None
    _run_fast = (key, WeakPointer(stance))
    log(f"原版冲刺姿态 {stance._path_name()}（速度系数 {getattr(stance, 'SpeedScale', None)}）")
    return stance


def hold_stance(b: UObject | None, stance: UObject | None) -> None:
    """招式期间指定身体的姿态（冲锋用冲刺姿态），传 None 回到战斗姿态。"""
    global _stance_hold
    _stance_hold = stance
    if b is not None:
        try:
            _combat_stance(b, force=True)
        except Exception as e:  # noqa: BLE001
            warn_once("holdstance", f"换招式姿态失败: {e!r}")


def _patch_run(b: UObject) -> UObject | None:
    return _patch(_run_stance(b), _body_stance(b, "PatrolStance"))


def _patch(run: UObject | None, patrol: UObject | None, aim: bool = True) -> UObject | None:
    """用身体自己的战斗或冲刺姿态（动画树只认它们，才会放原生跑步动画、按原生节奏迈腿），
    变身期间把它的移动和转身方式临时换成巡逻姿态的：原版这两个姿态按 AI 控制器的方向转身，
    控制器摘掉后身体就不跟准星转了。变回玩家时 restore_stances 还原。
    上半身瞄准只为枪口跟准星才打开（aim=True）；没枪的身体、冲刺和冲锋姿态照原版，打开了手臂和上身会跟着准星歪。"""
    if run is None:
        return None
    key = run._path_name()
    if key in _patched:
        return run
    saved = {name: getattr(run, name) for name in STANCE_FIELDS}
    if aim:
        run.bCanUseAimOffsets = True
    run.RotationScale = 1.0
    if patrol is not None:
        run.MovementStyle = patrol.MovementStyle
        run.Turns = patrol.Turns
        run.bCanUseTurns = patrol.bCanUseTurns
    _patched[key] = (WeakPointer(run), saved)
    log(f"变身期间战斗姿态 {key} 的移动方式照 {getattr(patrol, 'Name', None)}")
    return run


def restore_stances() -> None:
    for run_ref, saved in _patched.values():
        run = run_ref()
        if run is None:
            continue
        for name, value in saved.items():
            try:
                setattr(run, name, value)
            except Exception as e:  # noqa: BLE001
                warn_once(f"restore:{name}", f"还原战斗姿态 {name} 失败: {e!r}")
    _patched.clear()


def _combat_stance(b: UObject, force: bool = False) -> None:
    """没被惊动的 AI 处在巡逻姿态，这个姿态关掉了上半身瞄准，枪就一直斜着端。换成战斗姿态并保持住；
    招式指定了姿态（冲锋）就换成那个。
    游戏自己换上的姿态（断腿爬行、自爆装载机预热后的自杀冲刺、离子装载机的电击姿态、飞行）不去动。"""
    global _stance_at
    if not force and _clock - _stance_at < STANCE_EVERY and _clock >= _stance_at:
        return
    _stance_at = _clock
    if _stance_given_up or attacks.flying():
        return
    patrol, run = _body_stance(b, "PatrolStance"), _run_stance(b)
    if attacks.in_mode():
        # 模式自己的姿态（掠夺者冲锋模式的 Stance_SprintCharge）是切模式的动作换上的，不去换；
        # 只照战斗姿态那样改转身方式，身体才跟准星转
        try:
            _patch(b.CurrentStance, patrol, aim=False)
        except Exception as e:  # noqa: BLE001
            warn_once("modestance", f"调整模式姿态失败: {e!r}")
        return
    held = _stance_hold
    try:
        stance = _patch(held or run, patrol, aim=held is None and _weapon(b) is not None)
    except Exception as e:  # noqa: BLE001
        warn_once("aimstance", f"调整战斗姿态失败: {e!r}")
        stance = None
    if stance is None:
        warn_once(f"nostance:{b.Class.Name}", "找不到身体的战斗姿态，枪口可能不跟准星")
        return
    try:
        current = b.CurrentStance
        if current == stance:
            return
        mine = [x for x in (patrol, run, sprint_stance(b), ai_sprint_stance(b)) if x is not None]
        current_name = str(getattr(current, "Name", "")).lower()
        # 爬行、自杀冲刺、受伤是游戏自己换上的，不去覆盖。其余认不出的姿态挡不住玩家按住的冲刺。
        if any(w in current_name for w in ("crawl", "suicide", "injured")):
            return
        if held is None and current is not None and not any(current == x for x in mine) and "flying" not in current_name:
            return
        override = getattr(b, "OverrideStance", None)
        if held is None and override is not None and any(override == x for x in mine):
            # 不是体型默认的姿态（AI 的冲刺）SetStance 记在覆盖姿态上，压着默认姿态；原版退出时是 ClearStance
            b.ClearStance()
            if b.CurrentStance == stance:
                log(f"身体清掉覆盖姿态 {getattr(override, 'Name', None)}，回到战斗姿态 {stance.Name}")
                return
        b.SetStance(stance)
        if b.CurrentStance == stance:
            log(f"身体换成{'招式' if held is not None else '战斗'}姿态 {stance.Name}")
        else:
            warn_once(f"stancefail:{stance.Name}", f"换姿态没成功，当前姿态={getattr(b.CurrentStance, 'Name', None)}")
    except Exception as e:  # noqa: BLE001
        warn_once("stance", f"换姿态失败: {e!r}")


def _sprint_hold(b: UObject, on: bool) -> None:
    """原版会跑起来追人的敌人（疯子、霸王猿）：按住冲刺键时换原版 AI 追人用的冲刺姿态，松开回战斗姿态。"""
    if attacks.busy(_clock) or attacks.in_mode():
        return
    want = ai_sprint_stance(b) if on else None
    if on and want is None:
        warn_once(f"nosprint:{b.Class.Name}", "原版 AI 里没有追人的冲刺姿态，冲刺键不做事")
        return
    if _stance_hold != want:
        hold_stance(b, want)


def _sprint_key(pressed: bool) -> None:
    """原版敌人不会主动冲刺（AI 只在招式里换冲刺姿态），冲刺键不做事，第一次按时提示一下。"""
    global _sprint_told
    if pressed and not _sprint_told:
        _sprint_told = True
        tell("原版没有主动冲刺，冲刺键不做事")


def _check_facing(b: UObject) -> None:
    """朝向被游戏改掉时只记一笔。不能因此换回巡逻：掠夺者会停在散步上，步子还按跑步的速度快放。"""
    global _off_since
    if _want_yaw is None or _stance_given_up:
        return
    try:
        diff = abs(((int(b.Rotation.Yaw) - _want_yaw + 32768) & 0xFFFF) - 32768)
    except Exception:  # noqa: BLE001
        return
    if diff < FACE_OFF or attacks.busy(_clock) or attacks.in_mode():
        _off_since = None
        return
    if _off_since is None:
        _off_since = _clock
        return
    if _clock - _off_since < FACE_GIVE_UP:
        return
    _off_since = None
    warn_once(
        "facing",
        f"身体朝向被游戏改掉（想要 {_want_yaw}，实际 {int(b.Rotation.Yaw)}，差 {diff}，"
        f"姿态 {getattr(b.CurrentStance, 'Name', None)}），保持持枪姿态",
    )


def release(b: UObject | None) -> None:
    global _aim_point, _stance_hold
    if b is not None and _firing:
        _fire(b, False)
    attacks.release(b, _clock)
    attacks.reset()
    _stance_hold = None
    _down.clear()
    _aim_actor.replace(None)
    restore_stances()
    if b is not None:
        try:
            b.bShouldUseAimAtVector = False
        except Exception:  # noqa: BLE001
            pass
    _aim_point = None


# --- 每帧 ---------------------------------------------------------------------------------------------
def tick(pc: UObject, pawn: UObject, b: UObject, s, dt: float) -> None:
    global _clock, _fire_at, _aim_point, _moving, _want_yaw
    _clock += dt
    yaw = int(pc.Rotation.Yaw)
    fwd, right = (0.0, 0.0) if s.downed else move_input(pc)
    y = yaw * math.pi / 32768.0
    fx, fy = math.cos(y), math.sin(y)
    rx, ry = -fy, fx
    mx, my = fwd * fx + right * rx, fwd * fy + right * ry
    n = math.hypot(mx, my)
    _moving = n > 0.05
    if attacks.held_in_place():
        _moving = False
    if attacks.rooted(_clock) or attacks.held_in_place():
        mx, my, n = 0.0, 0.0, 0.0
    _reset_for(b)
    try:
        if int(b.Physics) == B.PHYS_NAVMESH and not attacks.leaping():
            b.SetPhysics(B.PHYS_WALKING)
            warn_once("navmesh", "身体被切回了导航网格行走，已改回普通行走")
    except Exception:  # noqa: BLE001
        pass
    try:
        if attacks.steering():
            pass
        elif attacks.flying():
            _fly(b, mx, my, n, dt)
        else:
            _drive(b, mx, my, n, dt)
    except Exception as e:  # noqa: BLE001
        warn_once("move", f"写入身体移动失败: {e!r}")
    _diagnose(pawn, b, n > 0.05, dt)

    _aim_point, actor = crosshair(pc, pawn, b)
    _aim_actor.replace(actor)
    if attacks.leaping():
        # 飞扑自己带着身体转。每帧再掰向准星，会和飞扑的位移抢，飞出一段就抽搐。
        _off_since = None
    else:
        _check_facing(b)
        bx, by, _ = v3(b.Location)
        ax, ay, _ = _aim_point
        if math.hypot(ax - bx, ay - by) > FACE_MIN:
            # 镜头偏在肩膀一侧，准星点不在镜头正前方；身体对着准星点转，开火时身子才是正的
            yaw = rad_to_uu(math.atan2(ay - by, ax - bx))
        facing = rot(0, yaw)
        _want_yaw = yaw
        try:
            turn(b, facing)
            b.DesiredRotation = facing
            mind = s.mind()
            if mind is not None:
                mind.SetRotation(rot(int(pc.Rotation.Pitch), yaw))
                mind.Focus = None
        except Exception as e:  # noqa: BLE001
            warn_once("face", f"写入身体朝向失败: {e!r}")
    held = _held_keys(pc)
    keys = {role: key_state(pc, role, held) for role in DEFAULT_KEYS}
    keys["fire"] = (s.fire_held, s.fire_held and not _down.get("fire", False))
    keys["alt"] = (s.alt_held, s.alt_held and not _down.get("alt", False))
    _down["fire"], _down["alt"] = s.fire_held, s.alt_held
    if s.downed:
        # 原版为生存而战只能开枪，近战、手雷、技能都不行
        keys = {role: (state if role == "fire" else (False, False)) for role, state in keys.items()}
    sprint_held, sprint_pressed = keys.pop("sprint")
    if attacks.leaping():
        # 飞扑全程不再改姿态、不再把上身掰向准星。这两样原版飞扑都没有，每帧写一次身体就会抽。
        pass
    else:
        if getattr(getattr(s, "species", None), "sprint", False):
            _sprint_hold(b, sprint_held and _moving)
        else:
            _sprint_key(sprint_pressed)
        _combat_stance(b)
        _aim(b, _aim_point)

    weapon = _weapon(b) if attacks.gun_allowed() else None
    attacks.update(b, _clock, keys, _moving, weapon is not None, _aim_point, _aim_actor())
    if s.fire_held and weapon is not None and not attacks.busy(_clock):
        if not _firing or _clock - _fire_at >= REFIRE_EVERY:
            _fire_at = _clock
            busy = False
            try:
                busy = bool(weapon.IsFiring())
            except Exception:  # noqa: BLE001
                pass
            if not busy:
                _fire(b, True)
    elif _firing:
        _fire(b, False)


def _reset_for(b: UObject) -> None:
    global _seen_body, _after_loc, _physics_ok, _was_moving, _moving_time, _phys_total
    global _want_yaw, _off_since, _stance_given_up, _stance_at, _run_fast
    if _seen_body is not None and _seen_body == b:
        return
    _seen_body = b
    _run_fast = None
    _ground_base.pop(id(b), None)
    _want_yaw = _off_since = None
    _stance_given_up = False
    _stance_at = -100.0
    _after_loc = None
    _physics_ok = False
    _was_moving = False
    _moving_time = 0.0
    _phys_total = 0.0


_ref_logged: set[str] = set()
_ground_base: dict[int, float] = {}
_STANCE_SLOT = (
    ("STANCE_Patrol", "PatrolStance"),
    ("STANCE_Run", "RunStance"),
    ("STANCE_Sprint", "SprintStance"),
    ("STANCE_Injured", "InjuredStance"),
    ("STANCE_Crouch", "CrouchStance"),
)


def _is_rate_blend(node: UObject) -> bool:
    try:
        own = is_a(node, "WillowAnimNodeBlendByStance") or str(node.Class.Name) == "WillowAnimNodeBlendByStance"
        return own and bool(node.bApplyRateScale)
    except Exception:  # noqa: BLE001
        return False


def _anim_blends(b: UObject) -> list[UObject]:
    """这具身体动画树上、会按速度改迈腿节奏的姿态混合节点。先顺着网格上的树走；游戏里的树对不上时再按骨骼组件找。"""
    found: list[UObject] = []
    mesh = None
    try:
        mesh = b.Mesh
        root = mesh.Animations
    except Exception:  # noqa: BLE001
        root = None
    stack = [root]
    seen: set[int] = set()
    while stack:
        node = stack.pop()
        if node is None:
            continue
        mark = id(node)
        if mark in seen:
            continue
        seen.add(mark)
        if _is_rate_blend(node):
            found.append(node)
        try:
            kids = node.Children
        except Exception:  # noqa: BLE001
            kids = None
        for child in kids or ():
            stack.append(getattr(child, "Anim", None))
    if found or mesh is None:
        return found
    try:
        for node in unrealsdk.find_all("WillowAnimNodeBlendByStance", exact=True):
            if getattr(node, "SkelComponent", None) == mesh and _is_rate_blend(node):
                found.append(node)
                break
    except Exception:  # noqa: BLE001
        pass
    return found


def _stance_index(b: UObject, node: UObject, stance: UObject) -> int | None:
    """动画节点里当前姿态是第几个子节点。先对上额外姿态，再对上巡逻、跑步这些默认槽。"""
    try:
        defaults = [str(x) for x in node.DefaultStances]
    except Exception:  # noqa: BLE001
        defaults = []
    try:
        extras = list(node.ChildStanceTypes)
    except Exception:  # noqa: BLE001
        extras = []
    for i, extra in enumerate(extras):
        if extra == stance:
            return len(defaults) + i
    slots = {label: _tree_stance(b, field) for label, field in _STANCE_SLOT}
    for i, label in enumerate(defaults):
        if slots.get(label) == stance:
            return i
    return None


def _move_stance(b: UObject) -> UObject | None:
    """正常走和冲刺用的姿态。巡逻是很慢的散步，刚变身时会停在这一档，不要。"""
    try:
        stance = b.CurrentStance
    except Exception:  # noqa: BLE001
        stance = None
    if stance is None or "patrol" in str(getattr(stance, "Name", "")).lower():
        return _run_stance(b) or stance
    return stance


def reference_speed(b: UObject) -> float | None:
    """战斗跑步或冲刺那一档的参考速度。迈腿节奏 = 实际速度 ÷ 这个数。不读节点上默认选中的散步档。"""
    stance = _move_stance(b)
    if stance is None:
        return None
    for node in _anim_blends(b):
        idx = _stance_index(b, node, stance)
        if idx is None:
            continue
        try:
            speeds = [float(x) for x in node.ReferencesSpeeds]
        except Exception:  # noqa: BLE001
            continue
        if 0 <= idx < len(speeds) and speeds[idx] > 1.0:
            return speeds[idx]
    return None


def native_speed(b: UObject) -> float:
    """走路速度。散步档的系数不用。正常走按战斗跑步的参考速度，冲刺按冲刺姿态的参考速度。
    地面速度留着原来的数时，步频仍按地面速度算，所以把地面速度写成同一档。"""
    key = id(b)
    if key not in _ground_base:
        _ground_base[key] = float(b.GroundSpeed)
    base = _ground_base[key]
    stance = _move_stance(b)
    try:
        scale = float(stance.SpeedScale) if stance is not None else 1.0
    except Exception:  # noqa: BLE001
        scale = 1.0
    if scale < 1e-3:
        scale = 1.0
    authored = max(0.0, base * scale)
    ref = reference_speed(b)
    speed = authored if ref is None else ref
    try:
        b.GroundSpeed = speed / scale
    except Exception:  # noqa: BLE001
        pass
    if ref is not None:
        try:
            name = str(stance.Name)
        except Exception:  # noqa: BLE001
            name = "?"
        if name not in _ref_logged and abs(authored - ref) > 1.0:
            _ref_logged.add(name)
            log(f"迈腿按 {name} 的参考速度 {ref:.0f}（地面速度×系数是 {authored:.0f}）")
    return speed


def _approach(cur: float, target: float, step: float) -> float:
    return target if abs(target - cur) <= step else cur + math.copysign(step, target - cur)


def _drive(b: UObject, mx: float, my: float, n: float, dt: float) -> None:
    """交给游戏自己的行走物理：按原生速度和加速度起步、停下，走路动画也照原生节奏。
    上一帧物理没把身体推够一半距离，就由模组自己挪。"""
    global _after_loc, _physics_ok, _was_moving, _moving_time, _phys_total
    loc = v3(b.Location)
    moved = 0.0 if _after_loc is None else math.hypot(loc[0] - _after_loc[0], loc[1] - _after_loc[1])
    vx, vy, vz = v3(b.Velocity)
    speed = native_speed(b)
    accel = max(1.0, float(b.AccelRate))
    if n > 0.05:
        mx, my = mx / n, my / n
        tx, ty = mx * speed, my * speed
    else:
        tx = ty = 0.0
    nvx, nvy = _approach(vx, tx, accel * dt), _approach(vy, ty, accel * dt)
    now = math.hypot(nvx, nvy)
    if n > 0.05:
        if _was_moving:
            _phys_total += moved
            _physics_ok = moved >= now * dt * 0.5
        b.Acceleration = vec(mx * accel, my * accel, 0.0)
        b.Velocity = vec(nvx, nvy, vz)
        if not _physics_ok:
            _walk(b, nvx * dt, nvy * dt)
        _moving_time += dt
        _was_moving = True
    else:
        b.Acceleration = vec(0.0, 0.0, 0.0)
        b.Velocity = vec(nvx, nvy, vz)
        _was_moving = False
    _after_loc = v3(b.Location)


def _fly(b: UObject, mx: float, my: float, n: float, dt: float) -> None:
    """飞行中：水平照原生飞行速度走，高度保持在离地 HOVER（降落时一路降到地面）。"""
    if int(b.Physics) != attacks.PHYS_FLYING:
        b.SetPhysics(attacks.PHYS_FLYING)
    try:
        speed = float(b.AirSpeed)
    except Exception:  # noqa: BLE001
        speed = native_speed(b)
    accel = max(1.0, float(b.AccelRate))
    vx, vy, _ = v3(b.Velocity)
    tx, ty = ((mx / n * speed, my / n * speed) if n > 0.05 else (0.0, 0.0))
    nvx, nvy = _approach(vx, tx, accel * dt), _approach(vy, ty, accel * dt)
    want = attacks.hover_height() or 0.0
    gap = attacks.ground_gap(b)
    vz = max(-FLY_CLIMB, min(FLY_CLIMB, (want - gap) * 2.0))
    b.Acceleration = vec((mx / n * accel) if n > 0.05 else 0.0, (my / n * accel) if n > 0.05 else 0.0, 0.0)
    b.Velocity = vec(nvx, nvy, vz)


def _walk(b: UObject, dx: float, dy: float) -> None:
    """游戏物理推不够时由模组挪：先试带碰撞的 Move，不行就探路后直接放过去，再贴回地面。"""
    global _walked, _move_ok, _move_calls
    want = math.hypot(dx, dy)
    if want < 0.01:
        return
    x0, y0, _ = v3(b.Location)
    _move_calls += 1
    if b.Move(vec(dx, dy, 0.0)):
        _move_ok += 1
    x1, y1, _ = v3(b.Location)
    if math.hypot(x1 - x0, y1 - y0) < want * 0.5:
        _teleport_step(b, x0, y0, dx, dy)
        x1, y1, _ = v3(b.Location)
    gone = math.hypot(x1 - x0, y1 - y0)
    _walked += gone
    _note_stuck(b, gone < want * 0.25, dx / want, dy / want)


def _note_stuck(b: UObject, stuck: bool, ux: float, uy: float) -> None:
    global _stuck
    _stuck = _stuck + 1 if stuck else 0
    if _stuck == STUCK_FRAMES:
        _report_blocker(b, ux, uy)


def _report_blocker(b: UObject, ux: float, uy: float) -> None:
    """身体推不动时，用连物体一起探的射线看看前面是什么，每样东西记一次。
    是模组自己的东西（藏着的玩家本体、藏着的旧身体、准星目标）就当场关掉它的碰撞。"""
    x, y, z = v3(b.Location)
    try:
        cyl = b.CylinderComponent
        r, h = float(cyl.CollisionRadius), float(cyl.CollisionHeight)
    except Exception:  # noqa: BLE001
        r, h = 40.0, 80.0
    try:
        result = b.Trace(
            vec(0.0, 0.0, 0.0), vec(0.0, 0.0, 0.0),
            vec(x + ux * (r + 80.0), y + uy * (r + 80.0), z), vec(x, y, z),
            True, vec(r * 0.8, r * 0.8, h * 0.5),
        )
    except Exception as e:  # noqa: BLE001
        warn_once("blocker", f"探测挡路的东西失败: {e!r}")
        return
    items = result if isinstance(result, tuple) else (result,)
    actor = items[0] if items and items[0] is not None and not hasattr(items[0], "X") else None
    name = actor._path_name() if actor is not None else "（什么都没探到）"
    if name in _blockers_seen:
        return
    _blockers_seen.add(name)
    if actor is None:
        log("身体推不动，前面探不到东西，可能是台阶太高或斜坡太陡")
        return
    hidden = getattr(actor, "bHidden", None)
    log(f"身体被 {actor.Class.Name} 挡住：{name}（隐藏={hidden}，挡人={getattr(actor, 'bBlockActors', None)}）")
    if B.is_player(actor) or is_a(actor, "EmitterSpawnable") or (hidden and is_a(actor, "WillowAIPawn") and actor != b):
        B.bury(actor)


_trace = trace_world


def _teleport_step(b: UObject, x0: float, y0: float, dx: float, dy: float) -> None:
    """用身体大小的射线探一下前方，没撞到墙就直接放过去，再往下探地面把身体放回地上。"""
    global _teleports
    _, _, z = v3(b.Location)
    try:
        cyl = b.CylinderComponent
        r, h = float(cyl.CollisionRadius), float(cyl.CollisionHeight)
    except Exception:  # noqa: BLE001
        r, h = 40.0, 80.0
    try:
        step = max(float(b.MaxStepHeight), STEP_UP)
    except Exception:  # noqa: BLE001
        step = STEP_UP
    ahead = math.hypot(dx, dy)
    ux, uy = dx / ahead, dy / ahead
    nx, ny = x0 + dx, y0 + dy
    probe = (x0 + ux * (ahead + r * 0.5), y0 + uy * (ahead + r * 0.5), z + step * 0.5)
    try:
        blocked, _ = _trace(b, probe, (x0, y0, z + step * 0.5), (r * 0.8, r * 0.8, max(1.0, h - step)))
        if blocked:
            return
        nz = z
        found, floor = _trace(b, (nx, ny, z - h - step * 2.0), (nx, ny, z + step), (r * 0.5, r * 0.5, 1.0))
        if found and floor is not None:
            nz = floor[2] + h + 1.0
    except Exception as e:  # noqa: BLE001
        warn_once("probe", f"前方探测失败: {e!r}")
        return
    place(b, nx, ny, nz)
    _teleports += 1


def _diagnose(pawn: UObject, b: UObject, moving: bool, dt: float) -> None:
    """每台新身体第一次累计按住移动键 3 秒后记一行状态，方便看日志判断移动和镜头的问题。"""
    global _diag_body, _diag_at, _walked, _move_ok, _move_calls, _teleports
    if _diag_body is None or _diag_body != b:
        _diag_body, _diag_at, _walked, _move_ok, _move_calls, _teleports = b, 0.0, 0.0, 0, 0, 0
        return
    if _diag_at < 0 or not moving:
        return
    _diag_at += dt
    if _diag_at < DIAG_AFTER:
        return
    _diag_at = -1.0
    try:
        bx, by, bz = v3(b.Location)
        px, py, pz = v3(pawn.Location)
        try:
            root = int(b.Mesh.RootMotionMode)
        except Exception:  # noqa: BLE001
            root = -1
        log(
            f"诊断：身体物理={int(b.Physics)} 根运动={root} 速度上限={float(b.GroundSpeed):.0f} "
            f"原生速度={native_speed(b):.0f} 当前速度={math.hypot(*v3(b.Velocity)[:2]):.0f} "
            f"姿态={getattr(b.CurrentStance, 'Name', None)} "
            f"已走={_walked:.0f} 挪动成功={_move_ok}/{_move_calls} 直接放置={_teleports} 物理推动={_phys_total:.0f} "
            f"AI控制器={'在' if b.Controller is not None else '已摘'} 玩家物理={int(pawn.Physics)} 玩家离身体水平={math.hypot(px - bx, py - by):.0f}"
        )
    except Exception as e:  # noqa: BLE001
        log(f"诊断失败: {e!r}")


# --- 钩子 ---------------------------------------------------------------------------------------------
def _mine(pc: UObject) -> bool:
    return B.active() and pc == get_pc()


@hook("WillowGame.WillowPlayerInput:PlayerInput", Type.POST)
def _player_input(inp: UObject, _args, _ret, _func):
    """读完键盘后把前后左右交给身体，玩家本体自己的移动输入清零。"""
    global _axes
    if not B.active():
        _axes = (0.0, 0.0)
        return
    pc = get_pc()
    if pc is None or pc.PlayerInput != inp:
        return
    _axes = (float(inp.aBaseY), float(inp.aStrafe))
    inp.aForward = 0.0
    inp.aStrafe = 0.0
    inp.aBaseY = 0.0


@hook("WillowGame.WillowPlayerController:StartFire", Type.PRE)
def _start_fire(pc: UObject, _args, _ret, _func):
    if _mine(pc):
        B.session.fire_held = True
        return Block
    return None


@hook("WillowGame.WillowPlayerController:StopFire", Type.PRE)
def _stop_fire(pc: UObject, _args, _ret, _func):
    if _mine(pc):
        B.session.fire_held = False
        return Block
    return None


@hook("WillowGame.WillowPlayerController:StartAltFire", Type.PRE)
def _start_alt(pc: UObject, _args, _ret, _func):
    if _mine(pc):
        B.session.alt_held = True
        return Block
    return None


@hook("WillowGame.WillowPlayerController:StopAltFire", Type.PRE)
def _stop_alt(pc: UObject, _args, _ret, _func):
    if _mine(pc):
        B.session.alt_held = False
        return Block
    return None


@hook("WillowGame.WillowPlayerController:MeleeAttack", Type.PRE)
@hook("WillowGame.WillowPlayerController:ServerMeleeAttack", Type.PRE)
@hook("WillowGame.WillowPlayerController:ThrowGrenade", Type.PRE)
@hook("WillowGame.WillowPlayerController:StartActionSkill", Type.PRE)
@hook("WillowGame.WillowPlayerController:ServerStartActionSkill", Type.PRE)
@hook("WillowGame.WillowPlayerController:BeginSprint", Type.PRE)
def _blocked_action(pc: UObject, _args, _ret, _func):
    """这些键变身后是身体的招，玩家自己的近战、手雷、技能、冲刺不放。"""
    return Block if _mine(pc) else None


@hook("WillowGame.WillowPlayerInput:DuckPressed", Type.PRE)
@hook("WillowGame.WillowPlayerInput:SprintPressed", Type.PRE)
def _blocked_input(inp: UObject, _args, _ret, _func):
    if not B.active():
        return None
    pc = get_pc()
    return Block if pc is not None and pc.PlayerInput == inp else None


@hook("WillowGame.WillowPlayerPawn:CanSprint", Type.PRE)
def _no_sprint(pawn: UObject, _args, _ret, _func):
    return (Block, False) if B.active() and B.is_player(pawn) else None


@hook("WillowGame.WillowPlayerPawn:StartCrouch", Type.PRE)
def _no_crouch(pawn: UObject, _args, _ret, _func):
    return Block if B.active() and B.is_player(pawn) else None


@hook("WillowGame.WillowAIPawn:CanUseAimOffsets", Type.PRE)
def _aim_offsets(pawn: UObject, _args, _ret, _func):
    return (Block, True) if B.active() and B.is_body(pawn) else None


@hook("WillowGame.WillowPlayerPawn:DoJump", Type.PRE)
def _jump(pawn: UObject, _args, _ret, _func):
    return (Block, False) if B.active() and B.is_player(pawn) else None


@hook("WillowGame.WillowMind:GetAdjustedAimFor", Type.PRE)
def _mind_aim(mind: UObject, args, _ret, _func):
    if B.active() and B.is_body_mind(mind):
        return Block, aim_for(args.StartFireLoc)
    return None


@hook("Engine.Pawn:GetAdjustedAimFor", Type.PRE)
def _pawn_aim(pawn: UObject, args, _ret, _func):
    if B.active() and B.is_body(pawn):
        return Block, aim_for(args.StartFireLoc)
    return None


@hook("WillowGame.WillowWeapon:GetAdjustedAim", Type.PRE)
def _weapon_aim(weapon: UObject, args, _ret, _func):
    """枪自己算瞄准时不经过身体。从枪口对准星，弹着点才落在准星上，而不是左下方。
    敌人的枪瞄着玩家本体时，按原版的误差改打身体（见 aggro.enemy_aim）。"""
    if not B.active():
        return None
    start = getattr(args, "StartFireLoc", None)
    try:
        if B.is_body(weapon.Instigator):
            return Block, aim_for(start)
        aim = aggro.enemy_aim(weapon, start, B.session.player(), B.body())
    except Exception as e:  # noqa: BLE001
        warn_once("enemy-aim", f"敌人开枪改打身体失败，照原版打: {e!r}")
        return None
    return None if aim is None else (Block, aim)


@hook("WillowGame.WillowMind:CanTickAI", Type.PRE)
def _no_ai(mind: UObject, _args, _ret, _func):
    if B.is_body_mind(mind):
        return Block, False
    return None


@hook("WillowGame.WillowMind:StartFiringWeapon", Type.PRE)
def _no_ai_fire(mind: UObject, _args, _ret, _func):
    return Block if B.is_body_mind(mind) else None


HOOKS = [
    _player_input,
    _start_fire,
    _stop_fire,
    _start_alt,
    _stop_alt,
    _blocked_action,
    _blocked_input,
    _no_sprint,
    _no_crouch,
    _aim_offsets,
    _jump,
    _mind_aim,
    _pawn_aim,
    _weapon_aim,
    _no_ai,
    _no_ai_fire,
    *attacks.HOOKS,
]
