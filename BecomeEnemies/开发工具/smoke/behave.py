"""Behaviour checks with fake objects: each Loader's native moves (real anim names and action event names from
the package dump) mapped to keys, the AI-event sequence each move fires, held loops, cooldowns, flight, key binds,
stances, settling, the MTP distance wrapper, and leftovers held only weakly."""
import runpy
import sys
import types
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name("run.py")))
import unrealsdk  # noqa: E402  (stand-in from run.py)

unrealsdk.make_struct = lambda _name, **kw: types.SimpleNamespace(**kw)
unrealsdk.find_class = lambda name: name

from become_enemies import attacks, body, camera  # noqa: E402


class O:
    def __init__(self, name, **kw):
        self.Name = name
        self.__dict__.update(kw)


# (动作类, 事件名, 数据)。动画攻击的数据是动画名；循环攻击是 (起手, 循环, 收手, 次数)
AIDEFS = {
    "GUN": [("Action_AnimAttack", "AISeqOp_Action_19", "Anim_LoaderShared_Torso_Melee_L"),
            ("Action_AnimAttack", "AISeqOp_Action_5", "Anim_LoaderShared_Grenade"),
            ("Action_AnimAttack", "AISeqOp_Action_23", "Anim_LoaderShared_Torso_Grenade"),
            ("Action_AnimAttack", "AISeqOp_Action_8", "Anim_LoaderShared_EyeBlast"),
            ("Action_AnimAttack", "AISeqOp_Action_4", "Anim_LoaderShared_Melee_L"),
            ("Action_AnimAttack", "AISeqOp_Action_18", "Anim_LoaderShared_Melee_R"),
            ("Action_AnimAttack", "AISeqOp_Action_20", "Anim_LoaderShared_Torso_Melee_R"),
            ("Action_GenericAttack", "AISeqOp_Action_24", None)],
    "BUL": [("Action_AnimAttack", "AISeqOp_Action_132", "Anim_LoaderShared_Melee_L"),
            ("Action_AnimAttack", "AISeqOp_Action_8", "Anim_LoaderShared_EyeBlast"),
            ("Action_ChargeTarget", "AISeqOp_Action_0", None),
            ("Action_GenericAttack", "AISeqOp_Action_3", None)],
    "EXP": [("Action_AnimAttack", "AISeqOp_Action_3", "Anim_LoaderEXP_Explode"),
            ("Action_AnimAttack", "AISeqOp_Action_7", "Anim_LoaderEXP_Explode"),
            ("Action_LeapAtTarget", "AISeqOp_Action_24", None),
            ("Action_PlayCustomAnimation", "AISeqOp_Action_10", "AnimMotion_LoaderEXP_SelfDestructLegsGone"),
            ("Action_PlayCustomAnimation", "AISeqOp_Action_6", "Anim_LoaderEXP_SelfDestructLegs")],
    "PWR": [("Action_AnimAttack", "AISeqOp_Action_94", "Anim_LoaderShared_Melee_L"),
            ("Action_AnimAttack", "AISeqOp_Action_105", "Anim_LoaderShared_Melee_R"),
            ("Action_AnimAttack", "AISeqOp_Action_1", "Anim_LoaderShared_EyeBlast"),
            ("Action_GenericAttack", "AISeqOp_Action_0", None)],
    "WAR": [("Action_AnimAttack", "AISeqOp_Action_4", "AnimRandom_LoaderShared_Stomp"),
            ("Action_AnimAttack", "AISeqOp_Action_8", "Anim_LoaderShared_EyeBlast"),
            ("Action_AttackLoop", "AISeqOp_Action_6",
             ("Anim_LoaderWAR_ArmGun_Start", "Anim_LoaderWAR_ArmGun_Loop", "Anim_LoaderWAR_ArmGun_Stop", 15))],
    "HOT": [("Action_AnimAttack", "AISeqOp_Action_4", "Anim_LoaderShared_Melee_L"),
            ("Action_AnimAttack", "AISeqOp_Action_2", "Anim_LoaderShared_MeleeAxe_L"),
            ("Action_AnimAttack", "AISeqOp_Action_23", "Anim_LoaderHot_Torso_Grenade"),
            ("Action_AnimAttack", "AISeqOp_Action_5", "Anim_LoaderHot_Grenade"),
            ("Action_AnimAttack", "AISeqOp_Action_8", "Anim_LoaderShared_EyeBlast"),
            ("Action_AttackLoop", "AISeqOp_Action_6", (None, "Anim_HotLoader_Flamethrower", None, 99999))],
    "ION": [("Action_AnimAttack", "AISeqOp_Action_4", "Anim_LoaderShared_Melee_L"),
            ("Action_AnimAttack", "AISeqOp_Action_1", "Anim_LoaderShared_EyeBlastCrouched"),
            ("Action_AnimAttack", "AISeqOp_Action_5", "Anim_LoaderShared_EyeBlastCrouched"),
            ("Action_AnimAttack", "AISeqOp_Action_9", "Anim_LoaderShared_ArmShot"),
            ("Action_AttackLoop", "AISeqOp_Action_0",
             ("Anim_LoaderION_Start", "Anim_LoaderION_Loop", "Anim_LoaderION_Stop", 20))],
    "JET": [("Action_AnimAttack", "AISeqOp_Action_7", "Anim_LoaderShared_Melee_L"),
            ("Action_AnimAttack", "AISeqOp_Action_23", "Anim_LoaderJet_Grenade"),
            ("Action_AnimAttack", "AISeqOp_Action_8", "Anim_LoaderShared_EyeBlast"),
            ("Action_AttackLoop", "AISeqOp_Action_3",
             ("Anim_JETLoader_BackPod_Start", "Anim_JETLoader_BackPod_Loop", "Anim_JETLoader_BackPod_Stop", 3)),
            ("Action_SetFlight", "AISeqOp_Action_29", "Anim_LoaderJET_TakeOff"),
            ("Action_SetFlight", "AISeqOp_Action_22", "Anim_LoaderJET_Land"),
            ("Action_SwoopAttack", "AISeqOp_Action_4", None)],
}

