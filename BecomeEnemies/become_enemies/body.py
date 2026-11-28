from __future__ import annotations

import math

import unrealsdk
from mods_base import ENGINE, get_pc
from unrealsdk.unreal import UObject, WeakPointer

from . import aggro, camera, control, downed, hud, relics, species, summons
from .util import (
    alive,
    find,
    first_struct,
    injured,
    is_a,
    keep_alive,
    log,
    make,
    place,
    player_pawn,
    rot,
    set_physics,
    tell,
    v3,
    vec,
    warn,
    warn_once,
)

PHYS_NONE = 0
PHYS_WALKING = 1
PHYS_FALLING = 2
PHYS_NAVMESH = 12
RETRY_DELAY = 3.0
EQUIP_EVERY = 0.25
SETTLE = 1.0
SETTLE_NUDGE = 3.0
SETTLE_MAX = 10.0
SWAP_GRACE = 2.0
BURY_DEPTH = 50000.0
FLOOR_PROBE = 3000.0
TELEPORT_JUMP = 800.0
HOLDING_MAX = 30.0


class Session:
    def __init__(self, relic_path: str, enemy_path: str) -> None:
        self.relic_path = relic_path
        self.enemy_path = enemy_path
        self.species = species.of_path(enemy_path) or species.LOADER
        self.display = relics.display_for(enemy_path)
        self.player = WeakPointer()
        self.body = WeakPointer()
        self.mind = WeakPointer()
        self.saved: dict[str, object] = {}
        self.hidden_parts: list[WeakPointer] = []
        self.downed = False
        self.dead = False
        self.dead_at = 0.0
        self.kill_pending = False
        self.killing = False
        self.death_step = 0
        self.death_seen = ""
        self.seen_at = 0.0
        self.respawn_warned = False
        self.release_pending = False
        self.map = ""
        self.stand_pending = False
        self.fire_held = False
        self.alt_held = False


session: Session | None = None
_clock = 0.0
_retry_at = 0.0
_equip_at = -1.0
_equipped: tuple[str, str] | None = None
_factory: UObject | None = None
_leftovers: list[WeakPointer] = []
_sweep_at = 0.0
_wait_since: float | None = None
_ground_since: float | None = None
_nudged = False
_settle_seen = -100.0
_swap_until = -100.0
_packages_tried: set[str] = set()
_placed: tuple[float, float, float] | None = None
_holding_since: float | None = None


# --- 供钩子判断 ---------------------------------------------------------------------------------------
def body() -> UObject | None:
    return session.body() if session is not None else None


def is_body(obj: UObject | None) -> bool:
    b = body()
    return b is not None and obj is not None and obj == b


def is_body_mind(obj: UObject | None) -> bool:
    if session is None or obj is None:
        return False
    m = session.mind()
    return m is not None and obj == m


def is_player(obj: UObject | None) -> bool:
    if session is None or obj is None:
        return False
    p = session.player()
    return p is not None and obj == p


def active() -> bool:
    return session is not None and body() is not None and not session.dead


# --- 圣物栏 -------------------------------------------------------------------------------------------
def equipped_relic(pawn: UObject) -> tuple[str, str] | None:
    """玩家装着的变身圣物：(圣物路径, 敌人平衡定义路径)。"""
    try:
        item = pawn.InvManager.ItemChain
    except Exception:  # noqa: BLE001
        return None
    n = 0
    while item is not None and n < 32:
        n += 1
        try:
            if str(item.Class.Name) == "WillowArtifact":
                bal = item.DefinitionData.BalanceDefinition
                enemy = relics.enemy_for(bal)
                if enemy is not None:
                    return bal._path_name(), enemy
                return None
            item = item.Inventory
        except Exception:  # noqa: BLE001
            return None
    return None


# --- 生成身体 -----------------------------------------------------------------------------------------
def _balance(path: str) -> UObject | None:
    bal = find("AIPawnBalanceDefinition", path)
    for package in relics.packages_for(path):
        if bal is not None:
            break
        if package in _packages_tried:
            continue
        _packages_tried.add(package)
        try:
            unrealsdk.load_package(package)
            log(f"读入 {package} 以取得 {path} 的定义")
        except Exception as e:  # noqa: BLE001
            warn(f"读入 {package} 失败: {e!r}")
        bal = find("AIPawnBalanceDefinition", path)
    fallback = getattr(species.of_path(path), "fallback", "")
    if bal is None and fallback:
        bal = find("AIPawnBalanceDefinition", fallback)
        if bal is not None:
            log(f"找不到 {path}，改用 {fallback}")
    keep_alive(bal)
    return bal


