from __future__ import annotations

import time

import unrealsdk
from unrealsdk.unreal import UObject

from .util import alive, bled_out, injured, log, make, tell, warn, warn_once

HIT_CREDIT = 5.0
DEATH_GRACE = 3.0
KILL_DELAY = 0.5
CHECK_AFTER = 1.5
RESPAWN_SETTLE = 1.0
RESPAWN_MAX = 20.0
HIT_LOG_EVERY = 1.0

_force: UObject | None = None
_hits: dict[str, float] = {}
_hit_log_at = 0.0


def refill(b: UObject | None) -> None:
    if b is None:
        return
    try:
        b.RevivePawnHealthAndShield()
    except Exception:  # noqa: BLE001
        pass
    try:
        b.SetHealth(float(b.GetMaxHealth()))
    except Exception as e:  # noqa: BLE001
        warn_once("refill-health", f"身体回血失败: {e!r}")
    try:
        b.SetShieldStrength(float(b.GetMaxShieldStrength()))
    except Exception:  # noqa: BLE001
        pass


def _go_down(pawn: UObject, args) -> bool:
    """让玩家本体进入为生存而战。倒计时、站起来和重生站复活都走游戏自己的流程。"""
    global _force
    try:
        if _force is None:
            _force = make("Behavior_ForceInjured", "BE_ForceInjured")
        _force.ApplyBehaviorToContext(
            ContextObject=pawn,
            KernelInfo=unrealsdk.make_struct("BehaviorKernelInfo"),
            SelfObject=pawn,
            MyInstigatorObject=None,
            OtherEventParticipantObject=None,
            EventData=unrealsdk.make_struct("BehaviorParameters"),
        )
    except Exception as e:  # noqa: BLE001
        warn_once("force-injured", f"Behavior_ForceInjured 失败: {e!r}")
    if injured(pawn) or args is None:
        return injured(pawn)
    try:
        pawn.PlayInjured(Killer=args.Killer, DamageType=args.DamageType, HitLocation=args.HitLocation)
    except Exception as e:  # noqa: BLE001
        warn_once("play-injured", f"PlayInjured 失败: {e!r}")
    return injured(pawn)


def on_body_died(s, b: UObject, args) -> None:
    """身体被打死：不让它死，改成玩家进入为生存而战。"""
    try:
        b.SetHealth(1.0)
    except Exception:  # noqa: BLE001
        pass
    if s.downed:
        return
    s.downed = True
    s.stand_pending = False
    pawn = s.player()
    if pawn is None:
        return
    if _go_down(pawn, args):
        tell(f"{s.display}被打倒了：为生存而战，杀一个敌人就能站起来")
    else:
        warn("没能让玩家进入为生存而战，直接回满身体")
        s.downed = False
        refill(b)


def on_body_suicide(s, b: UObject) -> None:
    """自爆（或飞扑落地自爆）把身体炸死了：身体照原生流程死（爆炸、碎块都是游戏自己的），
    玩家不进为生存而战，直接死亡等重生站复活。爆炸结束前玩家本体仍然不受伤，免得被自己的爆炸炸进为生存而战。
    收招留到下一帧：飞扑落地自爆时，这里是在招式生成器里面被调用的，当场收招会报 generator already executing。"""
    s.release_pending = True
    s.downed = False
    s.stand_pending = False
    s.dead = True
    s.killing = False
    s.kill_pending = True
    s.dead_at = time.monotonic()
    s.death_step = 0
    s.death_seen = ""
    s.seen_at = s.dead_at
    s.respawn_warned = False
    log("身体自爆，按原生流程死亡")
    tell("自爆了：等重生站复活")


def _player_dead(pc: UObject, pawn: UObject | None) -> bool:
    if pawn is None or not alive(pawn) or bled_out(pawn):
        return True
    try:
        if float(pawn.Health) <= 0.0:
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        state = str(pc.GetStateName()).lower()
        return "dead" in state or "spectat" in state or "waiting" in state
    except Exception:  # noqa: BLE001
        return False