played = []
events = []


class SMC:
    def __init__(self):
        self.current = None

    def Play(self, smd):
        played.append(smd.Name)
        self.current = smd
        return 0.0

    def GetCurrent(self):
        return self.current

    def IsPlaying(self, smd):
        return self.current is smd

    def IsPlayingAny(self):
        return self.current is not None

    def Stop(self, OldSMD=None, bInterrupted=False):
        played.append(f"stop:{OldSMD.Name}")
        self.current = None

    def StopAny(self, bInterrupted=False):
        self.current = None


smds = {}


def smd(name):
    if name is None:
        return None
    return smds.setdefault(name, O(name))


def V(x=0.0, y=0.0, z=0.0):
    return types.SimpleNamespace(X=x, Y=y, Z=z)


def make_body(kind, weapon):
    ai = O(f"AIDef_Loader{kind}")
    objs = {}
    for cls, ev, data in AIDEFS[kind]:
        a = O(cls, Outer=ai, BehaviorName=ev, Class=O(cls))
        if cls in ("Action_AnimAttack", "Action_FlyAnimAttack"):
            a.AttackAnim = smd(data)
        elif cls == "Action_AttackLoop":
            s, l, e, n = data
            a.StartSMD, a.LoopSMD, a.StopSMD = smd(s), smd(l), smd(e)
            a.LoopCount = O("range", MinVal=float(n), MaxVal=float(n))
        elif cls == "Action_SetFlight":
            a.Anim = smd(data)
        elif cls == "Action_PlayCustomAnimation":
            a.SpecialMove = smd(data)
        elif cls == "Action_ChargeTarget":
            a.ChargeStart, a.ChargeStrike, a.ChargeStop, a.ChargeHitWall = (
                smd("Charge_Start"), smd("Charge_strike"), smd("Charge_End"), smd("Charge_HitWall"))
            a.StrikeDistance, a.MissDistance = 300.0, 500.0
        elif cls == "Action_LeapAtTarget":
            a.LaunchAnimation, a.InAirAttackIdleAnimation, a.LandAnimation = (
                smd("Anim_LoaderEXP_AttackLeap_Launch"), smd("Anim_LoaderEXP_AttackLeap_Idle"),
                smd("Anim_LoaderEXP_AttackLeap_Land"))
            a.Options = "opts"
        objs.setdefault(cls, []).append(a)
    unrealsdk.find_all = lambda cls, exact=True: iter(objs.get(cls, []))
    b = O(f"WillowAIPawn_{kind}", Class=O("WillowAIPawn"), AIClass=O("AIClass", AIDef=ai),
          SMComponent=SMC(), Weapon=weapon, Location=V(), Rotation=O("r", Pitch=0, Yaw=0, Roll=0),
          Velocity=V(), Physics=1, AirSpeed=300.0, bDeleteMe=False, Controller=None,
          CylinderComponent=O("cyl", CollisionRadius=60.0, CollisionHeight=80.0),
          WorldInfo=O("wi", PawnList=None))
    b.SetPhysics = lambda p: setattr(b, "Physics", p)
    b.Trace = lambda *a: (None,)
    b.StartLeapAtActor = lambda Target, Options: (setattr(b, "Physics", 2), 1.0)[-1]
    b.Spawn = lambda **kw: O("dummy", bDeleteMe=False, Location=kw["SpawnLocation"], SetLocation=lambda v: True,
                             Destroy=lambda: None)
    return b


fails = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


clock = [0.0]
NO = (False, False)


def frame(b, sec=0.1, moving=False, **keys):
    """往前走一帧。keys: 用途=1 表示刚按下，用途=2 表示按住。"""
    clock[0] += sec
    k = {r: NO for r in ("fire", "alt", "grenade", "skill", "crouch", "jump", "melee")}
    for r, v in keys.items():
        k[r] = (True, v == 1)
    attacks.update(b, clock[0], k, moving, b.Weapon is not None, (1000.0, 0.0, 0.0), None)


def run_out(b, sec=6.0, **keys):
    t = 0.0
    while attacks.busy(clock[0]) and t < sec:
        frame(b, **keys)
        t += 0.1


attacks._attach = lambda b: None
attacks._ensure_ai = lambda b: None
attacks._track_target = lambda b: None
attacks._event = lambda b, name, out: events.append((name, out))


def fresh(kind, weapon=None):
    attacks.reset()
    attacks._cool.clear()
    played.clear()
    events.clear()
    return make_body(kind, weapon)