def _master() -> UObject:
    return unrealsdk.find_class("GearboxGlobals").ClassDefaultObject.GetGearboxGlobals().GetPopulationMaster()


def _spawn(pc: UObject, pawn: UObject, balance: UObject) -> UObject | None:
    global _factory
    if _factory is None:
        _factory = make("PopulationFactoryBalancedAIPawn", "BE_BodyFactory")
    _factory.PawnBalanceDefinition = balance
    master = _master()
    x, y, z = v3(pawn.Location)
    yaw = int(pc.Rotation.Yaw)
    fx, fy = math.cos(yaw * math.pi / 32768.0), math.sin(yaw * math.pi / 32768.0)
    try:
        stage = int(pc.PlayerReplicationInfo.ExpLevel)
    except Exception:  # noqa: BLE001
        stage = 1
    for ahead, up in ((0.0, 60.0), (150.0, 100.0), (-150.0, 100.0), (0.0, 250.0)):
        try:
            actor = master.SpawnActorFromOpportunity(
                TheFactory=_factory,
                SpawnLocation=vec(x + fx * ahead, y + fy * ahead, z + up),
                SpawnLocationContextObject=None,
                SpawnRotation=rot(0, yaw),
                GameStage=stage,
                Rarity=1,
                OpportunityIdx=0,
                PopOppFlags=0,
                bForceSpawn=True,
                bCanSave=False,
            )
        except Exception as e:  # noqa: BLE001
            warn(f"生成身体出错: {e!r}")
            actor = None
        if is_a(actor, "WillowAIPawn"):
            return actor
    return None


def _ai_off(b: UObject, pawn: UObject) -> None:
    mind = b.Controller
    if mind is not None:
        session.mind.replace(mind)
        for name, value in (("bDisabledDueToPopulationIrrelevance", True), ("bWantsToFireWeapon", False)):
            try:
                setattr(mind, name, value)
            except Exception:  # noqa: BLE001
                pass
        try:
            mind.StopMovement()
        except Exception:  # noqa: BLE001
            pass
        try:
            mind.SetTickIsDisabled(True)
        except Exception as e:  # noqa: BLE001
            warn(f"停掉 AI 控制器的每帧更新失败: {e!r}")
    else:
        warn("身体没有控制器，AI 开关和瞄准可能不生效")
    try:
        b.bRunPhysicsWithNoController = True
        b.SetPhysics(PHYS_WALKING)
    except Exception as e:  # noqa: BLE001
        warn(f"身体切换到普通行走失败: {e!r}")
    try:
        aggro.set_allegiance(b, pawn.Allegiance, register=False)
    except Exception as e:  # noqa: BLE001
        warn(f"改阵营失败: {e!r}")


def detach_mind() -> None:
    """把 AI 控制器从身体上摘下来。挂着它时身体推不动，朝向也会被它改回去。"""
    b = body()
    mind = session.mind() if session is not None else None
    if b is None or mind is None:
        return
    try:
        mind.UnPossess()
    except Exception as e:  # noqa: BLE001
        warn(f"摘掉 AI 控制器失败: {e!r}")
        return
    aggro.unlist(b)
    try:
        b.bRunPhysicsWithNoController = True
        b.SetPhysics(PHYS_WALKING)
        if int(b.Physics) == PHYS_NAVMESH:
            b.Physics = PHYS_WALKING
    except Exception as e:  # noqa: BLE001
        warn(f"摘掉控制器后切换行走失败: {e!r}")


def _make_body(pc: UObject, pawn: UObject) -> bool:
    global _placed
    bal = _balance(session.enemy_path)
    if bal is None:
        tell(f"找不到{session.display}的定义，没法变身")
        return False
    b = _spawn(pc, pawn, bal)
    if b is None:
        tell(f"{session.display}没生成出来，3 秒后再试")
        return False
    session.body.replace(b)
    _ai_off(b, pawn)
    aggro.reset()
    summons.reset()
    detach_mind()
    _snap_to_floor(b, pawn)
    _placed = None
    session.downed = False
    log(f"生成身体 {b._path_name()}（{bal.Name}）")
    return True


def _cylinder(actor: UObject) -> tuple[float, float]:
    try:
        c = actor.CylinderComponent
        return float(c.CollisionRadius), float(c.CollisionHeight)
    except Exception:  # noqa: BLE001
        return 40.0, 80.0


