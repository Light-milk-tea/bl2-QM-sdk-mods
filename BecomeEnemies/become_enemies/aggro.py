"""敌人对变身玩家的仇恨。原版敌人从可瞄准名单里按阵营找目标，被打时按伤害的来源记下“谁打了我”，再按威胁挑目标。

0.16.32 起敌人的目标就是玩家本体：本体藏在身体里（枪口或眼睛高度），留在可瞄准名单里，也不算对寻敌隐藏，
原版寻敌、威胁、记仇整套照常对它生效。身体退出名单，只当挨打的外壳：本体不受伤、子弹穿过它，打中的是身体。
身体打中敌人时，按原版受击告诉敌人是玩家打的。

敌人开枪时（enemy_aim），先让游戏照原版算出弹道，量出它偏离原版瞄准点多少（原版的命中误差、提前量），
再把同样的偏差套到朝向身体的方向上：选谁打、什么时候开枪、打得准不准都照原版，只是落点从本体挪到身体上。

不往寻敌、阵营判断上挂钩（0.16.9～0.16.28 那样挂钩让游戏闪退过）。"""

from __future__ import annotations

import math

from unrealsdk.unreal import UObject

from .util import alive, is_a, log, look_rot, rot, v3, warn_once

GUARD_EVERY = 0.5
DIAG_EVERY = 5.0
DIAG_RANGE = 3000.0
NOTIFY_GAP = 0.25
PLAYER_HIT_EVERY = 5.0
BODY_HIT_EVERY = 2.0

_clock = 0.0
_guard_at = -100.0
_diag_at = 0.0
_last_diag = ""
_credit_said = False
_offset_said = False
_offset_due = 1.0
_notified_at: dict[int, float] = {}
_player_hits = 0
_player_damage = 0.0
_player_hit_said_at = -100.0
_player_hit_from = ""
_body_hits = 0
_body_damage = 0.0
_body_hit_said_at = -100.0
_records: list[dict] = []
_base_clock = 0.0
_base_at = -100.0
_last_base = ""
_follow_frames = 0
_follow_direct = 0
_in_aim = False
_shots = 0
_shot_gap = 0.0
_shot_turn = 0.0
AIM_MIN_DIST = 50.0
PITCH_LIMIT = 16000

HOOKS: list = []


def _name(obj: UObject | None) -> str:
    return str(getattr(obj, "Name", None))


def set_allegiance(actor: UObject, want: UObject, *, register: bool = True) -> None:
    """换阵营。可被瞄准的名单按阵营分，先退出再换、换完重新登记。身体不登记，只让玩家本体当目标。"""
    try:
        actor.Behavior_RegisterTargetable(bUnregister=True)
    except Exception:  # noqa: BLE001
        pass
    actor.SetAllegiance(want)
    if not register:
        return
    try:
        actor.Behavior_RegisterTargetable(bUnregister=False)
    except Exception:  # noqa: BLE001
        pass


def list_player(pawn: UObject) -> None:
    """玩家本体留在可瞄准名单里，只留一份。"""
    try:
        pawn.Behavior_RegisterTargetable(bUnregister=True)
        pawn.Behavior_RegisterTargetable(bUnregister=False)
    except Exception as e:  # noqa: BLE001
        warn_once("list-player", f"玩家本体登记成可瞄准失败: {e!r}")


def unlist(b: UObject) -> None:
    """身体退出可瞄准名单：敌人只认玩家本体，不会把身体当成另一个目标。"""
    try:
        b.Behavior_RegisterTargetable(bUnregister=True)
    except Exception as e:  # noqa: BLE001
        warn_once("unlist", f"身体退出可瞄准名单失败: {e!r}")


def _guard(pawn: UObject, b: UObject, register: bool = False) -> None:
    """身体的阵营要一直是玩家的，不然敌人的子弹打中身体不掉血。附身时身体本身就是目标，改完要重新登记。"""
    want = pawn.Allegiance
    have = b.Allegiance
    if want is None or have == want:
        return
    log(f"身体阵营被改成 {_name(have)}，改回玩家阵营 {_name(want)}")
    set_allegiance(b, want, register=register)