# --- 每种装载机的按键分配 ---
for kind in AIDEFS:
    b = fresh(kind, "gun" if kind in ("GUN", "BUL", "HOT", "ION", "JET") else None)
    attacks.kit_for(b)

b = fresh("GUN", "gun")
kit = attacks.kit_for(b)
check(kit.left(True) is None, "GUN 左键开枪（不放招式）")
check(kit.right(True).key == "Anim_LoaderShared_EyeBlast", "GUN 右键=眼部激光（固定，不再轮流）")
check(kit.grenade.key == "Anim_LoaderShared_Grenade" and len(kit.grenade.variants) == 2, "GUN 的 G=手雷（整身和上半身两个版本）")
check(sorted(m.key for m in kit.melee) == ["Anim_LoaderShared_Melee_L", "Anim_LoaderShared_Melee_R"], "GUN 的 V=左右拳")
check(kit.skill is None, "GUN 的 F 留空（有枪，通用攻击就是开枪）")

frame(b, melee=1)
first = played[0]
check(first in ("Anim_LoaderShared_Melee_L", "Anim_LoaderShared_Melee_R"), "站着按 V 放整身近战")
check(attacks.rooted(clock[0]), "整身近战期间不推身体")
run_out(b)
ev = "AISeqOp_Action_4" if first.endswith("_L") else "AISeqOp_Action_18"
check(events == [(ev, 0), (ev, 2), (ev, 1)], "近战按 AI 原样触发 开始→出招→结束 三个事件输出")
played.clear()
events.clear()
frame(b, moving=True, melee=1)
check(played and played[0].startswith("Anim_LoaderShared_Torso_Melee"), "移动中按 V 放上半身近战，且左右轮流")
check(events[0][0] in ("AISeqOp_Action_19", "AISeqOp_Action_20"), "上半身版本用它自己动作的事件")
check(not attacks.rooted(clock[0]), "上半身近战不挡移动")
run_out(b)
played.clear()
frame(b, moving=True, grenade=1)
check(played == ["Anim_LoaderShared_Torso_Grenade"], "移动中按 G 扔上半身手雷")
run_out(b)
played.clear()
frame(b, alt=2)
check(played == ["Anim_LoaderShared_EyeBlast"], "右键放眼部激光")
run_out(b, alt=2)
frame(b, skill=1)
check(not attacks.busy(clock[0]), "GUN 按 F 不出招")

b = fresh("EXP")
kit = attacks.kit_for(b)
check(kit.left(False).key == "Anim_LoaderEXP_Explode" and kit.leap is not None and not kit.melee, "EXP：左键自爆，空格飞扑，没有近战")
check(kit.arm.key == "Anim_LoaderEXP_SelfDestructLegs" and kit.arm_crawl.key == "AnimMotion_LoaderEXP_SelfDestructLegsGone",
      "EXP 扫出自爆预热（站立版和断腿爬行版）")
frame(b, fire=1)
check(played == ["Anim_LoaderEXP_SelfDestructLegs"] and not attacks.suicide_pending(), "第一次左键先放自爆预热，还不算自爆")
for _ in range(10):
    frame(b, fire=2)
run_out(b, fire=2)
check(events == [("AISeqOp_Action_6", 0), ("AISeqOp_Action_6", 1)], "预热按原生触发 开始→结束（这个动作没有出招输出）")
check(played == ["Anim_LoaderEXP_SelfDestructLegs"], "预热完一直按住左键不会自己引爆")
frame(b)
frame(b, fire=1)
check(played[-1] == "Anim_LoaderEXP_Explode" and attacks.suicide_pending(), "预热后再按左键引爆，之后的死亡按原生处理")
attacks.release(b)
b = fresh("EXP")
b.CurrentStance = O("Crawling_L")
frame(b, fire=1)
check(played == ["AnimMotion_LoaderEXP_SelfDestructLegsGone"], "断腿爬行时预热用爬行版")
attacks.release(b)
frame(b, fire=1)
check(played[-1] == "AnimMotion_LoaderEXP_SelfDestructLegsGone", "预热被打断（变回玩家/倒地）不算预热完成")
attacks.release(b)
b = fresh("EXP")
frame(b, jump=1)
run_out(b, sec=12.0)
check(played[:3] == ["Anim_LoaderEXP_AttackLeap_Launch", "Anim_LoaderEXP_AttackLeap_Idle", "Anim_LoaderEXP_AttackLeap_Land"],
      "空格飞扑：起跳→空中→落地（落地动画自带自爆）")

b = fresh("WAR")
kit = attacks.kit_for(b)
check(kit.left(False) is kit.armgun and kit.right(False).key == "Anim_LoaderShared_EyeBlast", "WAR：左键臂炮，右键眼部激光")
check(kit.melee[0].key == "AnimRandom_LoaderShared_Stomp", "WAR 的 V=跺脚")
frame(b, fire=1)
for _ in range(80):
    frame(b, fire=2)
frame(b)
run_out(b)
check(played[0] == "Anim_LoaderWAR_ArmGun_Start" and played.count("Anim_LoaderWAR_ArmGun_Loop") >= 2, "按住左键：先起手再循环")
check(played[-2:] == ["stop:Anim_LoaderWAR_ArmGun_Loop", "Anim_LoaderWAR_ArmGun_Stop"], "松开左键：停循环、放收手")
outs = [o for _, o in events]
check(outs[:3] == [0, 3, 2] and 4 in outs and outs[-2:] == [5, 1], "臂炮触发 开始→起手→出招→循环…→收手→结束")