def _floor_below(actor: UObject, x: float, y: float, z: float, depth: float) -> float | None:
    """往下探地面。连物体一起探（避难所的地板有些是物体，只探地形会穿过去），碰到角色就从它下面接着探。"""
    top = z
    for _ in range(4):
        try:
            result = actor.Trace(
                vec(0.0, 0.0, 0.0), vec(0.0, 0.0, 0.0), vec(x, y, z - depth), vec(x, y, top), True, vec(1.0, 1.0, 1.0)
            )
        except Exception as e:  # noqa: BLE001
            warn_once("floor", f"探地面失败: {e!r}")
            return None
        items = result if isinstance(result, tuple) else (result,)
        hit = items[0] if items and items[0] is not None and not hasattr(items[0], "X") else None
        point = first_struct(result, "X")
        if hit is None or point is None:
            return None
        if is_a(hit, "Pawn") or is_a(hit, "Projectile"):
            top = float(point.Z) - 5.0
            continue
        return float(point.Z)
    return None


def _put_at_player(b: UObject, pawn: UObject, x: float, y: float) -> tuple[float, float, float] | None:
    """把身体放到 (x, y) 的地面上。探不到地面就按玩家脚底的高度放（玩家是站稳了才走到这一步的）。"""
    try:
        pz = float(pawn.Location.Z)
    except Exception:  # noqa: BLE001
        return None
    _, h = _cylinder(b)
    _, ph = _cylinder(pawn)
    floor = _floor_below(b, x, y, pz + 20.0, FLOOR_PROBE)
    if floor is None:
        floor = pz - ph
    spot = (x, y, floor + h + 2.0)
    place(b, *spot)
    b.Velocity = vec(0.0, 0.0, 0.0)
    return spot


def _snap_to_floor(b: UObject, pawn: UObject) -> None:
    """生成点是玩家中心往上一点，敌人（例如装载机）往往比玩家高得多，身体下半截会埋进地板。潘多拉的厚地形会把它推出来，
    避难所这种悬空城市的薄地板推不出来，身体直接漏到城市底下的虚空里。生成后按玩家脚下的地面重新放。"""
    try:
        x, y, z = v3(b.Location)
        px, py, pz = v3(pawn.Location)
    except Exception:  # noqa: BLE001
        return
    if _floor_below(b, x, y, pz + 20.0, FLOOR_PROBE) is None:
        x, y = px, py
    spot = _put_at_player(b, pawn, x, y)
    if spot is not None:
        log(f"身体落到地面：z={spot[2]:.0f}（原来 {z:.0f}，玩家 {pz:.0f}）")


def _follow_teleport(pawn: UObject, b: UObject) -> None:
    """玩家每帧都被模组放在身体顶上；离那里很远，说明是游戏或别的模组把玩家挪走了（传送、地图标记传送），
    身体跟过去，而不是把玩家拉回来。"""
    if _placed is None:
        return
    try:
        px, py, pz = v3(pawn.Location)
    except Exception:  # noqa: BLE001
        return
    if math.dist((px, py, pz), _placed) < TELEPORT_JUMP:
        return
    log(f"玩家被挪到了 ({px:.0f}, {py:.0f}, {pz:.0f})，身体跟过去")
    _put_at_player(b, pawn, px, py)


def in_holding(pc: UObject) -> bool:
    """传送时游戏先把玩家关进地图底下的暂存间，等地图读完才放到传送站。暂存间里有地板，玩家看起来是站稳的；
    在那里生成身体、每帧把玩家拉回身体旁边，游戏就放不出来，画面一直是黑的。"""
    global _holding_since
    try:
        holding = bool(pc.bIsInHolding)
    except Exception:  # noqa: BLE001
        holding = False
    if not holding:
        if _holding_since is not None:
            log("玩家离开传送暂存间")
        _holding_since = None
        return False
    if _holding_since is None:
        _holding_since = _clock
        log("玩家在传送暂存间里，等游戏放出来")
    if _clock - _holding_since > HOLDING_MAX:
        warn_once("holding", f"玩家在暂存间里待了 {HOLDING_MAX:.0f} 秒还没出来，不再等")
        return False
    return True


def _destroy_body() -> None:
    b = body()
    mind = session.mind() if session is not None else None
    if session is not None:
        session.body.replace(None)
        session.mind.replace(None)
    if b is not None:
        log("删除旧身体")
    _remove(b)
    _remove(mind)
    _remove(b)
    if b is not None:
        log("旧身体已删除" if not alive(b) else "旧身体还在，已藏起来")