def credit(pawn: UObject | None, victim: UObject, args) -> None:
    """身体打中了敌人：照原版玩家打中敌人时的受击通知，告诉敌人是玩家本体打的。
    伤害每下都记；“被谁打了”的通知同一个敌人 0.25 秒内只发一次，免得范围伤害和直接伤害同时进来时连发。"""
    global _credit_said
    if pawn is None:
        return
    try:
        inst = args.InstigatedBy
        if inst is not None and inst.Pawn == pawn:
            return
    except Exception:  # noqa: BLE001
        pass
    mind = getattr(victim, "Controller", None)
    if mind is None:
        return
    try:
        damage = float(getattr(args, "Damage", None) or 0.0)
    except Exception:  # noqa: BLE001
        damage = 0.0
    place = getattr(args, "HitLocation", None)
    try:
        mind.AddHitTargetRecord(HitByPawn=pawn, flNewDamage=damage, NewHitLocation=place)
    except Exception as e:  # noqa: BLE001
        warn_once("credit-record", f"给敌人记玩家打的伤害失败: {e!r}")
        return
    key = id(victim)
    if _clock - _notified_at.get(key, -100.0) >= NOTIFY_GAP:
        _notified_at[key] = _clock
        for what, call in (
            ("NotifyShotAtBy", lambda: mind.NotifyShotAtBy(ShootingPawn=pawn)),
            ("NotifyAttackedBy", lambda: mind.NotifyAttackedBy(Attacker=pawn, bDamaged=True)),
        ):
            try:
                call()
            except Exception as e:  # noqa: BLE001
                warn_once(f"credit-{what}", f"告诉敌人被玩家打了失败（{what}）: {e!r}")
    if not _credit_said:
        _credit_said = True
        log(f"{victim.Class.Name} 被身体打中（伤害来源 {_name(args.InstigatedBy)}），已按原版受击记成玩家打的")


def note_player_hit(args) -> None:
    """玩家本体被打到的伤害会被拦下（变身期间只该身体挨打）。记下来：敌人的攻击要是只打到本体打不到身体，这里会一直涨。"""
    global _player_hits, _player_damage, _player_hit_said_at, _player_hit_from
    _player_hits += 1
    try:
        _player_damage += float(args.Damage)
    except Exception:  # noqa: BLE001
        pass
    try:
        causer = args.DamageCauser
        _player_hit_from = _name(causer.Class) if causer is not None else _name(args.DamageType)
    except Exception:  # noqa: BLE001
        pass
    if _clock - _player_hit_said_at < PLAYER_HIT_EVERY:
        return
    _player_hit_said_at = _clock
    log(f"玩家本体挨打已拦下：累计 {_player_hits} 下、{_player_damage:.0f} 伤害，最近一下来自 {_player_hit_from}")


def _health(p: UObject) -> float:
    """血量在资源池里，Pawn.Health 对 AI 常年是 0，要用 GetHealth()。"""
    try:
        return float(p.GetHealth())
    except Exception:  # noqa: BLE001
        return float(p.Health)


def _source(args, inst_name: str = "InstigatedBy") -> str:
    try:
        inst = getattr(args, inst_name)
        who = inst.Pawn if inst is not None else None
    except Exception:  # noqa: BLE001
        inst = who = None
    causer = getattr(args, "DamageCauser", None)
    who_text = f"{_name(who.Class)}（{_name(who)}）" if who is not None else f"无角色（控制器 {_name(inst)}）"
    return f"{who_text}，伤害物 {_name(causer)}，伤害类型 {_name(getattr(args, 'DamageType', None))}"


def note_body_hit(b: UObject, args) -> None:
    """身体挨打。第一下就记，之后最多 2 秒一行：敌人到底打没打身体、伤害从哪来，都看这里。"""
    global _body_hits, _body_damage, _body_hit_said_at
    _body_hits += 1
    try:
        damage = float(args.Damage)
    except Exception:  # noqa: BLE001
        damage = 0.0
    _body_damage += damage
    if _body_hits > 1 and _clock - _body_hit_said_at < BODY_HIT_EVERY:
        return
    _body_hit_said_at = _clock
    try:
        hp = f"{_health(b):.0f}/{float(b.GetMaxHealth()):.0f}"
    except Exception:  # noqa: BLE001
        hp = "?"
    log(f"身体挨打：累计 {_body_hits} 下、{_body_damage:.0f} 伤害，这下之前血量 {hp}；最近一下 {damage:.0f}，来自 {_source(args)}")


def log_body_death(b: UObject, args) -> None:
    log(f"身体血量归零：凶手 {_source(args, 'Killer')}（之前共挨 {_body_hits} 下、{_body_damage:.0f} 伤害）")