b = fresh("HOT", "gun")
kit = attacks.kit_for(b)
check(kit.skill is not None and kit.skill.key == "Anim_HotLoader_Flamethrower" and kit.skill.hold, "HOT 的 F=喷火（按住）")
frame(b, skill=1)
for _ in range(5):
    frame(b, skill=2)
frame(b)
run_out(b)
check("Anim_HotLoader_Flamethrower" in played and "stop:Anim_HotLoader_Flamethrower" in played, "按住 F 喷火，松开停下")
played.clear()
frame(b, skill=1)
check(not played and not attacks.busy(clock[0]), "喷火之后进入冷却，马上再按 F 不出招")
clock[0] += attacks.COOLDOWN["flame"]
frame(b, skill=1)
check(played == ["Anim_HotLoader_Flamethrower"], "冷却结束后可以再喷")
attacks.release(b)
check(not attacks.busy(clock[0]) and played[-1] == "stop:Anim_HotLoader_Flamethrower", "变回玩家时正在喷的火会停下")

b = fresh("ION", "gun")
kit = attacks.kit_for(b)
check(kit.right(True).key == "Anim_LoaderShared_ArmShot", "ION 右键=手臂射击")
check(kit.crouch.key == "Anim_LoaderShared_EyeBlastCrouched", "ION 的 C=蹲下眼部激光")
check(kit.skill.loops == 20 and not kit.skill.hold, "ION 的 F=离子循环，原生 20 次")
frame(b, skill=1)
for _ in range(10):
    frame(b)
frame(b, skill=1)
run_out(b)
check(played[-1] == "Anim_LoaderION_Stop", "离子循环中再按 F 提前收招")

b = fresh("JET", "gun")
kit = attacks.kit_for(b)
check(kit.takeoff is not None and kit.land is not None and kit.swoop is not None, "JET：起飞、降落、俯冲都认出来了")
frame(b, jump=1)
run_out(b)
check(attacks.flying() and b.Physics == attacks.PHYS_FLYING and ("AISeqOp_Action_29", 2) in events, "空格起飞：触发设物理输出，身体切到飞行")
events.clear()
frame(b, melee=1)
run_out(b)
check([o for n, o in events if n == "AISeqOp_Action_4"] == [0, 2, 3, 1], "飞行中按 V 俯冲：开始→出招（火箭）→转身→结束")
frame(b, jump=1)
run_out(b)
check(not attacks.flying() and ("AISeqOp_Action_22", 2) in events, "再按空格降落")

b = fresh("PWR")
kit = attacks.kit_for(b)
check(kit.skill is not None and kit.skill.kind == "spin" and kit.left(False).key == "Anim_LoaderShared_EyeBlast"
      and kit.right(False) is None, "PWR：F 旋转，左键眼部激光，右键留空")
frame(b, skill=1)
run_out(b, sec=8.0)
check(events == [("AISeqOp_Action_0", 0), ("AISeqOp_Action_0", 1)], "旋转按 AI 原样触发开始和结束（旋转标记、叉臂动画都在事件里）")

b = fresh("BUL", "gun")
kit = attacks.kit_for(b)
check(kit.skill is not None and kit.skill.kind == "charge", "BUL 的 F=冲锋")
frame(b, skill=1)
run_out(b, sec=10.0)
check(played[0] == "Charge_Start" and played[1] == "Charge_End" and [o for _, o in events] == [0, 2, 5, 1],
      "冲锋没撞到人：起步→落空收步，事件 开始→冲锋→落空→结束")
a = kit.skill.action()
a.Range = O("range", MinVal=900.0)
a.Limits = [O("lim", Range=O("range", MinVal=320.0, MaxVal=1536.0)), O("los")]
check(attacks._charge_range(a) == (900.0, 1536.0), "冲锋距离照原版：最近 900，射程限制最远 1536")
b = fresh("BUL", "gun")
frame(b, skill=1)
t_start = clock[0]
for _ in range(8):
    frame(b)
check(attacks.busy(clock[0]) and "Charge_End" not in played, "冲锋不再 3 秒就被掐断（没撞到东西时一直冲）")
frame(b, skill=1)
frame(b)
check(played[-1] == "Charge_End" and clock[0] - t_start < 1.5, "冲锋中再按 F 提前收步")
run_out(b)

# --- 放不出来时换别的方式 ---
class DeafSMC(SMC):
    def Play(self, smd):
        return 0.0


b = fresh("PWR")
attacks._method = None
attacks._unplayable.clear()
b.SMComponent = DeafSMC()
b.ServerSpecialMove_Play = lambda **kw: (played.append("server:" + kw["NewSMD"].Name), setattr(b.SMComponent, "current", kw["NewSMD"]), 0.0)[-1]
frame(b, fire=1)
check(played == ["server:Anim_LoaderShared_EyeBlast"] and attacks._method == "ServerSpecialMove_Play", "Play 放不出来时改用 ServerSpecialMove_Play，并记住")
attacks.release(b)