def _remove(actor: UObject | None) -> None:
    """删掉身体或它的控制器。删不掉就藏起来、关碰撞，之后每秒再删一次。"""
    if not alive(actor):
        return
    _destroy(actor)
    if alive(actor) and is_a(actor, "WillowAIPawn"):
        _destroy_from_population(actor)
    if not alive(actor):
        return
    if any(ref() == actor for ref in _leftovers):
        return
    failed = _disable(actor)
    # 只留弱引用：换地图后游戏会释放这些对象，裸指针再去读就会让游戏崩溃（保存并退出时就是这样闪退的）。
    _leftovers.append(WeakPointer(actor))
    note = f"（没成功的步骤：{'、'.join(failed)}）" if failed else ""
    warn(f"{actor._path_name()} 没删掉，已关掉碰撞并挪到地图下面，稍后再删{note}")


def _destroy_from_population(actor: UObject) -> None:
    """身体是从刷怪系统生成的，Destroy 删不掉时让刷怪系统自己删。"""
    try:
        _factory.DestroyPopulationActor(
            Master=_master(),
            SpawnFactory=_factory,
            nOpportunityIdx=0,
            ActorToDestroy=actor,
            CreationFlags=0,
            bDontSaveActor=True,
        )
    except Exception as e:  # noqa: BLE001
        warn_once("pop-destroy", f"刷怪系统删除身体失败: {e!r}")


def _disable(actor: UObject) -> list[str]:
    """删不掉的身体：藏起来、所有碰撞都关掉、挪到地图下面很远的地方，免得变成看不见的墙。返回没成功的步骤。"""
    failed: list[str] = []

    def do(name: str, call) -> None:
        try:
            call()
        except Exception:  # noqa: BLE001
            failed.append(name)

    do("取消目标", lambda: actor.Behavior_RegisterTargetable(bUnregister=True))
    do("隐藏", lambda: actor.SetHidden(True))
    do("关碰撞", lambda: actor.SetCollision(bNewColActors=False, bNewBlockActors=False))
    do("关物理", lambda: actor.SetPhysics(PHYS_NONE))
    for name in ("bCollideWorld", "bBlockActors", "bCollideActors", "bCanBeDamaged", "bProjTarget"):
        try:
            setattr(actor, name, False)
        except Exception:  # noqa: BLE001
            pass
    for field in ("CollisionComponent", "CylinderComponent", "Mesh"):
        comp = getattr(actor, field, None)
        if comp is None:
            continue
        do(f"{field} 碰撞", lambda c=comp: c.SetActorCollision(
            NewCollideActors=False, NewBlockActors=False, NewAlwaysCheckCollision=False))
        do(f"{field} 射线", lambda c=comp: c.SetTraceBlocking(NewBlockZeroExtent=False, NewBlockNonZeroExtent=False))
        do(f"{field} 刚体", lambda c=comp: c.SetBlockRigidBody(bNewBlockRigidBody=False))
    try:
        x, y, z = v3(actor.Location)
        place(actor, x, y, z - BURY_DEPTH)
    except Exception:  # noqa: BLE001
        failed.append("挪走")
    if is_a(actor, "WillowAIPawn"):
        do("停用", lambda: actor.ShutDown())
    return failed


def bury(actor: UObject) -> None:
    """挡路的模组残留：玩家本体只关碰撞，别的照删不掉的身体处理。"""
    if is_player(actor):
        try:
            actor.SetCollision(bNewColActors=False, bNewBlockActors=False)
        except Exception:  # noqa: BLE001
            pass
        log("藏着的玩家本体挡路，已关掉它的碰撞")
        return
    failed = _disable(actor)
    log(f"挡路的 {actor._path_name()} 已关掉碰撞挪走" + (f"（没成功：{'、'.join(failed)}）" if failed else ""))


def _destroy(actor: UObject) -> None:
    try:
        if bool(actor.bNoDelete):
            actor.bNoDelete = False
    except Exception:  # noqa: BLE001
        pass
    result = None
    try:
        result = actor.Destroy()
    except Exception as e:  # noqa: BLE001
        result = e
    if alive(actor):
        flags = [f"Destroy返回={result!r}"]
        for name in ("bNoDelete", "bStatic", "Role", "bTearOff", "bPendingDelete"):
            try:
                flags.append(f"{name}={getattr(actor, name)}")
            except Exception:  # noqa: BLE001
                pass
        warn_once(f"destroy:{actor.Class.Name}", f"{actor.Class.Name} 删不掉：{' '.join(flags)}")


def _sweep_leftovers() -> None:
    global _sweep_at
    if not _leftovers or _clock - _sweep_at < 1.0:
        return
    _sweep_at = _clock
    for ref in list(_leftovers):
        actor = ref()
        if actor is not None and alive(actor):
            _destroy(actor)
        if actor is None or not alive(actor):
            _leftovers.remove(ref)
            if actor is not None:
                log("残留的旧身体已删除")


def forget_leftovers() -> None:
    _leftovers.clear()


