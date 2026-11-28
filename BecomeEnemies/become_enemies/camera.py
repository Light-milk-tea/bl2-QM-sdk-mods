from __future__ import annotations

import sys
from types import ModuleType

from mods_base import SliderOption
from unrealsdk.unreal import UObject, WeakPointer

from .util import log, warn_once

MTP_MODULE = "Modern Third Person"
# 镜头距离和高度的默认值是照装载机调的；别的身体按碰撞圆柱（高、半径取大的）和它的比例缩放
REF_SIZE = 100.0
SCALE_MIN, SCALE_MAX = 0.5, 2.5

distance_option = SliderOption(
    "CameraDistance",
    100,
    50,
    400,
    5,
    display_name="镜头距离 (%)",
    description="变身后背后镜头离身体多远，按角色自己背后视角的距离算，再按体型缩放；装了 Modern Third Person 时乘在它的距离上。",
)
side_option = SliderOption(
    "CameraNudge",
    20,
    -150,
    150,
    5,
    display_name="镜头偏肩 (%)",
    description="人在画面里靠左多少。20 是稍微偏左，0 是正中，越大越靠左。装了 Modern Third Person 时变身期间也按这个数。",
)
height_option = SliderOption(
    "CameraEyeOffset",
    0,
    -100,
    300,
    5,
    display_name="镜头高度",
    description="镜头看向的高度相对身体眼睛再上下挪多少（游戏单位）。0 就是眼睛高度，各种身体同一套。",
)

_FIELDS = ("CameraScale", "CameraScaleRight", "CameraScaleUp")
_pawn = WeakPointer()
_body = WeakPointer()
_base: dict[str, float] = {}
_written = False
_scale = 1.0


class _Farther:
    """套在 Modern Third Person 的选项外面，变身期间把它的镜头距离乘上本模组的距离设置。"""

    def __init__(self, inner: object) -> None:
        object.__setattr__(self, "_inner", inner)

    def __getattr__(self, name: str) -> object:
        value = getattr(self._inner, name)
        if name == "distance":
            return float(value) * float(distance_option.value) / 100.0 * _scale
        if name == "side":
            return float(side_option.value)
        return value

    def __setattr__(self, name: str, value: object) -> None:
        setattr(self._inner, name, value)


def _wrap_mtp(on: bool) -> None:
    m = sys.modules.get(MTP_MODULE)
    core = getattr(m, "core", None)
    options = getattr(core, "options", None)
    if options is None:
        return
    try:
        if on and not isinstance(options, _Farther):
            core.options = _Farther(options)
        elif not on and isinstance(options, _Farther):
            core.options = options._inner
    except Exception as e:  # noqa: BLE001
        warn_once("mtp-wrap", f"改不了 Modern Third Person 的镜头距离: {e!r}")


def height() -> float:
    return float(height_option.value) * _scale


def size_scale(b: UObject) -> float:
    try:
        c = b.CylinderComponent
        size = max(float(c.CollisionHeight), float(c.CollisionRadius))
    except Exception:  # noqa: BLE001
        return 1.0
    return max(SCALE_MIN, min(SCALE_MAX, size / REF_SIZE))


def _fit(b: UObject | None) -> None:
    global _scale
    if b is None or _body() == b:
        return
    _body.replace(b)
    _scale = size_scale(b)
    try:
        c = b.CylinderComponent
        log(f"镜头按体型 ×{_scale:.2f}（碰撞高 {float(c.CollisionHeight):.0f}，半径 {float(c.CollisionRadius):.0f}）")
    except Exception:  # noqa: BLE001
        pass


def _mtp() -> ModuleType | None:
    m = sys.modules.get(MTP_MODULE)
    if m is None or not hasattr(m, "third_option"):
        return None
    try:
        return m if m.mod.is_enabled else None
    except Exception:  # noqa: BLE001
        return None


def _mtp_drives(pawn: UObject) -> bool:
    m = _mtp()
    if m is None:
        return False
    try:
        return bool(m.third_option.value) and bool(m.core.active) and m.core._pawn() == pawn
    except Exception:  # noqa: BLE001
        return False


def _release() -> None:
    global _written
    pawn = _pawn()
    if pawn is not None and _written:
        for name, value in _base.items():
            try:
                setattr(pawn, name, value)
            except Exception:  # noqa: BLE001
                pass
        try:
            pawn.CurrentCameraScale = _base.get("CameraScale", pawn.CameraScale)
        except Exception:  # noqa: BLE001
            pass
    _written = False


def begin(pc: UObject, pawn: UObject) -> None:
    _release()
    _pawn.replace(pawn)
    _base.clear()
    for name in _FIELDS:
        try:
            _base[name] = float(getattr(pawn, name))
        except Exception:  # noqa: BLE001
            pass
    m = _mtp()
    if m is not None and not m.third_option.value:
        m.third_option.value = True
    try:
        if not bool(pc.bBehindView):
            pc.SetBehindView(True)
    except Exception as e:  # noqa: BLE001
        warn_once("behind", f"切不到背后视角: {e!r}")


def tick(pc: UObject, pawn: UObject, b: UObject | None = None) -> None:
    global _written
    if _pawn() != pawn:
        begin(pc, pawn)
    _fit(b)
    try:
        if not bool(pc.bBehindView):
            pc.SetBehindView(True)
    except Exception:  # noqa: BLE001
        pass
    if _mtp_drives(pawn):
        _wrap_mtp(True)
        if _written:
            _release()
        return
    if "CameraScale" not in _base:
        return
    try:
        scale = _base["CameraScale"] * float(distance_option.value) / 100.0 * _scale
        pawn.CameraScale = scale
        pawn.CurrentCameraScale = scale
        if "CameraScaleRight" in _base:
            pawn.CameraScaleRight = abs(_base["CameraScaleRight"]) * float(side_option.value) / 100.0
        _written = True
    except Exception as e:  # noqa: BLE001
        warn_once("camera", f"写入镜头距离失败: {e!r}")


def end(pc: UObject | None, pawn: UObject | None, *, first_person: bool = True) -> None:
    """退出变身：放回镜头参数；要回第一人称时，把 Modern Third Person 的 Third Person 也关掉。"""
    global _scale
    _wrap_mtp(False)
    _release()
    _pawn.replace(None)
    _body.replace(None)
    _scale = 1.0
    _base.clear()
    if not first_person:
        return
    m = _mtp()
    if m is not None and m.third_option.value:
        m.third_option.value = False
        try:
            m._save()
        except Exception:  # noqa: BLE001
            pass
    if pc is not None:
        try:
            pc.SetBehindView(False)
        except Exception:  # noqa: BLE001
            pass