b = fresh("PWR")
attacks._method = None
attacks._unplayable.clear()
b.SMComponent = DeafSMC()
b.ServerSpecialMove_Play = lambda **kw: 0.0
frame(b, fire=1)
check("Anim_LoaderShared_EyeBlast" in attacks._unplayable, "哪种方式都放不出来的动作记下来，不再反复试")
attacks._unplayable.clear()
attacks._method = None
attacks.reset()

# --- 键位 ---
from become_enemies import control  # noqa: E402


class Bind:
    def __init__(self, n, c):
        self.Name, self.Command = n, c


pressed = set()
pc = types.SimpleNamespace(PlayerInput=types.SimpleNamespace(
    Bindings=[Bind("GBA_MoveForward", "Axis aBaseY Speed=1.0"), Bind("W", "GBA_MoveForward"),
              Bind("GBA_Melee", "Melee"), Bind("F", "GBA_Melee"), Bind("Q", "GBA_UseActionSkill"),
              Bind("LeftShift", "GBA_Sprint"), Bind("SpaceBar", "GBA_Jump")],
    PressedKeys=pressed))
control._binds = control._find_binds(pc)
check(control._binds["melee"] == {"F"} and control._binds["skill"] == {"Q"}, "按玩家自己的键位找近战键、技能键（这里改成了 F、Q）")
check(control._binds["sprint"] == {"LeftShift"} and control._binds["jump"] == {"SpaceBar"}, "冲刺、跳跃键也按玩家键位")
pressed.add("F")
check(control.melee_pressed(pc), "按下近战键算一次")
check(not control.melee_pressed(pc), "按住不放不重复出招")
pressed.discard("F")
control.melee_pressed(pc)
pressed.add("F")
check(control.melee_pressed(pc), "松开再按又算一次")
control._binds = {}
pressed.clear()
control._down.clear()
pressed.add("V")
check(control.melee_pressed(pc), "读不到键位时默认 V")
pressed.clear()
pressed.add("G")
check(control.key_state(pc, "grenade") == (True, True), "读不到键位时手雷默认 G")
pressed.clear()
control._down.clear()

# --- 战斗姿态 ---
shared = O("BodyClass_LoaderShared", RunStance=O("RunStance0"), AnimationParentBody=None)
gun = O("BodyClass_LoaderGUN", RunStance=None, AnimationParentBody=shared)
check(control._run_stance(O("b", BodyClass=gun)) is shared.RunStance, "持枪装载机顺着动画父体型找到战斗姿态")

# --- 瞄准姿态：复制品，不改原版 ---
from become_enemies import util  # noqa: E402

control.WeakPointer = lambda o: (lambda: o)
patrol = O("PatrolStance0", MovementStyle=1, Turns="TurnDef_Patrol", bCanUseTurns=True, bCanUseAimOffsets=False, RotationScale=0.1, SpeedScale=0.2)
run = O("RunStance0", MovementStyle=0, Turns=None, bCanUseTurns=True, bCanUseAimOffsets=True, RotationScale=1.0, SpeedScale=1.0,
        _path_name=lambda: "GD_Loadershared.Character.BodyClass_LoaderShared:RunStance0")
shared = O("BodyClass_LoaderShared", RunStance=run, PatrolStance=patrol, AnimationParentBody=None)
gun = O("BodyClass_LoaderGUN", RunStance=None, PatrolStance=None, AnimationParentBody=shared)
fb = O("b", BodyClass=gun, CurrentStance=patrol, Class=O("WillowAIPawn"), Rotation=O("r", Yaw=0), GroundSpeed=250.0)
fb.SetStance = lambda st: setattr(fb, "CurrentStance", st)
control._reset_for(fb)
check(control.native_speed(fb) == 50.0, "巡逻姿态下原生速度 = 基础速度 × 0.2")
control._combat_stance(fb)
st = fb.CurrentStance
check(st is run and run.MovementStyle == 1 and run.Turns == "TurnDef_Patrol" and run.bCanUseAimOffsets,
      "用身体自己的战斗姿态（动画树认得），移动转身临时照巡逻姿态")
check(control.native_speed(fb) == 250.0, "战斗姿态下按原生速度走")
control.restore_stances()
check(run.MovementStyle == 0 and run.Turns is None and patrol.bCanUseAimOffsets is False, "变回玩家时战斗姿态还原")
control._combat_stance(fb)
control._stance_at = -100.0
control._combat_stance(fb)
check(len(control._patched) == 1, "同一种姿态只记一次原值")

control._want_yaw = 16384
fb.Rotation.Yaw = 0
control._check_facing(fb)
control._clock += 0.5
control._check_facing(fb)
check(fb.CurrentStance is st, "朝向偏了一下不急着退")
control._clock += 0.6
control._check_facing(fb)
check(fb.CurrentStance is patrol and control._stance_given_up, "朝向持续写不进去就退回巡逻姿态")
check(run.MovementStyle == 0 and not control._patched, "退回巡逻姿态时也还原战斗姿态")
control._stance_at = -100.0
control._combat_stance(fb)
check(fb.CurrentStance is patrol, "退回后不再切回瞄准姿态")

# --- 站稳了再生成身体；掉下去拉回 ---
pl = O("player", Physics=0, Base=None)
pl.SetPhysics = lambda p: setattr(pl, "Physics", p)
body._wait_since = None
body._clock = 100.0
check(not body.settled(pl), "刚复活还在半空，不生成")
for _ in range(31):
    body._clock += 0.1
    body.settled(pl)