def _death_state(pc: UObject, pawn: UObject) -> str:
    def read(get):
        try:
            return get()
        except Exception:  # noqa: BLE001
            return "?"

    return (
        f"控制器状态={read(lambda: pc.GetStateName())} 玩家状态={read(lambda: pawn.GetStateName())} "
        f"血量={read(lambda: round(float(pawn.Health)))} 倒地={read(lambda: int(pawn.InjuredState))} "
        f"倒地死亡={read(lambda: int(pawn.InjuredDeadState))} 复活中={_respawning(pc, pawn) or '否'} "
        f"地形碰撞={read(lambda: bool(pawn.bCollideWorld))} 物理={read(lambda: int(pawn.Physics))} "
        f"隐藏={read(lambda: bool(pawn.bHidden))}"
    )


def _respawning(pc: UObject, pawn: UObject) -> str:
    """重生站复活还没走完的迹象：等复活标记、过场模式、屏幕渐变。返回空串表示走完了。
    bAwaitingRespawnZoomInToPlayer 不算：它复活完也不清，死前就是 True。"""
    found = []
    for name in ("bIsAwaitingRespawn", "bAwaitingRespawn", "bAwaitingInjuredRespawn"):
        try:
            if bool(getattr(pawn, name)):
                found.append(name)
        except Exception:  # noqa: BLE001
            pass
    try:
        if bool(pc.bCinematicMode):
            found.append("过场模式")
    except Exception:  # noqa: BLE001
        pass
    try:
        cam = pc.PlayerCamera
        if cam is not None and bool(cam.bEnableFading) and float(cam.FadeAmount) > 0.05:
            found.append(f"渐变{float(cam.FadeAmount):.2f}")
    except Exception:  # noqa: BLE001
        pass
    return "、".join(found)


def _kill_player(pc: UObject, pawn: UObject, s) -> None:
    """自爆后玩家直接死，和掉出地图一样不进为生存而战。死之前恢复玩家本体的碰撞和物理，
    让死亡和重生站复活都照原版走；本体仍藏着，屏幕上只有身体自己的死亡。"""
    from . import body

    s.killing = True
    body.free_player(pawn)
    try:
        pawn.CausePlayerDeath(bFellIntoPlayerKillVolume=False)
    except Exception as e:  # noqa: BLE001
        warn(f"玩家 CausePlayerDeath 失败: {e!r}")
    log(f"让玩家直接死亡：{_death_state(pc, pawn)}")


def _kill_body(s) -> None:
    """为生存而战倒计时结束：身体照原生流程死掉（倒下或爆炸），不然它会一直站在原地等复活。
    死亡钩子看到 s.dead 会放行，掉落钩子拦掉战利品。"""
    from . import control

    b = s.body()
    control.release(b)
    if b is None or not alive(b):
        return
    try:
        b.KilledBy(None)
    except Exception as e:  # noqa: BLE001
        warn_once("kill-body", f"身体死亡失败: {e!r}")


def _make_sure_dead(pc: UObject, pawn: UObject) -> None:
    """CausePlayerDeath 过了一阵玩家还活着：倒地了就放弃，没倒地就用控制器的即死。"""
    if _player_dead(pc, pawn):
        return
    if injured(pawn):
        for call in (lambda: pawn.InjuredSuicide(), lambda: pawn.ServerInjuredSuicide()):
            try:
                call()
            except Exception as e:  # noqa: BLE001
                warn_once("suicide", f"倒地后放弃失败: {e!r}")
            if _player_dead(pc, pawn):
                break
    else:
        try:
            pc.CausePlayerDeath(bInstaKill=True)
        except Exception as e:  # noqa: BLE001
            warn(f"控制器 CausePlayerDeath 失败: {e!r}")
    log(f"玩家还没死，补一刀：{_death_state(pc, pawn)}")


def _is_player(obj: UObject | None, player: UObject | None) -> bool:
    """伤害记在藏起来的玩家或他的控制器上，也是这次变身打出去的。"""
    if obj is None or player is None:
        return False
    if obj == player:
        return True
    try:
        if obj.Pawn == player:
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        if player.Controller is not None and obj == player.Controller:
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def from_body(s, instigator: UObject | None, causer: UObject | None) -> bool:
    mind, b, player = s.mind(), s.body(), s.player()
    if instigator is not None and mind is not None and instigator == mind:
        return True
    if _is_player(instigator, player) or _is_player(causer, player):
        return True
    if b is None or causer is None:
        return False
    if causer == b:
        return True
    for name in ("Instigator", "Owner"):
        try:
            who = getattr(causer, name)
        except Exception:  # noqa: BLE001
            continue
        if who == b or _is_player(who, player):
            return True
    return False