# --- 玩家本体 -----------------------------------------------------------------------------------------
_PLAYER_FIELDS = ("bCollideActors", "bBlockActors", "bCollideWorld", "bCanBeDamaged", "bProjTarget")


def _hide_player(pawn: UObject) -> None:
    if not session.saved:
        for name in _PLAYER_FIELDS:
            try:
                session.saved[name] = bool(getattr(pawn, name))
            except Exception:  # noqa: BLE001
                pass
    try:
        pawn.SetCollision(bNewColActors=False, bNewBlockActors=False)
    except Exception:  # noqa: BLE001
        pass
    for name, value in (("bCollideWorld", False), ("bCanBeDamaged", False), ("bProjTarget", False)):
        try:
            setattr(pawn, name, value)
        except Exception:  # noqa: BLE001
            pass
    # 本体是敌人的目标（见 aggro），不受伤、子弹穿过，挨打的是包着它的身体
    aggro.list_player(pawn)
    _set_hidden(pawn, True)
    try:
        set_physics(pawn, PHYS_NONE)
    except Exception:  # noqa: BLE001
        pass


def solid_player(pawn: UObject) -> None:
    """复活后等站稳期间，玩家本体要能踩住地面：变身时关掉的地形碰撞先恢复，生成身体时 _hide_player 会再关掉。
    不恢复的话，玩家从重生站穿过地面掉出地图，死了又复活，无限循环。"""
    saved = session.saved if session is not None else {}
    _quiet_components(pawn, False)
    try:
        if bool(pawn.bCollideWorld) == bool(saved.get("bCollideWorld", True)):
            return
        pawn.bCollideWorld = bool(saved.get("bCollideWorld", True))
        pawn.SetCollision(
            bNewColActors=bool(saved.get("bCollideActors", True)),
            bNewBlockActors=bool(saved.get("bBlockActors", True)),
        )
        log("复活了，先恢复玩家碰撞让他落地")
    except Exception as e:  # noqa: BLE001
        warn_once("solid", f"恢复玩家碰撞失败: {e!r}")


def free_player(pawn: UObject) -> None:
    """玩家要死了：本体的碰撞、物理、受伤恢复成变身前的样子，死亡和重生站复活都交给游戏自己走
    （地形碰撞关着会穿过地面掉出地图）。本体仍藏着，不然身体倒下的地方会冒出一具玩家尸体；
    复活流程自己会把玩家显示出来，走完生成身体时 _hide_player 再藏起来。
    物理只在被模组冻住（0）时放开，正在播死亡布娃娃就不动。"""
    saved = session.saved if session is not None else {}
    _quiet_components(pawn, False)
    try:
        pawn.SetCollision(
            bNewColActors=bool(saved.get("bCollideActors", True)),
            bNewBlockActors=bool(saved.get("bBlockActors", True)),
        )
    except Exception:  # noqa: BLE001
        pass
    for name in ("bCollideWorld", "bCanBeDamaged", "bProjTarget"):
        try:
            setattr(pawn, name, bool(saved.get(name, True)))
        except Exception:  # noqa: BLE001
            pass
    try:
        if int(pawn.Physics) == PHYS_NONE:
            set_physics(pawn, PHYS_FALLING)
    except Exception as e:  # noqa: BLE001
        warn_once("reveal-phys", f"玩家物理恢复失败: {e!r}")
    log("玩家本体恢复碰撞（仍藏着），死亡和复活照原版走")


_PLAYER_MESHES = ("Mesh", "HeadMesh", "Arms", "MeleeWeaponMesh", "AttachedMeleeWeaponMesh")
_ATTACH_MAX = 48


# 只关模型：子弹射线打的是模型的物理体，圆柱体本来就让射线穿过。圆柱体留着，捡钱捡弹药靠它碰
_COLLIDERS = ("Mesh", "HeadMesh", "Arms")


def _quiet_components(pawn: UObject, hidden: bool) -> None:
    """玩家本体的模型碰撞关掉。只关角色的 SetCollision 关不住（变身中日志一直是碰撞=True），
    角色又不再隐藏，敌人的子弹会打在本体上被拦掉，身体不掉血。"""
    saved = session.saved if session is not None else {}
    for name in _COLLIDERS:
        comp = getattr(pawn, name, None)
        if comp is None:
            continue
        key = f"col:{name}"
        try:
            if hidden:
                if key not in saved:
                    saved[key] = (bool(comp.CollideActors), bool(comp.BlockActors))
                if bool(comp.CollideActors) or bool(comp.BlockActors):
                    comp.SetActorCollision(NewCollideActors=False, NewBlockActors=False)
            elif key in saved:
                collide, block = saved.pop(key)
                comp.SetActorCollision(NewCollideActors=collide, NewBlockActors=block)
        except Exception as e:  # noqa: BLE001
            warn_once(f"col:{name}", f"{'关' if hidden else '恢复'}玩家 {name} 的碰撞失败: {e!r}")