check(pl.Physics == body.PHYS_FALLING, "停在半空 3 秒，放他落地")
pl.Physics, pl.Base = body.PHYS_WALKING, "floor"
body._clock += 0.1
check(not body.settled(pl), "刚落地还不生成")
for _ in range(9):
    body._clock += 0.1
    ok = body.settled(pl)
body._clock += 0.15
check(body.settled(pl), "站稳 1 秒后生成")

stuck = O("player", Physics=0, Base=None)
stuck.SetPhysics = lambda p: None
from become_enemies.util import set_physics  # noqa: E402

set_physics(stuck, body.PHYS_FALLING)
check(stuck.Physics == body.PHYS_FALLING, "SetPhysics 不生效时直接写物理")

body.session = body.Session("r", "l")
body.session.saved = {"bCollideWorld": True, "bCollideActors": True, "bBlockActors": True}
ghost = O("player", bCollideWorld=False, col=None)
ghost.SetCollision = lambda bNewColActors, bNewBlockActors: setattr(ghost, "col", (bNewColActors, bNewBlockActors))
body.solid_player(ghost)
check(ghost.bCollideWorld is True and ghost.col == (True, True), "复活后恢复玩家碰撞，不会穿过地面掉出地图")
body.session = None

# --- 原生加速 ---
check(control._approach(0.0, 250.0, 100.0) == 100.0 and control._approach(200.0, 250.0, 100.0) == 250.0, "按加速度逐步到原生速度")

# --- 资源库登记 ---
from become_enemies import relics  # noqa: E402


class Entry:
    def __init__(self, names=None):
        self.PathComponentNames = tuple(names or ["None"] * 6)


class Paths(list):
    def emplace_struct(self):
        self.append(Entry())


def P(path, name, cls="X"):
    return O(name, _path_name=lambda p=path: p, Class=O(cls))


pkg = O("GD_Artifacts")
sub = O("PackageAssetSublibrary_54", Outer=pkg, _path_name=lambda: "GD_Artifacts.PackageAssetSublibrary_54",
        AssetPaths=Paths([Entry(["None"] * 4 + ["A_Item", "A_Vitality"]), Entry(["None"] * 4 + ["A_Item_Unique", "A_VaultHunter"])]),
        Assets=["A_Item.A_Vitality", "A_Item_Unique.A_VaultHunter"])
other = O("PackageAssetSublibrary_55", Outer=pkg, AssetPaths=Paths([Entry(["None"] * 4 + ["A_Item", "A_Def"])]), Assets=[])
unrealsdk.find_all = lambda cls, exact=True: iter([other, sub]) if cls == "PackageAssetSublibrary" else iter([])
tmpl = P("GD_Artifacts.A_Item_Unique.A_VaultHunter", "A_VaultHunter")
mine = P("GD_Artifacts.A_Item_Unique.BE_Relic_abc", "BE_Relic_abc")
relics.register_asset(mine, tmpl)
check(list(sub.AssetPaths[-1].PathComponentNames) == ["None"] * 4 + ["A_Item_Unique", "BE_Relic_abc"], "复制的圣物登记进模板所在的子表末尾")
check(sub.Assets[-1] == "A_Item_Unique.BE_Relic_abc", "子表的名字列表同步加一项")
check(len(other.AssetPaths) == 1, "不碰别的子表")
relics.register_asset(mine, tmpl)
check(len(sub.AssetPaths) == 3, "重复登记不会加两次")

# --- 镜头距离 ---
inner = types.SimpleNamespace(distance=100.0, height=50.0)
core = types.SimpleNamespace(options=inner)
sys.modules[camera.MTP_MODULE] = types.SimpleNamespace(core=core)
camera.distance_option.value = 160
camera._wrap_mtp(True)
check(abs(core.options.distance - 160.0) < 1e-6 and core.options.height == 50.0, "变身时 MTP 镜头距离 ×160%")
check(getattr(core.options, "missing", "dflt") == "dflt", "MTP 读不存在的选项时仍拿默认值")
camera._wrap_mtp(True)
check(abs(core.options.distance - 160.0) < 1e-6, "重复套不会叠乘")
camera._wrap_mtp(False)
check(core.options is inner, "退出变身时放回 MTP 原选项")
check(camera.distance_option.identifier == "BodyCameraDistance" and camera.height_option.value == 60, "新选项名，默认更远更高")

# --- 残留的旧身体只弱引用 ---
class Gone:
    def __call__(self):
        return None


body._leftovers[:] = [Gone()]
body._clock = 10.0
body._sweep_at = 0.0
body._sweep_leftovers()
check(body._leftovers == [], "游戏释放后的残留身体直接丢掉，不再读它")
body._leftovers[:] = [Gone()]
body.forget_leftovers()
check(body._leftovers == [], "换地图时清空残留列表")

