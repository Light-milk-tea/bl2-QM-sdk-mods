"""召唤物。原版召唤出来的敌人（炮台、装载机、勘测机）和召唤者是一伙的，但它们照人口定义生成，
阵营还是原来的：身体是玩家阵营，不管的话召唤物会掉头打身体。召唤招式放出去以后，
附近新冒出来的这类敌人改成身体的阵营。"""

from __future__ import annotations

import math

from unrealsdk.unreal import UObject, WeakPointer

from . import aggro, species
from .util import alive, is_a, log, v3, warn_once

POLL = 0.2
WATCH_AFTER = 6.0
RANGE = 4000.0

_clock = 0.0
_poll_at = 0.0
_word = ""
_until = 0.0
_known: set[str] = set()
_mine: list[tuple[str, WeakPointer]] = []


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


def _balance(p: UObject) -> str:
    try:
        return species.balance_key(str(p.BalanceDefinitionState.BalanceDefinition.Name))
    except Exception:  # noqa: BLE001
        return ""


def expect(b: UObject, word: str) -> None:
    """召唤招式开始：记下现在已有的角色，之后新冒出来、平衡定义名含 word 的才算召唤物。"""
    global _word, _until
    _word = word
    _until = math.inf
    _known.clear()
    _known.update(str(getattr(p, "Name", "")) for p in _pawns(b))


def settle() -> None:
    """召唤招式放完：投射物落地才展开的炮台还要等一会儿。"""
    global _until
    if _word:
        _until = _clock + WATCH_AFTER


def count(word: str) -> int:
    _mine[:] = [(w, p) for w, p in _mine if p() is not None and alive(p()) and float(p().Health) > 0.0]
    return sum(1 for w, _ in _mine if word in w)


def _adopt(b: UObject) -> None:
    center = v3(b.Location)
    for p in _pawns(b):
        name = str(getattr(p, "Name", ""))
        if name in _known or p == b or not is_a(p, "WillowAIPawn"):
            continue
        bal = _balance(p)
        if not bal:
            continue
        _known.add(name)
        if _word not in bal or math.dist(v3(p.Location), center) > RANGE:
            continue
        if p.Allegiance != b.Allegiance:
            aggro.set_allegiance(p, b.Allegiance)
        _mine.append((bal, WeakPointer(p)))
        log(f"召唤出 {bal}（{name}），和身体一个阵营")


def tick(b: UObject, dt: float) -> None:
    global _clock, _poll_at, _word
    _clock += dt
    if not _word:
        return
    if _clock > _until:
        _word = ""
        return
    if _clock - _poll_at < POLL:
        return
    _poll_at = _clock
    try:
        _adopt(b)
    except Exception as e:  # noqa: BLE001
        warn_once("summon", f"认召唤物出错: {e!r}")


def reset() -> None:
    global _word, _until
    _word = ""
    _until = 0.0
    _known.clear()
    _mine.clear()
