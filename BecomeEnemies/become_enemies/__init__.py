from __future__ import annotations

from mods_base import CoopSupport, Game, build_mod, get_pc, hook, keybind
from unrealsdk.hooks import Block, Type
from unrealsdk.unreal import UObject

from . import aggro, attacks, camera, control, downed, relics
from . import body as B
from .util import log, tell, warn, warn_once

_help_box = None


@keybind(
    "BodyHelp",
    "H",
    display_name="查看变身招式",
    description="变身后按下，弹出身体有哪些招式、按哪个键放。",
)
def _show_help() -> None:
    global _help_box
    b = B.body()
    if B.session is None or b is None:
        tell("还没变身：装上敌人圣物后再按")
        return
    title, message = attacks.help_text(b)
    log(f"招式说明：{title}\n{message}")
    try:
        from ui_utils import TrainingBox

        if _help_box is not None and _help_box.is_showing():
            _help_box.hide()
        _help_box = TrainingBox(title=title, message=message)
        _help_box.show()
    except Exception as e:  # noqa: BLE001
        warn(f"弹出招式说明失败: {e!r}")
        tell(message)


@hook("WillowGame.WillowPlayerController:PlayerTick", Type.POST)
def _tick(pc: UObject, args, _ret, _func) -> None:
    if pc != get_pc():
        return
    try:
        dt = max(0.0, min(0.25, float(args.DeltaTime)))
    except Exception:  # noqa: BLE001
        dt = 1.0 / 60.0
    try:
        relics.tick(pc)
        B.tick(pc, dt)
    except Exception as e:  # noqa: BLE001
        warn_once(f"tick:{type(e).__name__}", f"每帧处理出错: {e!r}")


@hook("WillowGame.WillowAIPawn:Died", Type.PRE)
def _died(pawn: UObject, args, _ret, _func):
    s = B.session
    if s is not None and B.is_body(pawn):
        if s.dead:
            return None
        if attacks.suicide_pending():
            downed.on_body_suicide(s, pawn)
            return None
        aggro.log_body_death(pawn, args)
        downed.on_body_died(s, pawn, args)
        return Block, False
    if s is not None:
        downed.on_kill(s, args.Killer, pawn)
    relics.on_died(pawn)
    return None


@hook("WillowGame.WillowPawn:DropLootOnDeath", Type.PRE)
def _body_loot(pawn: UObject, _args, _ret, _func):
    """自爆死掉的身体不掉东西，不然每次变身自爆都能刷一次战利品。"""
    return Block if B.session is not None and B.is_body(pawn) else None


@hook("WillowGame.WillowPlayerPawn:TakeDamage", Type.PRE)
def _player_damage(pawn: UObject, args, _ret, _func):
    s = B.session
    if s is None or s.killing or not B.is_player(pawn):
        return None
    if not s.dead:
        aggro.note_player_hit(args)
    return Block


@hook("WillowGame.WillowAIPawn:TakeDamage", Type.PRE)
def _body_damage(pawn: UObject, args, _ret, _func):
    s = B.session
    if s is None:
        return None
    if B.is_body(pawn):
        if s.downed:
            return Block
        aggro.note_body_hit(pawn, args)
        return None
    downed.note_hit(s, pawn, args)
    downed.log_body_hit(s, pawn, args)
    if downed.from_body(s, args.InstigatedBy, args.DamageCauser):
        aggro.credit(s.player(), pawn, args)
    return None


@hook("WillowGame.WillowPawn:SetMovementPhysics", Type.PRE)
@hook("GearboxFramework.GearboxPawn:SetMovementPhysics", Type.PRE)
@hook("Engine.Pawn:SetMovementPhysics", Type.PRE)
def _movement_physics(pawn: UObject, _args, _ret, _func):
    """AI 会用它把身体切回导航网格行走；变身期间身体一律普通行走，藏起来的玩家本体保持不动。"""
    if B.session is None:
        return None
    if B.is_player(pawn):
        # 死亡复活期间玩家要靠游戏自己的物理落地
        return None if B.session.dead else Block
    if not B.is_body(pawn):
        return None
    # 飞扑自己会改物理（起跳、滞空、落地）。这里拦下来改回行走，飞出一段之后身体就会和飞扑抢位置，看起来一抽一抽的。
    if attacks.leaping():
        return None
    try:
        if attacks.flying():
            if int(pawn.Physics) != attacks.PHYS_FLYING:
                pawn.SetPhysics(attacks.PHYS_FLYING)
        elif int(pawn.Physics) != B.PHYS_FALLING:
            pawn.SetPhysics(B.PHYS_WALKING)
    except Exception:  # noqa: BLE001
        pass
    return Block


@hook("WillowGame.WillowPlayerController:CanShowModalMenu", Type.PRE)
def _menu_check(pc: UObject, _args, _ret, _func):
    """玩家本体每帧被放到身体头顶，游戏会当成在空中，空中不让开背包。检查前先把它当成站在地上。"""
    s = B.session
    if s is None or s.downed or s.dead or pc != get_pc():
        return None
    pawn = s.player()
    try:
        if pawn is not None and int(pawn.Physics) == B.PHYS_FALLING:
            pawn.Physics = B.PHYS_WALKING
    except Exception:  # noqa: BLE001
        pass
    return None


@hook("WillowGame.WillowPlayerController:CanShowModalMenu", Type.POST)
def _menu_result(pc: UObject, _args, ret, _func) -> None:
    s = B.session
    if s is None or pc != get_pc() or ret:
        return
    pawn = s.player()
    try:
        state = f"玩家物理={int(pawn.Physics)} 倒地={s.downed} 过场={bool(pc.bCinematicMode)}"
    except Exception:  # noqa: BLE001
        state = ""
    log(f"游戏不让开菜单 {state}")


@hook("WillowGame.WillowPlayerPawn:GetTargetableIsHidden", Type.PRE)
def _player_hidden(pawn: UObject, _args, _ret, _func):
    """藏起来的玩家本体是敌人的目标（见 aggro）。游戏按“没显示”会答成对寻敌隐藏，变身期间改答不隐藏；死亡复活照原版。"""
    s = B.session
    if s is not None and not s.dead and B.is_player(pawn):
        return Block, False
    return None


@hook("Engine.PlayerController:PreClientTravel", Type.PRE)
def _travel(pc: UObject, _args, _ret, _func) -> None:
    if pc == get_pc():
        B.on_travel()


def _on_enable() -> None:
    relics.pre_create_all()


def _on_disable() -> None:
    B.stop(get_pc(), "关闭了模组")


mod = build_mod(
    supported_games=Game.BL2,
    coop_support=CoopSupport.HostOnly,
    options=[
        relics.drop_chance,
        camera.distance_option,
        camera.side_option,
        camera.height_option,
        relics.known,
        relics.known_maps,
    ],
    hooks=[_tick, _died, _body_loot, _player_damage, _body_damage, _movement_physics, _menu_check, _menu_result, _player_hidden, _travel, *control.HOOKS],
    on_enable=_on_enable,
    on_disable=_on_disable,
)
relics.mod = mod