def _classify(p: UObject, pawn: UObject, b: UObject | None, center: tuple[float, float, float]) -> str | None:
    if p == b or p == pawn or not alive(p) or not is_a(p, "WillowAIPawn"):
        return None
    if math.dist(v3(p.Location), center) > DIAG_RANGE:
        return "（太远）"
    if _health(p) <= 0.0:
        return "（已死）"
    mind = p.Controller
    if mind is None:
        return "没控制器"
    if not mind.IsEnemy(pawn):
        return "不当玩家是敌人"
    t = mind.GetCurrentTarget()
    if t == pawn or (b is not None and t == b):
        _read_record(mind, t, center)
    return "玩家" if t == pawn else "身体" if b is not None and t == b else "没目标" if t is None else "别人"


def _target_record(mind: UObject) -> UObject | None:
    got = mind.GetCurrentTargetInfo(None)
    return got[1] if isinstance(got, tuple) else None


def _read_record(mind: UObject, pawn: UObject, center: tuple[float, float, float]) -> None:
    """盯着玩家的敌人对目标的判断。原版按这些决定开不开枪、往哪打。
    瞄准点是它记录里的目标位置，量它离中心（变身时是身体中心，没变身时是玩家）多远。"""
    try:
        rec = _target_record(mind)
        if rec is None:
            return
        row = {
            "fire": int(rec.bCanFireAt), "see": bool(rec.bCanSeeOrHearTarget),
            "mine": float(rec.MyExposureToTarget), "theirs": float(rec.TargetExposureToMe),
        }
        for key, field in (("exposure", "Exposure"), ("cover", "CoverExposure"), ("threat", "ThreatLevel")):
            row[key] = int(getattr(rec, field, -1))
        for key, field in (("gun", "WeaponDotToTarget"), ("facing", "DotTargetFacing"), ("from", "DotFromTarget")):
            row[key] = float(getattr(rec, field, 0.0))
        row["lost"] = bool(getattr(rec, "bTargetLost", False))
        try:
            row["drift"] = math.dist(v3(rec.LastKnownLocation), v3(pawn.Location))
        except Exception:  # noqa: BLE001
            row["drift"] = -1.0
        try:
            row["aim"] = math.dist(v3(rec.GetTargetLocation()), center)
        except Exception:  # noqa: BLE001
            row["aim"] = -1.0
        _records.append(row)
    except Exception as e:  # noqa: BLE001
        warn_once("diag-record", f"读不到敌人的目标记录: {e!r}")


def _avg(key: str) -> float:
    return sum(r[key] for r in _records) / len(_records)


def _record_text() -> str:
    if not _records:
        return ""
    n = len(_records)
    fire = sum(1 for r in _records if r["fire"])
    see = sum(1 for r in _records if r["see"])
    lost = sum(1 for r in _records if r["lost"])
    levels = "/".join(f"{r['exposure']}{r['cover']}{r['threat']}" for r in _records)
    return (f"；盯玩家的 {n} 个里能开火 {fire}、看得见 {see}、跟丢 {lost}，它对玩家暴露 {_avg('mine'):.2f}、"
            f"玩家对它暴露 {_avg('theirs'):.2f}，枪口对准 {_avg('gun'):.2f}、玩家朝着它 {_avg('facing'):.2f}、"
            f"它朝着玩家 {_avg('from'):.2f}（1 是正对），记忆位置偏 {_avg('drift'):.0f}，瞄准点离中心 {_avg('aim'):.0f}，"
            f"暴露/掩体/威胁等级 {levels}")


def _scan(pawn: UObject, b: UObject | None, center: tuple[float, float, float]) -> tuple[str, int] | None:
    try:
        p = (b or pawn).WorldInfo.PawnList
    except Exception as e:  # noqa: BLE001
        warn_once("diag-list", f"仇恨诊断读不到角色列表: {e!r}")
        return None
    counts = {"玩家": 0, "身体": 0, "没目标": 0, "别人": 0, "不当玩家是敌人": 0, "没控制器": 0, "（已死）": 0, "（太远）": 0}
    _records.clear()
    n = 0
    while p is not None and n < 512:
        n += 1
        try:
            key = _classify(p, pawn, b, center)
            if key is not None:
                counts[key] += 1
        except Exception as e:  # noqa: BLE001
            warn_once(f"diag:{type(e).__name__}", f"仇恨诊断读 {getattr(p, 'Name', None)} 出错: {e!r}")
        try:
            p = p.NextPawn
        except Exception:  # noqa: BLE001
            break
    return ("，".join(f"{k} {v}" for k, v in counts.items() if v) or "没有敌人") + _record_text(), n


