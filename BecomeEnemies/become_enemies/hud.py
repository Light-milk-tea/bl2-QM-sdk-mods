"""血条和盾条显示身体的。HUD 的 UpdateHealth、UpdateShield 是原生函数，直接读玩家本体的血量池和护盾池，
所以变身期间每帧把身体的当前值和上限抄到玩家的池子上，变回时还原。

只直接写池子的 CurrentValue、MaxValue 字段，不调 SetCurrentValue：那会走伤害、护盾破碎这类事件。
上一帧的值（LastCurrentValue、LastMaxValue）一起写，游戏比较前后两帧时就看不出变化。
为生存而战和死亡复活期间不抄也不还原，交给原版（往倒地的玩家写血量会打乱倒地流程）。

上限（MaxValue）和关回复（RegenerationDisabled）是属性：游戏时不时按底数（…BaseValue）加上装备、技能的加成重算一遍，
只写结果的话，一重算血条就跳回玩家自己的上限，没盾的身体护盾又回一点再被写回 0，屏幕一直闪碎盾白光。
所以底数也写：关回复的底数直接写 1；上限的加成怎么算不知道，每次看到重算结果不对，就按差值修正底数，几次后重算结果就是身体的上限。
玩家自己的血量、护盾回复整段关掉，身体的回复是身体自己的池子在算，照抄过来。盾条的 bHideHUDDisplay 开关 HUD 不认，藏不掉。"""

from __future__ import annotations

from unrealsdk.unreal import UObject, WeakPointer

from .util import log, warn_once

_POOLS = (("血", "HealthPool", "GetHealth", "GetMaxHealth"), ("盾", "ShieldArmor", "GetShieldStrength", "GetMaxShieldStrength"))
DRIFT_SAY_EVERY = 5.0
SLOPE_MIN, SLOPE_MAX = 0.1, 10.0
BASE_MIN = -1.0e6
CLOSE = 0.5


class _Saved:
    def __init__(self, pool: UObject) -> None:
        self.ref = WeakPointer(pool)
        self.now = float(pool.CurrentValue)
        self.top = float(pool.MaxValue)
        self.regen: tuple[int, int] | None = None
        self.base0: float | None = None
        self.base: float | None = None
        self.slope = 1.0
        self.seen: tuple[float, float] | None = None
        self.wrote: tuple[float, float] | None = None
        self.drifts = 0


_saved: dict[str, _Saved] = {}
_said = False
_clock = 0.0
_drift_said_at = -100.0


def _pool(pawn: UObject, field: str) -> UObject | None:
    try:
        return getattr(pawn, field).Data
    except Exception:  # noqa: BLE001
        return None


def _write(pool: UObject, now: float, top: float) -> None:
    pool.MaxValue = top
    pool.CurrentValue = now
    for field, value in (("LastMaxValue", top), ("LastCurrentValue", now)):
        try:
            setattr(pool, field, value)
        except Exception:  # noqa: BLE001
            pass


def _regen_off(pool: UObject, keep: _Saved) -> None:
    try:
        if keep.regen is None:
            keep.regen = (int(pool.RegenerationDisabled), int(pool.RegenerationDisabledBaseValue))
        if int(pool.RegenerationDisabledBaseValue) != 1:
            pool.RegenerationDisabledBaseValue = 1
        if int(pool.RegenerationDisabled) != 1:
            pool.RegenerationDisabled = 1
    except Exception as e:  # noqa: BLE001
        warn_once("hud-regen", f"关玩家血盾回复失败: {e!r}")


def _start_base(pool: UObject, keep: _Saved) -> None:
    """记下上限的底数，猜一个加成倍数：底数为 0（护盾全靠装备加）按 1 倍算。"""
    keep.base0 = keep.base = float(pool.MaxValueBaseValue)
    keep.slope = keep.top / keep.base0 if keep.base0 > 1.0 and keep.top > 1.0 else 1.0
    keep.slope = min(SLOPE_MAX, max(SLOPE_MIN, keep.slope))


def _fix_base(keep: _Saved, got: float, top: float) -> None:
    """游戏按现在的底数重算出 got，想要 top：两次重算的底数不同时用它们估加成倍数，再按差值改底数。"""
    if keep.seen is not None and abs(keep.base - keep.seen[0]) > 1.0:
        slope = (got - keep.seen[1]) / (keep.base - keep.seen[0])
        if SLOPE_MIN <= slope <= SLOPE_MAX:
            keep.slope = slope
    keep.seen = (keep.base, got)
    keep.base = max(BASE_MIN, keep.base + (top - got) / keep.slope)