def note_hit(s, victim: UObject, args) -> None:
    """为生存而战期间记下被身体打中的敌人。AI 控制器脱离后，击杀者对不上身体，只能靠这个认人头。"""
    if not s.downed:
        return
    try:
        if from_body(s, args.InstigatedBy, args.DamageCauser):
            _hits[victim._path_name()] = time.monotonic()
    except Exception:  # noqa: BLE001
        pass


def log_body_hit(s, victim: UObject, args) -> None:
    """身体打中敌人时记一行（最多每秒一行），用来确认近战、激光、手雷是不是真的打出了伤害。"""
    global _hit_log_at
    now = time.monotonic()
    if now - _hit_log_at < HIT_LOG_EVERY:
        return
    try:
        if not from_body(s, args.InstigatedBy, args.DamageCauser):
            return
        _hit_log_at = now
        causer = args.DamageCauser
        log(
            f"身体打中 {victim.Class.Name}：伤害 {float(args.Damage):.0f}，"
            f"来源 {getattr(causer, 'Name', None)}，伤害类型 {getattr(args.DamageType, 'Name', None)}"
        )
    except Exception:  # noqa: BLE001
        pass


def on_kill(s, killer: UObject | None, victim: UObject | None = None) -> None:
    """为生存而战期间，身体杀了敌人就站起来。"""
    if not s.downed:
        return
    mind = s.mind()
    b = s.body()
    if killer is not None and ((mind is not None and killer == mind) or (b is not None and killer == b)):
        s.stand_pending = True
        return
    if victim is not None:
        try:
            at = _hits.pop(victim._path_name(), None)
        except Exception:  # noqa: BLE001
            at = None
        if at is not None and time.monotonic() - at <= HIT_CREDIT:
            s.stand_pending = True


def _stand(pawn: UObject) -> None:
    try:
        pawn.GoFromInjuredToHealthy()
    except Exception as e:  # noqa: BLE001
        warn(f"站起来失败: {e!r}")


def tick(pc: UObject, pawn: UObject, s) -> bool:
    """返回 True 时这一帧不再驱动身体（玩家在死亡或复活过程中）。"""
    if s.dead:
        if s.release_pending:
            from . import control

            s.release_pending = False
            control.release(s.body())
        since = time.monotonic() - s.dead_at
        if s.kill_pending:
            if since < KILL_DELAY:
                return True
            s.kill_pending = False
            _kill_player(pc, pawn, s)
            return True
        if s.death_step == 0 and since >= KILL_DELAY + CHECK_AFTER:
            s.death_step = 1
            _make_sure_dead(pc, pawn)
        from . import body

        down = bled_out(pawn) or injured(pawn) or _player_dead(pc, pawn)
        respawning = "" if down else _respawning(pc, pawn)
        seen = "死亡中" if down else ("复活中" if respawning else "活着")
        if seen != s.death_seen:
            s.death_seen = seen
            s.seen_at = time.monotonic()
            log(f"死亡后玩家{seen}：{_death_state(pc, pawn)}")
        body.solid_player(pawn)
        if since < DEATH_GRACE or down:
            return True
        waited = time.monotonic() - s.seen_at
        if respawning and waited < RESPAWN_MAX:
            return True
        if respawning:
            if not s.respawn_warned:
                s.respawn_warned = True
                warn(f"复活流程 {RESPAWN_MAX:.0f} 秒还没走完（{respawning}），直接生成身体")
        elif waited < RESPAWN_SETTLE:
            return True
        if body.in_holding(pc) or not body.settled(pawn):
            return True
        log("重生站复活，重新生成身体")
        body.respawn_body(pc, pawn)
        return True
    if s.downed and bled_out(pawn):
        from . import body

        s.dead = True
        s.dead_at = time.monotonic()
        s.death_step = 1
        s.death_seen = ""
        s.respawn_warned = False
        body.free_player(pawn)
        _kill_body(s)
        log("倒计时结束，等待重生站复活")
        return True
    if s.stand_pending:
        s.stand_pending = False
        _stand(pawn)
    if s.downed and not injured(pawn):
        s.downed = False
        refill(s.body())
        tell(f"站起来了，{s.display}回满")
    elif not s.downed and injured(pawn):
        s.downed = True
    return False