def _facing(pawn: UObject) -> str:
    """本体朝向和镜头朝向差多少。敌人看玩家朝不朝着自己，读的是本体的朝向。"""
    try:
        yaw = (int(pawn.Rotation.Yaw) - int(pawn.Controller.Rotation.Yaw)) & 0xFFFF
        return f"本体朝向比镜头偏 {min(yaw, 0x10000 - yaw) * 360 / 0x10000:.0f} 度"
    except Exception:  # noqa: BLE001
        return "本体朝向读不到"


def _mesh_gap(pawn: UObject) -> str:
    """本体模型的位置离本体多远。没变身时是模型本来的偏移；变身后大很多就是模型留在了旧地方。"""
    try:
        return f"本体模型离本体 {math.dist(v3(pawn.Mesh.GetPosition()), v3(pawn.Location)):.0f}"
    except Exception:  # noqa: BLE001
        return "本体模型位置读不到"


def note_follow(direct: bool) -> None:
    global _follow_frames, _follow_direct
    _follow_frames += 1
    _follow_direct += int(direct)


def _take_stats() -> str:
    global _follow_frames, _follow_direct, _shots, _shot_gap, _shot_turn
    text = f"本体直接写位置 {_follow_direct}/{_follow_frames} 帧"
    if _shots:
        text += (f"，敌人朝玩家开枪 {_shots} 次、原版瞄准点离身体平均 {_shot_gap / _shots:.0f}、"
                 f"弹道平均挪了 {_shot_turn / _shots:.1f} 度")
    _follow_frames = _follow_direct = _shots = 0
    _shot_gap = _shot_turn = 0.0
    return text


def _signed(uu: int) -> int:
    return ((int(uu) + 32768) & 0xFFFF) - 32768


def _body_point(b: UObject) -> tuple[float, float, float]:
    """身体上给敌人瞄的点。游戏给的可瞄准位置跑出身体碰撞范围就用身体中心。"""
    x, y, z = v3(b.Location)
    try:
        p = v3(b.GetTargetableLocation())
        cyl = b.CylinderComponent
        if math.hypot(p[0] - x, p[1] - y) <= float(cyl.CollisionRadius) + 50.0 and abs(p[2] - z) <= float(cyl.CollisionHeight) + 50.0:
            return p
    except Exception:  # noqa: BLE001
        pass
    return x, y, z


def _native_aim(weapon: UObject, start_fire):
    global _in_aim
    _in_aim = True
    try:
        try:
            from unrealsdk.hooks import prevent_hooking_direct_calls
        except ImportError:
            return weapon.GetAdjustedAim(start_fire)
        with prevent_hooking_direct_calls():
            return weapon.GetAdjustedAim(start_fire)
    finally:
        _in_aim = False


def enemy_aim(weapon: UObject, start_fire, pawn: UObject | None, b: UObject | None):
    """盯着玩家本体的敌人开枪：照原版算出弹道，把它相对原版瞄准点的偏差套到身体上。不是这种情况返回 None，交给游戏。"""
    global _shots, _shot_gap, _shot_turn
    if _in_aim or pawn is None or b is None or start_fire is None:
        return None
    inst = weapon.Instigator
    if inst is None or inst == b or inst == pawn:
        return None
    mind = inst.Controller
    if mind is None or mind.GetCurrentTarget() != pawn:
        return None
    start = v3(start_fire)
    try:
        rec = _target_record(mind)
        want = v3(rec.GetTargetLocation()) if rec is not None else v3(pawn.Location)
    except Exception:  # noqa: BLE001
        want = v3(pawn.Location)
    goal = _body_point(b)
    if math.dist(start, want) < AIM_MIN_DIST or math.dist(start, goal) < AIM_MIN_DIST:
        return None
    native = _native_aim(weapon, start_fire)
    to_want, to_goal = look_rot(start, want), look_rot(start, goal)
    dp = _signed(int(to_goal.Pitch) - int(to_want.Pitch))
    dy = _signed(int(to_goal.Yaw) - int(to_want.Yaw))
    pitch = max(-PITCH_LIMIT, min(PITCH_LIMIT, _signed(int(native.Pitch)) + dp))
    _shots += 1
    _shot_gap += math.dist(want, goal)
    _shot_turn += math.hypot(dp, dy) * 360.0 / 65536.0
    return rot(pitch, (int(native.Yaw) + dy) & 0xFFFF, int(native.Roll))