def _hide_attachments(parts: list[UObject], hidden: bool) -> None:
    """模型上挂的东西（头发、装饰之类）：藏起时只藏原本显示着的，放出时只放这些。"""
    mine = session.hidden_parts if session is not None else []
    if not hidden:
        for ref in mine:
            c = ref()
            if c is not None:
                try:
                    c.SetHidden(False)
                except Exception:  # noqa: BLE001
                    pass
        mine.clear()
        return
    def children(c: UObject) -> list[UObject]:
        try:
            return [a.Component for a in c.Attachments if a.Component is not None]
        except Exception:  # noqa: BLE001
            return []

    rows = [k for p in parts for k in children(p)]
    seen = 0
    while rows and seen < _ATTACH_MAX:
        seen += 1
        c = rows.pop()
        rows.extend(children(c))
        try:
            if not bool(c.HiddenGame):
                c.SetHidden(True)
                if not any(ref() == c for ref in mine):
                    mine.append(WeakPointer(c))
        except Exception:  # noqa: BLE001
            continue


def _set_hidden(pawn: UObject, hidden: bool) -> None:
    """藏起或放出玩家的模型和武器。玩家本体这个角色本身不设隐藏：角色隐藏时，原生寻敌判定它“对寻敌隐藏”
    （引擎里原生函数直接调用，钩子拦不到），敌人就不会把本体当目标（见 aggro）。
    藏起时记下每个模型原来的显示状态，放出时按原样还原，第一人称手臂和第三人称身体各回各的。"""
    saved = session.saved if session is not None else {}
    try:
        if bool(pawn.bHidden):
            pawn.SetHidden(False)
    except Exception:  # noqa: BLE001
        pass
    parts: list[UObject] = []
    for name in _PLAYER_MESHES:
        comp = getattr(pawn, name, None)
        if comp is None:
            continue
        parts.append(comp)
        key = f"mesh:{name}"
        try:
            if hidden:
                was = bool(comp.HiddenGame)
                saved.setdefault(key, was)
                if not was:
                    comp.SetHidden(True)
            elif key in saved:
                comp.SetHidden(bool(saved.pop(key)))
        except Exception as e:  # noqa: BLE001
            warn_once(f"mesh:{name}", f"{'藏起' if hidden else '放出'}玩家模型 {name} 失败: {e!r}")
    _hide_attachments(parts, hidden)
    _quiet_components(pawn, hidden)
    weapon = getattr(pawn, "Weapon", None)
    if weapon is not None:
        try:
            if bool(weapon.bHidden) != hidden:
                weapon.SetHidden(hidden)
        except Exception:  # noqa: BLE001
            pass


def _show_player(pawn: UObject, where: UObject | None) -> None:
    if where is not None and alive(where):
        try:
            bx, by, bz = v3(where.Location)
            bottom = bz - float(where.CylinderComponent.CollisionHeight)
            ph = float(pawn.CylinderComponent.CollisionHeight)
            place(pawn, bx, by, bottom + ph + 10.0)
        except Exception:  # noqa: BLE001
            pass
    saved = session.saved if session is not None else {}
    try:
        pawn.SetCollision(
            bNewColActors=bool(saved.get("bCollideActors", True)),
            bNewBlockActors=bool(saved.get("bBlockActors", True)),
        )
    except Exception:  # noqa: BLE001
        pass
    for name in ("bCollideWorld", "bCanBeDamaged", "bProjTarget"):
        if name in saved:
            try:
                setattr(pawn, name, saved[name])
            except Exception:  # noqa: BLE001
                pass
    _set_hidden(pawn, False)
    aggro.list_player(pawn)
    try:
        set_physics(pawn, PHYS_FALLING)
    except Exception as e:  # noqa: BLE001
        warn(f"玩家落地物理恢复失败: {e!r}")


def _eye(actor: UObject) -> float:
    """眼睛离身体中心多高。没写的按碰撞高度估，避免镜头落到脚上。"""
    try:
        eye = float(actor.BaseEyeHeight)
    except Exception:  # noqa: BLE001
        eye = 0.0
    if eye > 1.0:
        return eye
    try:
        return float(actor.CylinderComponent.CollisionHeight) * 0.8
    except Exception:  # noqa: BLE001
        return 64.0


