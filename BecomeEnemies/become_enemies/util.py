from __future__ import annotations

import math

import unrealsdk
from unrealsdk import logging
from unrealsdk.unreal import UObject

TAG = "[变成敌人]"
KEEP_ALIVE = 0x4000

_said: set[str] = set()
_class_cache: dict[tuple[int, str], bool] = {}


def log(msg: str) -> None:
    logging.info(f"{TAG} {msg}")


def warn(msg: str) -> None:
    logging.warning(f"{TAG} {msg}")


def warn_once(key: str, msg: str) -> None:
    if key not in _said:
        _said.add(key)
        warn(msg)


def tell(msg: str) -> None:
    log(msg)
    try:
        from ui_utils import show_hud_message

        show_hud_message("变成敌人", msg)
    except Exception:  # noqa: BLE001
        pass


def keep_alive(obj: UObject | None) -> None:
    if obj is not None:
        obj.ObjectFlags |= KEEP_ALIVE


def find(cls: str, path: str) -> UObject | None:
    try:
        return unrealsdk.find_object(cls, path)
    except ValueError:
        return None


PACKAGE = "BecomeEnemies"


def make(cls: str, name: str) -> UObject:
    """运行时对象一律建在本模组的包下。外层传 None 会让游戏在 StaticConstructObject 里崩溃。"""
    existing = find(cls, f"{PACKAGE}.{name}")
    if existing is not None:
        return existing
    return unrealsdk.construct_object(cls, _package(), name, KEEP_ALIVE)


def _package() -> UObject:
    pkg = find("Package", PACKAGE)
    if pkg is None:
        pkg = unrealsdk.construct_object("Package", None, PACKAGE, KEEP_ALIVE)
    return pkg


def is_a(obj: UObject | None, cls_name: str) -> bool:
    if obj is None:
        return False
    try:
        cls = obj.Class
        key = (cls._get_address(), cls_name)
        hit = _class_cache.get(key)
        if hit is None:
            hit = bool(cls._inherits(unrealsdk.find_class(cls_name)))
            _class_cache[key] = hit
        return hit
    except Exception:  # noqa: BLE001
        return False


def alive(obj: UObject | None) -> bool:
    if obj is None:
        return False
    try:
        return not bool(obj.bDeleteMe)
    except Exception:  # noqa: BLE001
        return False


def player_pawn(pc: UObject | None) -> UObject | None:
    try:
        pawn = pc.Pawn if pc is not None else None
    except Exception:  # noqa: BLE001
        return None
    return pawn if is_a(pawn, "WillowPlayerPawn") else None


def vec(x: float, y: float, z: float):
    return unrealsdk.make_struct("Vector", X=float(x), Y=float(y), Z=float(z))


def rot(pitch: int, yaw: int, roll: int = 0):
    return unrealsdk.make_struct("Rotator", Pitch=int(pitch), Yaw=int(yaw), Roll=int(roll))


def v3(s) -> tuple[float, float, float]:
    return float(s.X), float(s.Y), float(s.Z)


def place(actor: UObject, x: float, y: float, z: float) -> bool:
    """挪到指定位置。SetLocation 在这游戏里经常无故失败，失败就直接写 Location。返回是否走了直接写。"""
    if actor.SetLocation(vec(x, y, z)):
        return False
    actor.Location = vec(x, y, z)
    return True


def set_physics(actor: UObject, mode: int) -> None:
    """SetPhysics 对藏起来的玩家本体有时不生效，不生效就直接写。"""
    try:
        actor.SetPhysics(mode)
    except Exception:  # noqa: BLE001
        pass
    if int(actor.Physics) != mode:
        actor.Physics = mode


def turn(actor: UObject, r) -> None:
    actor.SetRotation(r)
    if int(actor.Rotation.Yaw) != int(r.Yaw) or int(actor.Rotation.Pitch) != int(r.Pitch):
        actor.Rotation = r


def uu_to_rad(uu: int) -> float:
    return int(uu) * math.pi / 32768.0


def rad_to_uu(rad: float) -> int:
    return int(round(rad * 32768.0 / math.pi)) & 0xFFFF


def forward(r) -> tuple[float, float, float]:
    p = uu_to_rad(r.Pitch)
    y = uu_to_rad(r.Yaw)
    return math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)


def look_rot(start: tuple[float, float, float], end: tuple[float, float, float]):
    dx, dy, dz = end[0] - start[0], end[1] - start[1], end[2] - start[2]
    yaw = math.atan2(dy, dx)
    pitch = math.atan2(dz, math.hypot(dx, dy))
    return rot(rad_to_uu(pitch), rad_to_uu(yaw))


def injured(pawn: UObject | None) -> bool:
    try:
        return int(pawn.InjuredState) != 0 or int(pawn.InjuredDeadState) != 0
    except Exception:  # noqa: BLE001
        return False


def bled_out(pawn: UObject | None) -> bool:
    try:
        if int(pawn.InjuredDeadState) != 0:
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        return bool(pawn.bIsAwaitingRespawn) or bool(pawn.bAwaitingRespawn)
    except Exception:  # noqa: BLE001
        return False


def trace_world(actor: UObject, end, start, extent) -> tuple[bool, tuple[float, float, float] | None]:
    """只探世界几何。返回 (撞到了没有, 撞击点)。"""
    result = actor.Trace(vec(0.0, 0.0, 0.0), vec(0.0, 0.0, 0.0), vec(*end), vec(*start), False, vec(*extent))
    items = result if isinstance(result, tuple) else (result,)
    hit = bool(items) and items[0] is not None and not hasattr(items[0], "X")
    point = first_struct(result, "X")
    return hit, (v3(point) if (hit and point is not None) else None)


def first_struct(result, field: str):
    """调用带 out 参数的函数时，返回值可能是元组；取出第一个带 field 字段的结构体。"""
    items = result if isinstance(result, tuple) else (result,)
    for item in items:
        if item is not None and hasattr(item, field):
            return item
    return None