# --- 招式说明 ---
control._binds = {}
body.session = body.Session("r", "GD_Population_Loader.Balance.PawnBalance_LoaderEXP")
title, msg = attacks.help_text(fresh("EXP"))
print(title + "\n" + msg)
check(title.startswith("EXP 装载机") and "左键：第一次按" in msg and "空格：" in msg, "EXP 的说明：名字对、左键先预热再引爆、空格飞扑")
check("这台装载机原生没有的招" in msg and "V" in msg, "EXP 的说明列出原生没有的招")
body.session = body.Session("r", "GD_Population_Loader.Balance.PawnBalance_LoaderJET")
title, msg = attacks.help_text(fresh("JET", "gun"))
print(title + "\n" + msg)
check(title.startswith("JET 装载机") and "起飞 / 降落" in msg and "V（飞行中）" in msg, "JET 的说明：喷射装载机，有起降和飞行中俯冲")
check(attacks._loader_code(O("b")) == "JET", "PawnBalance 路径里的 Population 不会被认成 ION")
body.session = None

# --- 冲刺：原版没有，只有冲锋用冲刺姿态 ---
check("冲刺" not in attacks.help_text(fresh("GUN", "gun"))[1].replace("自杀冲刺", ""), "招式说明里没有冲刺键")
control._stance_given_up = False
sprint = O("SprintStance0", MovementStyle=0, Turns=None, bCanUseTurns=False, bCanUseAimOffsets=False, RotationScale=0.5,
           SpeedScale=2.0, _path_name=lambda: "GD_LoaderBUL.Character.BodyClass_LoaderBUL:SprintStance0")
shared.SprintStance = sprint
fb.CurrentStance = run
control._combat_stance(fb, force=True)
check(fb.CurrentStance is run, "平时用战斗姿态，按冲刺键也不换")
control._sprint_key(True)
control._combat_stance(fb, force=True)
check(fb.CurrentStance is run, "冲刺键不做事")
control.hold_stance(fb, control.sprint_stance(fb))
check(fb.CurrentStance is sprint and control.native_speed(fb) == 500.0, "冲锋期间换成体型自己的冲刺姿态（动画树里是 Charge_Loop），按它的原生速度")
control.hold_stance(fb, None)
check(fb.CurrentStance is run, "冲锋结束回到战斗姿态")
suicide = O("Stance_Suicide_Sprint", SpeedScale=2.5)
fb.CurrentStance = suicide
control._combat_stance(fb, force=True)
check(fb.CurrentStance is suicide, "自爆装载机预热后原版切到的自杀冲刺不去改")
control.restore_stances()

# --- 自爆后玩家直接死 ---
from become_enemies import downed  # noqa: E402

body.session = s = body.Session("r", "l")
s.saved = {"bCollideWorld": True, "bCollideActors": True, "bBlockActors": True}
deaths = []
pp = O("player", bCollideWorld=False, Physics=0, Health=100.0, InjuredState=0, InjuredDeadState=0,
       bAwaitingRespawn=False, bIsAwaitingRespawn=False, bAwaitingRespawnZoomInToPlayer=True,
       bDeleteMe=False, bCanBeDamaged=False, bHidden=True, Weapon=None)
pp.SetCollision = lambda bNewColActors, bNewBlockActors: None
pp.SetPhysics = lambda p: setattr(pp, "Physics", p)
pp.SetHidden = lambda h: setattr(pp, "bHidden", h)
pp.GetStateName = lambda: "PlayerWalking"
pp.CausePlayerDeath = lambda bFellIntoPlayerKillVolume: deaths.append("pawn")
fpc = O("pc", GetStateName=lambda: "PlayerWalking")
fpc.CausePlayerDeath = lambda bInstaKill: deaths.append("pc")
attacks_release = control.release
control.release = lambda b: None
real_mono = downed.time.monotonic
now = [1000.0]
downed.time.monotonic = lambda: now[0]
downed.on_body_suicide(s, None)
check(downed.tick(fpc, pp, s) and not deaths and not s.killing, "爆炸刚开始玩家还不死，也还不受伤（不会被自己炸进为生存而战）")
now[0] += downed.KILL_DELAY
downed.tick(fpc, pp, s)
check(deaths == ["pawn"] and pp.bCollideWorld is True and pp.bHidden and pp.Physics == 2 and s.killing,
      "爆炸后先把玩家恢复碰撞（仍藏着，不冒玩家尸体），再走玩家自己的直接死亡")
now[0] += downed.CHECK_AFTER
downed.tick(fpc, pp, s)
check(deaths == ["pawn", "pc"], "过一阵还没死就用控制器的即死补一刀")
respawned = []
body.respawn_body = lambda pc_, pawn_: (respawned.append(pawn_), setattr(s, "dead", False))
body.settled = lambda pawn_: True
pp.bIsAwaitingRespawn = True
fpc.bCinematicMode = True
for _ in range(30):
    now[0] += 0.1
    downed.tick(fpc, pp, s)
check(not respawned, "重生站复活还在进行（等复活、过场模式）时不生成身体")
pp.bIsAwaitingRespawn = False
fpc.bCinematicMode = False
fpc.PlayerCamera = O("cam", bEnableFading=True, FadeAmount=0.8)
for _ in range(5):
    now[0] += 0.1
    downed.tick(fpc, pp, s)
check(not respawned, "屏幕还在渐变时也不生成")
fpc.PlayerCamera.FadeAmount = 0.0
now[0] += 0.1
downed.tick(fpc, pp, s)
check(not respawned, "复活刚走完先等一秒")
for _ in range(11):
    now[0] += 0.1
    downed.tick(fpc, pp, s)
check(respawned == [pp], "复活流程走完一秒后才生成身体（复活完也不清的 ZoomIn 标记不算）")