def gun_point(b: UObject) -> tuple[float, float, float] | None:
    """枪口的世界坐标。持枪装载机镜头对着枪，准星和弹道才重合；别的持枪敌人也用枪口，不用头顶或眼睛。"""
    try:
        weapon = b.Weapon
    except Exception:  # noqa: BLE001
        return None
    if weapon is None:
        return None
    try:
        mesh = weapon.Mesh
    except Exception:  # noqa: BLE001
        mesh = None
    if mesh is None:
        return None
    try:
        return v3(weapon.GetWeaponMuzzleLocation(mesh))
    except Exception:  # noqa: BLE001
        return None


def _follow(pawn: UObject, b: UObject) -> None:
    """玩家本体藏在枪口高度（没枪就用眼睛）：镜头围着枪口转，和持枪装载机一样。拾取和交互也在身体的位置。
    直接写 Location 不会带着模型、碰撞体这些部件一起挪，它们会留在变身时的地方；敌人瞄的是部件上的点，
    所以直接写完要强制刷新部件位置。"""
    global _placed
    try:
        bx, by, bz = v3(b.Location)
        gun = gun_point(b)
        look_z = gun[2] if gun is not None and gun[2] > bz else bz + _eye(b)
        if bool(pawn.bCollideActors):
            pawn.SetCollision(bNewColActors=False, bNewBlockActors=False)
        direct = place(pawn, bx, by, look_z - _eye(pawn) + camera.height())
        if direct:
            try:
                pawn.ForceUpdateComponents(False, True)
            except Exception as e:  # noqa: BLE001
                warn_once("follow-components", f"刷新玩家本体部件位置失败: {e!r}")
        aggro.note_follow(direct)
        _placed = v3(pawn.Location)
        pawn.Velocity = vec(*v3(b.Velocity))
        pawn.Acceleration = vec(0.0, 0.0, 0.0)
        if int(pawn.Physics) != PHYS_NONE:
            set_physics(pawn, PHYS_NONE)
    except Exception as e:  # noqa: BLE001
        warn(f"玩家跟随身体失败: {e!r}")
    _set_hidden(pawn, True)


# --- 进出变身 -----------------------------------------------------------------------------------------
def start(pc: UObject, pawn: UObject, relic_path: str, enemy_path: str) -> None:
    global session, _retry_at
    session = Session(relic_path, enemy_path)
    session.map = current_map()
    session.player.replace(pawn)
    _hide_player(pawn)
    if not _make_body(pc, pawn):
        _show_player(pawn, None)
        session = None
        _retry_at = _clock + RETRY_DELAY
        return
    camera.begin(pc, pawn)
    log(f"变身时的地图：{session.map or '未知'}")
    tell(f"变身：{session.display}")


def stop(pc: UObject | None, reason: str, *, place: bool = True, first_person: bool = True) -> None:
    global session, _placed
    if session is None:
        return
    _placed = None
    pawn = session.player()
    b = body()
    control.release(b)
    hud.release(pawn, keep_current=session.dead or session.downed or (pawn is not None and injured(pawn)))
    if pawn is not None and alive(pawn):
        _show_player(pawn, b if place and not session.dead else None)
    _destroy_body()
    camera.end(pc, pawn, first_person=first_person)
    session = None
    tell(f"变回玩家（{reason}）")


def respawn_body(pc: UObject, pawn: UObject) -> None:
    """重生站复活或身体丢了：在玩家现在的位置重新生成一个满血的身体。"""
    global _retry_at
    old = body()
    control.release(old if alive(old) else None)
    _destroy_body()
    session.dead = session.downed = session.stand_pending = session.fire_held = session.kill_pending = False
    session.killing = False
    _hide_player(pawn)
    if not _make_body(pc, pawn):
        _retry_at = _clock + RETRY_DELAY


def _grounded(pawn: UObject) -> bool:
    try:
        return int(pawn.Physics) == PHYS_WALKING and pawn.Base is not None
    except Exception:  # noqa: BLE001
        return False


def settled(pawn: UObject) -> bool:
    """玩家在地上站稳一阵才生成身体。刚换完地图或刚复活时，玩家的位置还没摆好，在那里生成身体会掉进虚空。"""
    global _wait_since, _ground_since, _nudged, _settle_seen
    if _wait_since is None or _clock - _settle_seen > 0.5:
        _wait_since, _ground_since, _nudged = _clock, None, False
    _settle_seen = _clock
    ok = False
    if _grounded(pawn):
        if _ground_since is None:
            _ground_since = _clock
        ok = _clock - _ground_since >= SETTLE
    else:
        _ground_since = None
        if not _nudged and _clock - _wait_since >= SETTLE_NUDGE:
            _nudged = True
            try:
                if int(pawn.Physics) == PHYS_NONE:
                    set_physics(pawn, PHYS_FALLING)
                    log(f"玩家停在半空，先让他落地再生成身体（物理={int(pawn.Physics)}）")
            except Exception:  # noqa: BLE001
                pass
        if _clock - _wait_since >= SETTLE_MAX:
            warn(f"等了 {SETTLE_MAX:.0f} 秒玩家还没站稳（物理={getattr(pawn, 'Physics', None)}），直接生成身体")
            ok = True
    if ok:
        _wait_since = None
    return ok