def _hold_base(pool: UObject, keep: _Saved, top: float) -> None:
    try:
        if keep.base is None:
            _start_base(pool, keep)
        if keep.wrote is not None and abs(float(pool.MaxValue) - keep.wrote[1]) > CLOSE:
            _fix_base(keep, float(pool.MaxValue), top)
        if abs(float(pool.MaxValueBaseValue) - keep.base) > CLOSE:
            pool.MaxValueBaseValue = keep.base
    except Exception as e:  # noqa: BLE001
        warn_once("hud-base", f"改玩家血盾上限的底数失败: {e!r}")


def _restore(pool: UObject, keep: _Saved, *, keep_current: bool = False) -> None:
    """底数被游戏自己改过（变身期间升级）就留着游戏的，不写回旧的。"""
    try:
        if keep.regen is not None:
            pool.RegenerationDisabledBaseValue, pool.RegenerationDisabled = keep.regen[1], keep.regen[0]
            keep.regen = None
        if keep.base0 is not None and keep.base is not None and abs(float(pool.MaxValueBaseValue) - keep.base) <= CLOSE:
            pool.MaxValueBaseValue = keep.base0
    except Exception as e:  # noqa: BLE001
        warn_once("hud-unbase", f"还原玩家血盾底数失败: {e!r}")
    keep.base0 = keep.base = keep.seen = None
    if keep.wrote is None:
        return
    if keep_current:
        pool.MaxValue = keep.top
    else:
        _write(pool, min(keep.now, keep.top), keep.top)
    keep.wrote = None


def _note_drift(label: str, pool: UObject, keep: _Saved) -> None:
    """上一帧写进去的值被游戏改了。记下来，好知道是哪边在跟我们抢、底数修到哪了。"""
    global _drift_said_at
    keep.drifts += 1
    if _clock - _drift_said_at < DRIFT_SAY_EVERY:
        return
    _drift_said_at = _clock
    want_now, want_top = keep.wrote
    log(f"玩家{label}池被游戏改过：写的 {want_now:.0f}/{want_top:.0f}，下一帧变成 "
        f"{float(pool.CurrentValue):.0f}/{float(pool.MaxValue):.0f}（累计 {keep.drifts} 次，"
        f"上限底数 {keep.base0 if keep.base0 is not None else 0:.0f} → {keep.base if keep.base is not None else 0:.0f}，"
        f"加成倍数 {keep.slope:.2f}）")


def _mirror(label: str, field: str, pool: UObject, now: float, top: float) -> str:
    keep = _saved.get(field)
    if keep is None or keep.ref() != pool:
        keep = _saved[field] = _Saved(pool)
    if keep.wrote is None:
        keep.now, keep.top = float(pool.CurrentValue), float(pool.MaxValue)
    elif (float(pool.CurrentValue), float(pool.MaxValue)) != keep.wrote:
        _note_drift(label, pool, keep)
    _regen_off(pool, keep)
    _hold_base(pool, keep, top)
    _write(pool, now, top)
    keep.wrote = (now, top)
    return f"{label} {now:.0f}/{top:.0f}" if top > 0.0 else f"{label} 无"


def tick(pawn: UObject, b: UObject, s, dt: float = 0.0) -> None:
    global _said, _clock
    _clock += dt
    if s.downed or s.dead:
        return
    shown = []
    for label, field, get_now, get_max in _POOLS:
        pool = _pool(pawn, field)
        if pool is None:
            continue
        try:
            top = max(0.0, float(getattr(b, get_max)()))
            now = min(top, max(0.0, float(getattr(b, get_now)())))
        except Exception as e:  # noqa: BLE001
            warn_once(f"hud-read:{field}", f"读不到身体的{label}量: {e!r}")
            continue
        try:
            shown.append(_mirror(label, field, pool, now, top))
        except Exception as e:  # noqa: BLE001
            warn_once(f"hud-write:{field}", f"往玩家{label}条写身体的{label}量失败: {e!r}")
    if shown and not _said:
        _said = True
        labels = {field: label for label, field, _n, _m in _POOLS}
        old = "，".join(f"{labels.get(k, k)} {v.now:.0f}/{v.top:.0f}" for k, v in _saved.items())
        log(f"血条盾条改显示身体的：{'，'.join(shown)}（玩家原来 {old}）")


def release(pawn: UObject | None, *, keep_current: bool = False) -> None:
    """还原玩家自己的血量、护盾、回复和上限底数。玩家倒地或死了只还原上限，当前值交给原版。"""
    global _said
    _said = False
    for field, keep in list(_saved.items()):
        pool = keep.ref()
        if pool is None or (pawn is not None and _pool(pawn, field) != pool):
            continue
        try:
            _restore(pool, keep, keep_current=keep_current)
        except Exception as e:  # noqa: BLE001
            warn_once(f"hud-restore:{field}", f"还原玩家的{field}失败: {e!r}")
    if _saved:
        log("血条盾条换回玩家自己的")
    _saved.clear()