# 为生存而战倒计时结束：身体照原生流程死，玩家仍藏着
killed = []
fbody = O("body", bDeleteMe=False, Health=1.0)
fbody.KilledBy = lambda who: killed.append(who)
body.session = s = body.Session("r", "l")
s.saved = {"bCollideWorld": True, "bCollideActors": True, "bBlockActors": True}
s.body.replace = lambda b: None
s.body = lambda: fbody
s.downed = True
pp.bHidden, pp.Physics, pp.InjuredDeadState = True, 0, 3
check(downed.tick(fpc, pp, s) and s.dead and killed == [None] and pp.bHidden, "倒计时结束身体跟着死，玩家本体不显示")
pp.InjuredDeadState = 0
downed.time.monotonic = real_mono
control.release = attacks_release
body.session = None

# --- 换地图没经过 PreClientTravel 也要退出 ---
body.session = s = body.Session("r", "l")
s.map = "pandorapark_p"
stops = []
real_stop, real_map = body.stop, body.current_map
body.stop = lambda pc_, why, **kw: (stops.append((why, kw)), setattr(body, "session", None))
body.current_map = lambda: "pandorapark_p"
check(not body._map_changed(), "同一张地图不算换地图")
body.current_map = lambda: "sanctuaryair_p"
body._swap_until = 1e9
if body._map_changed():
    body.on_travel()
check(stops == [("换地图", {"place": False, "first_person": False})] and body._swap_until < 0,
      "换了地图就按换地图退出，不把玩家挪到旧地图坐标，也不跳过站稳检查")
body.stop, body.current_map = real_stop, real_map
body.session = None

# --- 身体落到地面、掉出地图拉回 ---
body.session = s = body.Session("r", "l")
floor_z = [100.0]
ground = O("WorldInfo", Class=O("WorldInfo", _get_address=lambda: 77, _inherits=lambda c: False))
sb = O("body", Location=V(0.0, 0.0, 160.0), Velocity=V(), Physics=1,
       CylinderComponent=O("cyl", CollisionRadius=60.0, CollisionHeight=130.0))
sb.Trace = lambda hl, hn, end, start, actors, ext: (
    (ground, V(end.X, end.Y, floor_z[0])) if floor_z[0] is not None and end.Z <= floor_z[0] <= start.Z else (None, V()))
sb.SetLocation = lambda v: (setattr(sb, "Location", v), True)[-1]
player_at = O("player", Location=V(0.0, 0.0, 166.0), CylinderComponent=O("cyl", CollisionRadius=30.0, CollisionHeight=60.0))
body._snap_to_floor(sb, player_at)
check(sb.Location.Z == 100.0 + 130.0 + 2.0, "生成后按脚下地面重新放，装载机下半截不埋进地板")
floor_z[0] = None
sb.Location = V(0.0, 0.0, 160.0)
body._snap_to_floor(sb, player_at)
check(sb.Location.Z == 166.0 - 60.0 + 130.0 + 2.0, "探不到地面就按玩家脚底的高度放")
floor_z[0] = 100.0
body._snap_to_floor(sb, player_at)
# 游戏把玩家挪走（传送）时身体跟过去；暂存间里不变身
body._placed = (0.0, 0.0, 400.0)
floor_z[0] = 100.0
player_at.Location = V(5000.0, 0.0, 166.0)
body._follow_teleport(player_at, sb)
check((sb.Location.X, sb.Location.Z) == (5000.0, 232.0), "玩家被游戏挪到很远的地方，身体跟过去")
body._placed = (5000.0, 0.0, 400.0)
sb.Location = V(5100.0, 0.0, 232.0)
body._follow_teleport(player_at, sb)
check(sb.Location.X == 5100.0, "玩家还在身体顶上附近就不动身体")
hpc = O("pc", bIsInHolding=True)
body._holding_since = None
check(body.in_holding(hpc), "玩家在传送暂存间里")
hpc.bIsInHolding = False
check(not body.in_holding(hpc), "游戏放出来后就不算了")
body.session = None

# --- 删不掉的身体：关碰撞、挪走 ---
moved = {}
stuck_body = O("WillowAIPawn_9", Class=O("WillowAIPawn", _get_address=lambda: 9, _inherits=lambda c: c == "WillowAIPawn"),
               bDeleteMe=False, bNoDelete=False,
               Location=V(10.0, 20.0, 30.0), _path_name=lambda: "Map.WillowAIPawn_9")
stuck_body.Destroy = lambda: False
stuck_body.SetLocation = lambda v: (moved.setdefault("z", v.Z), True)[-1]
stuck_body.ShutDown = lambda: moved.setdefault("shutdown", True)
body._factory = O("factory", DestroyPopulationActor=lambda **kw: moved.setdefault("pop", kw["ActorToDestroy"]))
body._master = lambda: "master"
body._leftovers.clear()
body._remove(stuck_body)
body._remove(stuck_body)
check(moved.get("pop") is stuck_body, "Destroy 删不掉时让刷怪系统删")
check(moved.get("z") == 30.0 - body.BURY_DEPTH and moved.get("shutdown"), "还删不掉就挪到地图下面、停用，不会变成看不见的墙")
check(len(body._leftovers) == 1, "同一个残留身体只记一次")
body._leftovers.clear()

print("\nFAILS:", len(fails))
sys.exit(1 if fails else 0)