def _diagnose(pawn: UObject, b: UObject) -> None:
    """附近敌人都在盯谁。内容变了才记一行。"""
    global _last_diag
    try:
        center = v3(b.Location)
    except Exception as e:  # noqa: BLE001
        warn_once("diag-list", f"仇恨诊断读不到身体位置: {e!r}")
        return
    got = _scan(pawn, b, center)
    if got is None:
        return
    text, n = got
    if text == _last_diag:
        return
    _last_diag = text
    try:
        me = f"本体隐藏={bool(pawn.bHidden)} 碰撞={bool(pawn.bCollideActors)} 模型碰撞={bool(pawn.Mesh.CollideActors)}"
    except Exception:  # noqa: BLE001
        me = ""
    log(f"附近 {DIAG_RANGE:.0f} 内的敌人盯着：{text}（身体阵营 {_name(b.Allegiance)}，角色列表 {n} 个，{me}，"
        f"{_facing(pawn)}，{_mesh_gap(pawn)}，{_take_stats()}）")


def baseline(pawn: UObject, dt: float) -> None:
    """没变身时也按同样的格式记一份，和变身时对照。只在有敌人盯着玩家时记。"""
    global _base_clock, _base_at, _last_base
    _base_clock += dt
    if _base_clock - _base_at < DIAG_EVERY:
        return
    _base_at = _base_clock
    try:
        got = _scan(pawn, None, v3(pawn.Location))
    except Exception as e:  # noqa: BLE001
        warn_once("baseline", f"原版对照诊断出错: {e!r}")
        return
    if got is None or not _records:
        return
    text = got[0]
    if text == _last_base:
        return
    _last_base = text
    log(f"原版对照（没变身）附近 {DIAG_RANGE:.0f} 内的敌人盯着：{text}（{_facing(pawn)}，{_mesh_gap(pawn)}）")


def _say_offset(pawn: UObject, b: UObject) -> None:
    """敌人瞄的是玩家本体。本体离身体中心太远（小体型身体），子弹可能从身体边上擦过去。"""
    global _offset_said
    try:
        dz = float(pawn.Location.Z) - float(b.Location.Z)
        half = float(b.CylinderComponent.CollisionHeight)
    except Exception:  # noqa: BLE001
        return
    _offset_said = True
    try:
        hp = f"，身体血量 {_health(b):.0f}/{float(b.GetMaxHealth()):.0f}"
    except Exception:  # noqa: BLE001
        hp = ""
    log(f"敌人瞄的玩家本体在身体中心{'上' if dz >= 0 else '下'}方 {abs(dz):.0f}（身体半高 {half:.0f}）{hp}")


def tick(pawn: UObject, b: UObject, dt: float, *, body_target: bool = False) -> None:
    global _clock, _guard_at, _diag_at
    _clock += dt
    if not _offset_said and _clock >= _offset_due:
        _say_offset(pawn, b)
    if _clock - _guard_at >= GUARD_EVERY:
        _guard_at = _clock
        try:
            _guard(pawn, b, register=body_target)
        except Exception as e:  # noqa: BLE001
            warn_once("guard", f"检查身体阵营失败: {e!r}")
    if _clock - _diag_at >= DIAG_EVERY:
        _diag_at = _clock
        _diagnose(pawn, b)


def reset() -> None:
    global _last_diag, _credit_said, _offset_said, _offset_due, _player_hits, _player_damage, _player_hit_said_at
    global _body_hits, _body_damage, _body_hit_said_at, _follow_frames, _follow_direct, _shots, _shot_gap, _shot_turn
    _last_diag = ""
    _follow_frames = _follow_direct = _shots = 0
    _shot_gap = _shot_turn = 0.0
    _credit_said = _offset_said = False
    _offset_due = _clock + 1.0
    _body_hits = 0
    _body_damage = 0.0
    _body_hit_said_at = -100.0
    _notified_at.clear()
    _player_hits = 0
    _player_damage = 0.0
    _player_hit_said_at = -100.0