TRANSITION_MAPS = ("fakeentry", "menumap", "loader")


def _loading_map(pc: UObject) -> bool:
    """换地图途中的过渡关卡里不生成身体，这些关卡很快就会被卸掉。"""
    try:
        return pc._path_name().split(".", 1)[0].lower() in TRANSITION_MAPS
    except Exception:  # noqa: BLE001
        return False


def current_map() -> str:
    for get in (
        lambda: get_pc().WorldInfo.GetStreamingPersistentMapName(),
        lambda: ENGINE.GetCurrentWorldInfo().GetStreamingPersistentMapName(),
        lambda: ENGINE.GetCurrentWorldInfo()._path_name().split(".", 1)[0],
    ):
        try:
            name = str(get()).lower()
        except Exception:  # noqa: BLE001
            continue
        if name and name != "none":
            return name
    warn_once("map-name", "取不到当前地图名，换地图检测不可用")
    return ""


def on_travel() -> None:
    global _retry_at, _swap_until
    if session is not None:
        stop(None, "换地图", place=False, first_person=False)
    forget_leftovers()
    _packages_tried.clear()
    _retry_at = _clock + RETRY_DELAY
    _swap_until = -100.0


def _map_changed() -> bool:
    """换地图不一定经过 PreClientTravel（传送去避难所那次就没有），所以每帧再比一次地图名。
    不退出的话，新地图里背包还没读回来，会被当成"卸下了圣物"：玩家被挪到旧地图里身体的坐标（新地图里是虚空），
    又因为"刚换下圣物"跳过站稳检查，马上在那里生成身体。"""
    if session is None:
        return False
    now = current_map()
    if not now or not session.map or now == session.map:
        return False
    log(f"地图从 {session.map} 换成了 {now}")
    return True


# --- 每帧 ---------------------------------------------------------------------------------------------
def tick(pc: UObject, dt: float) -> None:
    global _clock, _equip_at, _equipped, _swap_until, _placed
    _clock += dt
    _sweep_leftovers()
    pawn = player_pawn(pc)
    if _map_changed():
        on_travel()

    if session is not None:
        p = session.player()
        if p is None or not alive(p):
            stop(pc, "角色不在了", place=False, first_person=False)
        elif pawn is None:
            try:
                in_vehicle = pc.Pawn is not None
            except Exception:  # noqa: BLE001
                in_vehicle = False
            if in_vehicle:
                stop(pc, "进了载具", place=False, first_person=False)
            return
        elif pawn != p:
            stop(pc, "角色换了", place=False, first_person=False)

    if pawn is None:
        return

    holding = in_holding(pc)
    if holding and session is not None and not session.dead:
        stop(pc, "传送中", place=False, first_person=False)
        _swap_until = -100.0

    if _clock - _equip_at >= EQUIP_EVERY or _clock < _equip_at:
        _equip_at = _clock
        _equipped = equipped_relic(pawn)

    if session is not None and (_equipped is None or _equipped[0] != session.relic_path):
        stop(pc, "卸下了圣物")
        _swap_until = _clock + SWAP_GRACE

    if session is None:
        aggro.baseline(pawn, dt)
        if _equipped is None or _clock < _retry_at or injured(pawn) or holding:
            return
        # 刚换下圣物时玩家就站在旧身体的位置上，不用等站稳
        if _clock >= _swap_until and not settled(pawn):
            return
        start(pc, pawn, *_equipped)
        if session is None:
            return

    if downed.tick(pc, pawn, session):
        _placed = None
        return

    b = body()
    if b is None or not alive(b):
        if _clock >= _retry_at and not _loading_map(pc):
            log("身体不见了，重新生成")
            respawn_body(pc, pawn)
        return

    _follow_teleport(pawn, b)
    _follow(pawn, b)
    camera.tick(pc, pawn, b)
    control.tick(pc, pawn, b, session, dt)
    hud.tick(pawn, b, session, dt)
    aggro.tick(pawn, b, dt)
    summons.tick(b, dt)
