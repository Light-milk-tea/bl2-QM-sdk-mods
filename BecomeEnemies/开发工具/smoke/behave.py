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


# (动作类, 事件名, 数据[, 额外属性])。动画攻击的数据是动画名；循环攻击是 (起手, 循环, 收手, 次数)
AIM = {"AimType": "AimType_AlignToTarget"}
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
            ("Action_SwoopAttack", "AISeqOp_Action_4", None, {"SwoopAttackDistances": [O("d", Distance=4000.0)]})],
    # 守卫装载机：两种持续眼部激光（AI 定义里是两个攻击循环）
    "Guard": [("Action_AnimAttack", "AISeqOp_Action_4", "Anim_LoaderShared_Melee_L"),
              ("Action_AnimAttack", "AISeqOp_Action_3", "Anim_LoaderShared_EyeBlast"),
              ("Action_AttackLoop", "AISeqOp_Action_6",
               ("Anim_LoaderShared_EyeLaser_Start", "Anim_LoaderShared_EyeLaser_Loop", "Anim_LoaderShared_EyeLaser_Stop", 1)),
              ("Action_AttackLoop", "AISeqOp_Action_8",
               ("Anim_LoaderShared_EyeLaser_Start", "AnimRandom_LoaderShared_EyeLaserSweep", "Anim_LoaderShared_EyeLaser_Stop", 1)),
              ("Action_GenericAttack", "AISeqOp_Action_26", None)],
    # 霸王猿（GD_PrimalBeast.Character.AIDef_PrimalBeast）
    "PrimalBeast": [("Action_AnimAttack", "AISeqOp_Action_8", "Anim_PrimalBeastShared_ThrowSpike"),
                    ("Action_AnimAttack", "AISeqOp_Action_13", "AnimRandom_PrimalBeastMelee"),
                    ("Action_AnimAttack", "AISeqOp_Action_5", "AnimRandom_PrimalBeast_Throw"),
                    ("Action_LeapAtTarget", "AISeqOp_Action_9", None)],
    # 掠夺者小兵（GD_MarauderGrunt.Character.AIDef_MarauderGrunt）：射击 / 冲锋两种模式
    "Marauder": [("Action_AnimAttack", "AISeqOp_Action_17", "Anim_MarauderShared_Throw", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_4", "AnimRandom_MarauderMelee", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_14", "AnimMotion_MarauderShared_ChargeThrow", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_7", "Anim_MarauderShared_Melee", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_6", "Anim_MarauderShared_Throw", AIM),
                 ("Action_GenericAttack", "AISeqOp_Action_0", None),
                 ("Action_PlayCustomAnimation", "AISeqOp_Action_2", "AnimMotion_MarauderShared_GunToCharge"),
                 ("Action_PlayCustomAnimation", "AISeqOp_Action_3", "AnimMotion_MarauderShared_ChargeToGun")],
    "MarauderIntro": [("Action_AnimAttack", "AISeqOp_Action_17", "Anim_MarauderShared_Throw", AIM),
                      ("Action_AnimAttack", "AISeqOp_Action_4", "AnimMotion_MarauderShared_ChargeMelee1", AIM),
                      ("Action_AnimAttack", "AISeqOp_Action_14", "AnimMotion_MarauderShared_ChargeThrow", AIM),
                      ("Action_AnimAttack", "AISeqOp_Action_7", "Anim_MarauderShared_Melee", AIM),
                      ("Action_GenericAttack", "AISeqOp_Action_0", None),
                      ("Action_PlayCustomAnimation", "AISeqOp_Action_2", "AnimMotion_MarauderShared_GunToCharge"),
                      ("Action_PlayCustomAnimation", "AISeqOp_Action_3", "AnimMotion_MarauderShared_ChargeToGun")],
    # 普通游牧者（GD_Nomad.Character.AIDef_Nomad）
    "BlackOps": [("Action_AnimAttack", "AISeqOp_Action_19", "Anim_EngineerShared_Melee", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_20", "Anim_BlackOps_Throw", AIM),
                 ("Action_GenericAttack", "AISeqOp_Action_21", None),
                 ("Action_CoverAttack", "AISeqOp_Action_18", None),
                 ("Action_Patrol", "AISeqOp_Action_41", None)],
    "Bloodwing": [("Action_AnimAttack", "AISeqOp_Action_2", "SpecialMove_GroundPeck"),
                  ("Action_AnimAttack", "AISeqOp_Action_0", "SpecialMove_GroundSpit", AIM),
                  ("Action_FlyAnimAttack", "AISeqOp_Action_18", "SpecialMove_BreatheFire", AIM),
                  ("Action_SetFlight", "AISeqOp_Action_9", "SpecialMove_GroundToFlight"),
                  ("Action_SetFlight", "AISeqOp_Action_11", "SpecialMove_FlightToGround"),
                  ("Action_SwoopAttack", "AISeqOp_Action_12", None),
                  ("Action_SwoopAttack", "AISeqOp_Action_7", None),
                  ("Action_Patrol", "AISeqOp_Action_41", None)],
    "Nomad": [("Action_AnimAttack", "AISeqOp_Action_6", "Anim_NomadShared_Melee", AIM),
              ("Action_AnimAttack", "AISeqOp_Action_0", "Anim_NomadShared_Throw", AIM),
              ("Action_ChargeTarget", "AISeqOp_Action_11", None),
              ("Action_GenericAttack", "AISeqOp_Action_5", None),
              ("Action_Patrol", "AISeqOp_Action_12", None)],
    # 持盾游牧者：挥手叫人，没有扔雷。SignalGrenade 不能占 G
    "NomadShield": [("Action_AnimAttack", "AISeqOp_Action_15", "Anim_NomadShield_SignalGrenade", AIM),
                    ("Action_AnimAttack", "AISeqOp_Action_4", "Anim_NomadShield_SignalCharge", AIM),
                    ("Action_AnimAttack", "AISeqOp_Action_14", "Anim_NomadShield_Melee2", AIM),
                    ("Action_GenericAttack", "AISeqOp_Action_7", None),
                    ("Action_Patrol", "AISeqOp_Action_2", None)],
    "MarauderMidget": [("Action_AnimAttack", "AISeqOp_Action_7", "Anim_MarauderShared_Melee", AIM),
                       ("Action_AnimAttack", "AISeqOp_Action_6", "Anim_MarauderShared_Throw", AIM),
                       ("Action_AnimAttack", "AISeqOp_Action_9", None),
                       ("Action_GenericAttack", "AISeqOp_Action_0", None)],
    "Psycho": [("Action_AnimAttack", "AISeqOp_Action_0", "Anim_PsychoShared_ThrowAxe", AIM),
               ("Action_AnimAttack", "AISeqOp_Action_36", "AnimMotion_InfectedVomit", AIM),
               ("Action_AnimAttack", "AISeqOp_Action_20", "AnimRandom_SlagMelee", AIM),
               ("Action_AnimAttack", "AISeqOp_Action_1", "AnimRandom_PsychoMelee"),
               ("Action_AnimAttack", "AISeqOp_Action_4", "AnimRandom_HeadButt"),
               ("Action_AnimAttack", "AISeqOp_Action_13", "Anim_PsychoShared_ThrowAxe", AIM)],
    "PsychoBurning": [("Action_AnimAttack", "AISeqOp_Action_3", "Anim_PsychoBurning_Burnzerker", AIM),
                      ("Action_AnimAttack", "AISeqOp_Action_0", "Anim_PsychoBurning_Burnzerker2", AIM),
                      ("Action_AnimAttack", "AISeqOp_Action_1", "AnimRandom_PsychoBurningMelee"),
                      ("Action_AnimAttack", "AISeqOp_Action_5", "AnimMotion_FireBreath"),
                      ("Action_AnimAttack", "AISeqOp_Action_2", "Anim_PsychoBurning_ThrowAxe", AIM)],
    "SuicidePsycho": [("Action_AnimAttack", "AISeqOp_Action_4", "Anim_SuicidePsycho_Grenade_ThoughtLock", AIM),
                      ("Action_AnimAttack", "AISeqOp_Action_3", "Anim_PsychoShared_Suicide"),
                      ("Action_AnimAttack", "AISeqOp_Action_0", "Anim_PsychoShared_ThrowGrenade", AIM)],
    "PsychoMidget": [("Action_AnimAttack", "AISeqOp_Action_5", "AnimRandom_PsychoMelee", AIM),
                     ("Action_AnimAttack", "AISeqOp_Action_1", "AnimRandom_PsychoMelee", AIM),
                     ("Action_AnimAttack", "AISeqOp_Action_0", "Anim_PsychoShared_ThrowAxe", AIM),
                     ("Action_PlayCustomAnimation", "AISeqOp_Action_6", "Anim_AttachedThrow")],
    # 拉克（GD_RakkShared.Character.AIDef_RakkDroneAI_Shared）：七种俯冲，只有 Action_10 咬人
    "Rakk": [("Action_SwoopAttack", ev, None, {"SwoopAttackDistances": [O("d", Distance=d) for d in ds]})
             for ev, ds in (("AISeqOp_Action_2", (3000.0,)), ("AISeqOp_Action_11", (450.0,)),
                            ("AISeqOp_Action_14", (450.0,)), ("AISeqOp_Action_7", (450.0,)),
                            ("AISeqOp_Action_9", (3000.0,)))]
            + [("Action_SwoopAttack", "AISeqOp_Action_10", None,
                {"SwoopAttackDistances": [O("d", Distance=500.0), O("d", Distance=3200.0)],
                 "BehaviorOutputs": ["Start", "Stop", "Attack", "Attack2", "Turn"], "SwoopCloseDistance": 256.0}),
               ("Action_SwoopAttack", "AISeqOp_Action_0", None, {"SwoopAttackDistances": [O("d", Distance=3000.0)]})],
    # 狂暴犬（Frost_Dynamic 里的 GD_Skag*.Character.AIDef_Skag*）
    "SkagAdult": [("Action_AnimAttack", "AISeqOp_Action_22", "AnimRandom_SkagPupMelee"),
                  ("Action_AnimAttack", "AISeqOp_Action_19", "AnimRandom_SkagTongue"),
                  ("Action_AnimAttack", "AISeqOp_Action_1", "Anim_Skag_RunTongue"),
                  ("Action_LeapAtTarget", "AISeqOp_Action_16", None,
                   {"LaunchAnimation": O("Anim_Skag_Leap_LaunchSpeed"), "Range": O("r", MinVal=384.0, MaxVal=800.0)}),
                  ("Action_LeapAtTarget", "AISeqOp_Action_0", None,
                   {"LaunchAnimation": O("Anim_Skag_Leap_Launch"), "Range": O("r", MinVal=384.0, MaxVal=800.0)}),
                  ("Action_PlayCustomAnimation", "AISeqOp_Action_2", "AnimRandom_SkagWaiting")],
    "SkagAlpha": [("Action_AnimAttack", "AISeqOp_Action_12", "AnimRandom_SkagClawMelee"),
                  ("Action_AnimAttack", "AISeqOp_Action_13", "Anim_Skag_Spit"),
                  ("Action_ChargeTarget", "AISeqOp_Action_34", None, AIM),
                  ("Action_PlayCustomAnimation", "AISeqOp_Action_24", "Anim_Skag_Roar")],
    "SkagBadassFire": [("Action_AnimAttack", "AISeqOp_Action_12", "AnimRandom_SkagBadassFire_Melee"),
                       ("Action_AnimAttack", "AISeqOp_Action_52", "Anim_SkagBadassFire_FireBall"),
                       ("Action_AnimAttack", "AISeqOp_Action_2", "AnimRandom_SkagBadassFireBreath"),
                       ("Action_PlayCustomAnimation", "AISeqOp_Action_50", "Anim_BadassFireSkag_SignalTransform")],
    "SkagBadassCorrosive": [("Action_AnimAttack", "AISeqOp_Action_12", "AnimRandom_SkagBadassCorrosive_Melee"),
                            ("Action_AnimAttack", "AISeqOp_Action_53", "Anim_SkagBadassCorrosive_Breath"),
                            ("Action_AnimAttack", "AISeqOp_Action_46", "Anim_SkagBadassFire_AcidSpit")],
    "SkagBarfer": [("Action_AnimAttack", "AISeqOp_Action_12", "AnimRandom_SkagClawMelee"),
                   ("Action_AnimAttack", "AISeqOp_Action_0", "Anim_SkagBarfer_Breath"),
                   ("Action_AnimAttack", "AISeqOp_Action_8", "Anim_SkagBarfer_Breath"),
                   ("Action_AnimAttack", "AISeqOp_Action_1", "Anim_SkagBarfer_Breath"),
                   ("Action_AnimAttack", "AISeqOp_Action_4", "Anim_SkagBarfer_UpChuck"),
                   ("Action_LeapAtTarget", "AISeqOp_Action_16", None, {"LaunchAnimation": O("Anim_Skag_Leap_Launch")})],
    "SkagPup": [("Action_AnimAttack", "AISeqOp_Action_3", "Anim_Skag_BiteRun"),
                ("Action_LeapAtTarget", "AISeqOp_Action_0", None, {"LaunchAnimation": O("Anim_Skag_Leap_Launch")})],
    # 蜘蛛蚁、巨人（IceCanyon_Combat 里的 AIDef_Spiderant* / AIDef_Goliath）
    "SpiderantSoldier": [("Action_AnimAttack", "AISeqOp_Action_10", "Anim_Spiderant_SpikeThrow2", AIM),
                         ("Action_AnimAttack", "AISeqOp_Action_9", "Anim_Spiderant_SpikeThrow2", AIM),
                         ("Action_AnimAttack", "AISeqOp_Action_3", "Anim_Spiderant_ChargeScream"),
                         ("Action_AnimAttack", "AISeqOp_Action_8", "AnimRandom_SpiderantShot"),
                         ("Action_AttackLoop", "AISeqOp_Action_7",
                          ("Anim_Spiderant_AbdomenShot_Start", "Anim_Spiderant_AbdomenShot_Loop", "Anim_Spiderant_AbdomenShot_End", 3)),
                         ("Action_AttackLoop", "AISeqOp_Action_5",
                          ("Anim_Spiderant_AbdomenShot_Start", "Anim_Spiderant_AbdomenShot_Loop", "Anim_Spiderant_AbdomenShot_End", 11)),
                         ("Action_AttackLoop", "AISeqOp_Action_14",
                          ("Anim_Spiderant_AbdomenShotM_Start", "Anim_Spiderant_AbdomenShotM_Loop", "Anim_Spiderant_AbdomenShotM_End", 11))],
    "SpiderantFire": [("Action_AnimAttack", "AISeqOp_Action_18", "AnimRandom_SpiderantClawFire"),
                      ("Action_AnimAttack", "AISeqOp_Action_10", "Anim_Spiderant_ClawFire1"),
                      ("Action_AnimAttack", "AISeqOp_Action_19", "Anim_Spiderant_Burrow_BombExit"),
                      ("Action_AnimAttack", "AISeqOp_Action_16", "Anim_Spiderant_Burrow_Bomb"),
                      ("Action_AnimAttack", "AISeqOp_Action_14", "AnimRandom_SpiderantFireShot"),
                      ("Action_AnimAttack", "AISeqOp_Action_17", "Anim_Spiderant_RadiusFire"),
                      ("Action_AnimAttack", "AISeqOp_Action_12", "Anim_Spiderant_ClawFireBoth"),
                      ("Action_AttackLoop", "AISeqOp_Action_20",
                       ("Anim_Spiderant_AbdomenShot_Start", "Anim_Spiderant_AbdomenShot_Loop", "Anim_Spiderant_AbdomenShot_End", 3)),
                      ("Action_AttackLoop", "AISeqOp_Action_4",
                       ("Anim_Spiderant_AbdomenShotFire_Start", "Anim_Spiderant_AbdomenShotFire_Loop",
                        "Anim_Spiderant_AbdomenShotFire_End", 10))],
    "SpiderantScorch": [("Action_AnimAttack", "AISeqOp_Action_22", "Anim_Spiderant_ClawFireBoth_Push", AIM),
                        ("Action_AnimAttack", "AISeqOp_Action_6", "Anim_Spiderant_RadiusFire"),
                        ("Action_AnimAttack", "AISeqOp_Action_9", "AnimRandom_SpiderantFireShot"),
                        ("Action_AttackLoop", "AISeqOp_Action_10",
                         ("Anim_Spiderant_AbdomenShotFire_Start", "Anim_Spiderant_AbdomenShotFire_Loop",
                          "Anim_Spiderant_AbdomenShotFire_End", 8)),
                        ("Action_ChargeTarget", "AISeqOp_Action_4", None),
                        ("Action_LeapAtTarget", "AISeqOp_Action_2", None,
                         {"LaunchAnimation": O("Anim_Spiderant_AttackLeapFire_Start"), "Range": O("r", MinVal=800.0, MaxVal=0.0)}),
                        ("Action_PlayCustomAnimation", "AISeqOp_Action_7", "Anim_Spiderant_RadiusFire")],
    "SpiderantSpiderling": [("Action_AnimAttack", "AISeqOp_Action_6", "Anim_Spiderant_Claw1"),
                            ("Action_AnimAttack", "AISeqOp_Action_14", None),
                            ("Action_AnimAttack", "AISeqOp_Action_2", "AnimRandom_SpiderantClaw")]
                           + [("Action_LeapAtTarget", ev, None, {"LaunchAnimation": O("Anim_Spiderant_AttackLeap_Start"),
                                                                 "Range": O("r", MinVal=lo, MaxVal=hi)})
                              for ev, lo, hi in (("AISeqOp_Action_4", 0.0, 960.0), ("AISeqOp_Action_9", 1280.0, 2048.0),
                                                 ("AISeqOp_Action_15", 768.0, 1280.0))],
    "Goliath": [("Action_AnimAttack", "AISeqOp_Action_20", "AnimRandom_GoliathShared_RageMelee", AIM),
                ("Action_AnimAttack", "AISeqOp_Action_5", "AnimRandom_GoliathShared_RageMelee", AIM),
                ("Action_AnimAttack", "AISeqOp_Action_9", "Anim_GoliathShared_RageRadius"),
                ("Action_AnimAttack", "AISeqOp_Action_0", "Anim_GoliathShared_MeleeClose1", AIM),
                ("Action_GenericAttack", "AISeqOp_Action_7", None),
                ("Action_GenericAttack", "AISeqOp_Action_8", None),
                ("Action_LeapAtTarget", "AISeqOp_Action_3", None, {"LaunchAnimation": O("Anim_LeapAttack_Launch")}),
                ("Action_LeapAtTarget", "AISeqOp_Action_4", None, {"LaunchAnimation": O("Anim_LeapAttack_Launch")}),
                ("Action_PlayCustomAnimation", "AISeqOp_Action_1", "AnimMotion_GoliathShared_Transform")],
    # 潜猎者（Grass_Dynamic）、打谷兽和触手（CraterLake_Combat、Grass_Dynamic）
    "Stalker": [("Action_AnimAttack", "AISeqOp_Action_82", "Anim_Stalker_TailSwipe"),
                ("Action_AnimAttack", "AISeqOp_Action_1", "AnimRandom_StalkerSpikeThrow"),
                ("Action_AnimAttack", "AISeqOp_Action_7", "AnimRandom_StalkerSpikeThrow"),
                ("Action_AnimAttack", "AISeqOp_Action_13", "AnimRandom_StalkerSpikeThrow")],
    "StalkerBadass": [("Action_AnimAttack", "AISeqOp_Action_82", "Anim_Stalker_TailSwipe"),
                      ("Action_AnimAttack", "AISeqOp_Action_13", "AnimRandom_StalkerSpikeThrow"),
                      ("Action_AnimAttack", "AISeqOp_Action_12", "Anim_Stalker_LeapBite", AIM),
                      ("Action_AnimAttack", "AISeqOp_Action_5", "AnimRandom_ShadowClaw", AIM),
                      ("Action_LeapAtTarget", "AISeqOp_Action_14", None, {"LaunchAnimation": O("Anim_Stalker_AttackLeap_Launch")})],
    "StalkerName1": [("Action_AnimAttack", "AISeqOp_Action_1", "Anim_StalkerName1_Quills"),
                     ("Action_AnimAttack", "AISeqOp_Action_7", "AnimRandom_StalkerName1_SpikeShotgun")],
    "Thresher": [("Action_AnimAttack", "AISeqOp_Action_1", "Anim_ThresherShared_Roar"),
                 ("Action_AnimAttack", "AISeqOp_Action_2", "AnimRandom_ThresherMelee", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_3", "AnimRandom_ThresherMelee", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_4", "AnimRandom_ThresherShoot", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_5", "Anim_ThresherShared_Slam"),
                 ("Action_AnimAttack", "AISeqOp_Action_6", "Anim_ThresherShared_Melee_Stretch", AIM)],
    "ThresherBadassFire": [("Action_AnimAttack", "AISeqOp_Action_2", "AnimRandom_ThresherMelee", AIM),
                           ("Action_AnimAttack", "AISeqOp_Action_3", "Anim_ThresherFire_Slam"),
                           ("Action_AnimAttack", "AISeqOp_Action_4", "AnimRandom_ThresherShoot", AIM),
                           ("Action_AnimAttack", "AISeqOp_Action_5", "AnimRandom_ThresherFireShoot", AIM)],
    "ThresherGluttonous": [("Action_AnimAttack", "AISeqOp_Action_2", "AnimRandom_ThresherMelee", AIM),
                           ("Action_AttackLoop", "AISeqOp_Action_7", (None, "AnimRandom_ThresherShoot", None, 6)),
                           ("Action_AttackLoop", "AISeqOp_Action_31",
                            ("Anim_ThresherShared_Tentacle_Start", "Anim_ThresherShared_Tentacle_Loop",
                             "Anim_ThresherShared_Tentacle_End", 8))],
    "TentacleA": [("Action_AnimAttack", "AISeqOp_Action_0", "Anim_TentacleShared_Melee2", AIM),
                  ("Action_AnimAttack", "AISeqOp_Action_1", "Anim_TentacleShared_Shoot1", AIM),
                  ("Action_PlayCustomAnimation", "AISeqOp_Action_2", "Anim_TentacleShared_Regen1")],
    "TentacleHoldObject": [("Action_AnimAttack", "AISeqOp_Action_0", "Anim_TentacleShared_Regen1"),
                           ("Action_AnimAttack", "AISeqOp_Action_1", "Anim_TentacleShared_ThrowRock", AIM)],
    # 亥伯龙士兵、工程师（Fyrestone_Combat）、建造者（Grass_Combat）、勘测机（Fyrestone_Combat）
    "HyperionSoldier": [("Action_AnimAttack", "AISeqOp_Action_14", "Anim_EngineerShared_Melee", AIM),
                        ("Action_AnimAttack", "AISeqOp_Action_15", None),
                        ("Action_AnimAttack", "AISeqOp_Action_9", "Anim_HyperionSoldier_ThrowTurret", AIM),
                        ("Action_AnimAttack", "AISeqOp_Action_25", "Anim_EngineerShared_Throw", AIM),
                        ("Action_CoverAttack", "AISeqOp_Action_0", None),
                        ("Action_GenericAttack", "AISeqOp_Action_1", None)],
    "EngineerRifle": [("Action_AnimAttack", "AISeqOp_Action_6", "Anim_EngineerShared_Melee", AIM),
                      ("Action_AnimAttack", "AISeqOp_Action_22", None),
                      ("Action_AnimAttack", "AISeqOp_Action_45", "Anim_EngineerShared_Throw", AIM),
                      ("Action_GenericAttack", "AISeqOp_Action_19", None)],
    "EngineerArms": [("Action_AnimAttack", ev, "AnimRandom_EngineerMelee", AIM)
                     for ev in ("AISeqOp_Action_7", "AISeqOp_Action_2", "AISeqOp_Action_15")]
                    + [("Action_AnimAttack", ev, "Anim_EngineerArmsShared_Throw1", AIM)
                       for ev in ("AISeqOp_Action_16", "AISeqOp_Action_8")]
                    + [("Action_AttackLoop", ev, (f"Anim_EngineerArmsShared_Attack{a}", f"Anim_EngineerArmsShared_Attack{l}",
                                                  f"Anim_EngineerArmsShared_Attack{z}", n))
                       for ev, a, l, z, n in (("AISeqOp_Action_5", "ShoulderGunStart", "ArcWeld", "ShoulderGunStop", 2),
                                              ("AISeqOp_Action_31", "ShoulderGunStart", "ShoulderGunLoop", "ShoulderGunStop", 2),
                                              ("AISeqOp_Action_10", "HammerStart", "HammerLoop", "HammerEnd", 3),
                                              ("AISeqOp_Action_4", "ShoulderGunStart", "ArcWeld", "ShoulderGunStop", 3),
                                              ("AISeqOp_Action_11", "ShoulderGunStart", "ShoulderGunLoop", "ShoulderGunStop", 5))]
                    + [("Action_LeapAtTarget", ev, None, {"LaunchAnimation": O("Anim_EngineerArmsShared_AttackLeapStart")})
                       for ev in ("AISeqOp_Action_20", "AISeqOp_Action_14", "AISeqOp_Action_9")],
    "Constructor": [("Action_AnimAttack", "AISeqOp_Action_25", "Anim_Constructor_GroundBlast")]
                   + [("Action_AttackLoop", ev, (f"Anim_{w}_Start", f"Anim_{w}_Loop", f"Anim_{w}_Stop", n))
                      for ev, w, n in (("AISeqOp_Action_5", "Constructor_Turret", 1), ("AISeqOp_Action_13", "Constructor_Spawn3", 1),
                                       ("AISeqOp_Action_2", "Constructor_Spawn", 1), ("AISeqOp_Action_19", "Drone_Spawn", 1),
                                       ("AISeqOp_Action_6", "Drone_Spawn", 1), ("AISeqOp_Action_8", "Constructor_Laser", 5),
                                       ("AISeqOp_Action_10", "Constructor_Mortar", 5), ("AISeqOp_Action_9", "Constructor_BigMissile", 1),
                                       ("AISeqOp_Action_3", "Constructor_Turret", 1))]
                   + [("Action_PlayCustomAnimation", "AISeqOp_Action_4", "Anim_Transform_Construct")],
    "ProbeRepair": [("Action_SwoopAttack", "AISeqOp_Action_7", None, {"SwoopFarDistance": 500.0, "SwoopCloseDistance": 32.0})]
                   + [("Action_SwoopAttack", ev, None, {"SwoopAttackDistances": [O("d", Distance=3000.0)], "SwoopCloseDistance": 1500.0})
                      for ev in ("AISeqOp_Action_4", "AISeqOp_Action_11", "AISeqOp_Action_13")]
                   + [("Action_PlayCustomAnimation", "AISeqOp_Action_5", "Anim_ProbeShared_CombatToSupport"),
                      ("Action_PlayCustomAnimation", "AISeqOp_Action_12", "Anim_ProbeShared_SupportToCombat")],
    # 晶石兽（Fridge_Combat、Caverns_Dynamic）、异变虫（TundraExpress_Combat）、爬行者（Caverns_P）
    "Crystalisk": [("Action_AnimAttack", ev, anim) for ev, anim in (
        ("AISeqOp_Action_14", "Anim_CrystaliskShared_MeleeAOE"), ("AISeqOp_Action_16", "AnimRandom_VolatileCrystalisk_Melee"),
        ("AISeqOp_Action_22", "Anim_CrystaliskShared_MeleeAOE"), ("AISeqOp_Action_21", "AnimRandom_VolatileCrystalisk_Melee"),
        ("AISeqOp_Action_1", "AnimRandom_VolatileCrystalisk_Ranged"), ("AISeqOp_Action_3", "Anim_Crystalisk_SingleCrystalLaunch"),
        ("AISeqOp_Action_15", "Anim_CrystaliskShared_MeleeAOE"), ("AISeqOp_Action_7", "AnimRandom_VolatileCrystalisk_Ranged"))]
                  + [("Action_PlayCustomAnimation", "AISeqOp_Action_0", "AnimRandom_CrystaliskShared_Turn")],
    "CrystaliskMini": [("Action_AnimAttack", "AISeqOp_Action_16", "Anim_CrystaliskMini_Melee3"),
                       ("Action_AnimAttack", "AISeqOp_Action_7", "Anim_CrystaliskMini_Explode")],
    "BugMorph": [("Action_AnimAttack", "AISeqOp_Action_0", "Anim_BugMorphShared_Transform_Phase1"),
                 ("Action_AnimAttack", "AISeqOp_Action_10", "Anim_BugMorphShared_Transform_Phase1"),
                 ("Action_AnimAttack", "AISeqOp_Action_9", "Anim_BugMorphShared_Sting"),
                 ("Action_LeapAtTarget", "AISeqOp_Action_1", None, {"LaunchAnimation": O("Anim_BugMorphShared_LeapStart"),
                                                                    "Range": O("r", MinVal=1000.0, MaxVal=1750.0)}),
                 ("Action_LeapAtTarget", "AISeqOp_Action_5", None, {"LaunchAnimation": O("Anim_BugMorphShared_LeapStart")}),
                 ("Action_PlayCustomAnimation", "AISeqOp_Action_3", "Anim_Pod_GrowCocoon_Phase1")],
    "BugMorphAdult": [("Action_AnimAttack", "AISeqOp_Action_13", "Anim_BugMorphShared_SpitAdultA"),
                      ("Action_DeathTrap", "AISeqOp_Action_6", None),
                      ("Action_PlayCustomAnimation", "AISeqOp_Action_7", "Anim_BugMorphShared_Transform_Phase2"),
                      ("Action_PlayCustomAnimation", "AISeqOp_Action_3", "Anim_Pod_GrowCocoon_Phase2"),
                      ("Action_SetFlight", "AISeqOp_Action_4", "AnimMove_BugMorphShared_FlightStart"),
                      ("Action_SetFlight", "AISeqOp_Action_5", "AnimMove_BugMorphShared_FlightStop")],
    "BugMorphBadass": [("Action_AnimAttack", "AISeqOp_Action_7", "Anim_BugMorphShared_Bite", AIM),
                       ("Action_AnimAttack", "AISeqOp_Action_6", "AnimRandom_BugMorph_SpitAdult"),
                       ("Action_ChargeTarget", "AISeqOp_Action_0", None, AIM),
                       ("Action_PlayCustomAnimation", "AISeqOp_Action_5", "Anim_BugMorphShared_Transform_Phase3")],
    "Creeper": [("Action_AnimAttack", "AISeqOp_Action_0", None),
                ("Action_AnimAttack", "AISeqOp_Action_2", "Anim_CreeperBlowUp", AIM)],
    # 鼠人（Dam_Combat）、拉克人（Fridge_Combat）
    "RatGrunt": [("Action_AnimAttack", "AISeqOp_Action_17", "Anim_RatShared_Grenade", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_4", "AnimMotion_RatShared_ChargeMelee", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_14", "AnimMotion_RatShared_ChargeThrow", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_1", "Anim_RatShared_Melee1", AIM),
                 ("Action_AnimAttack", "AISeqOp_Action_12", "Anim_RatShared_Grenade", AIM),
                 ("Action_CoverAttack", "AISeqOp_Action_10", None),
                 ("Action_GenericAttack", "AISeqOp_Action_9", None),
                 ("Action_PlayCustomAnimation", "AISeqOp_Action_2", "AnimMotion_RatShared_GunToCharge"),
                 ("Action_PlayCustomAnimation", "AISeqOp_Action_3", "AnimMotion_RatShared_ChargeToGun")],
    "RatLab": [("Action_AnimAttack", "AISeqOp_Action_1", "Anim_RatLab_Melee3"),
               ("Action_AnimAttack", "AISeqOp_Action_2", "Anim_RatLab_WarCry"),
               ("Action_AnimAttack", "AISeqOp_Action_13", "Anim_PsychoShared_ThrowAxe", AIM)],
    "RatThief": [("Action_AnimAttack", "AISeqOp_Action_2", "AnimMotion_BurrowMoney"),
                 ("Action_AnimAttack", "AISeqOp_Action_0", None),
                 ("Action_AnimAttack", "AISeqOp_Action_1", "Anim_RatThief_Steal", AIM)],
    "RakkMan": [("Action_AnimAttack", ev, anim, *extra) for ev, anim, *extra in (
        ("AISeqOp_Action_1", "Anim_PsychoShared_SignalAttack", AIM), ("AISeqOp_Action_7", "Anim_PsychoShared_SignalWarcry", AIM),
        ("AISeqOp_Action_6", "Anim_PsychoShared_SignalAttack", AIM), ("AISeqOp_Action_13", "Anim_PsychoRakkMan_ThrowAtFeet"),
        ("AISeqOp_Action_15", "Anim_PsychoRakkMan_ThrowAtFeet"), ("AISeqOp_Action_0", "Anim_PsychoRakkMan_Throw", AIM),
        ("AISeqOp_Action_46", "AnimRandom_PsychoMelee"), ("AISeqOp_Action_4", "AnimRandom_HeadButt"),
        ("AISeqOp_Action_3", "Anim_PsychoRakkMan_ThrowRakkarangClose", AIM),
        ("AISeqOp_Action_9", "Anim_PsychoRakkMan_ThrowRakkarang", AIM),
        ("AISeqOp_Action_5", "Anim_PsychoRakkMan_ThrowRakkarangSide", AIM))],
}

played = []
held_for = {}
events = []


class SMC:
    def __init__(self):
        self.current = None

    def Play(self, smd, Duration=0.0):
        played.append(smd.Name)
        held_for[smd.Name] = Duration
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
    for cls, ev, data, *extra in AIDEFS[kind]:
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
        a.__dict__.update(extra[0] if extra else {})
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
    attacks.update(b, clock[0], k, moving, b.Weapon is not None and attacks.gun_allowed(), (1000.0, 0.0, 0.0), None)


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
check(played[:3] == ["Anim_LoaderEXP_AttackLeap_Launch", "Anim_LoaderEXP_AttackLeap_Idle", "Anim_LoaderEXP_AttackLeap_Land"]
      and not attacks.rooted(clock[0]) and not attacks.steering(),
      "空格飞扑：起跳、空中、落地都照原版播，结束就能走")
b = fresh("EXP")
leap_lengths = {"Anim_LoaderEXP_AttackLeap_Launch": 0.833, "Anim_LoaderEXP_AttackLeap_Idle": 0.5,
                "Anim_LoaderEXP_AttackLeap_Land": 0.8}
attacks._lengths.update(leap_lengths)
LAND = "Anim_LoaderEXP_AttackLeap_Land"
IDLE = "Anim_LoaderEXP_AttackLeap_Idle"


def leap_until(b, sec):
    t = 0.0
    while t < sec - 1e-6 and LAND not in played:
        frame(b)
        t += 0.1
    return t


def leap_to_air(b):
    frame(b, jump=1)
    t = 0.0
    while IDLE not in played and t < 3.0:
        frame(b)
        t += 0.1


leap_to_air(b)
check(held_for.get(IDLE) == 1.0, "空中姿势的持续时间照原版传滞空时间（StartLeapAtActor 算的 1 秒）")
leap_until(b, 0.7)
check(LAND not in played and attacks.leaping(), "滞空没到就不放落地动画（它一开始就打伤害、炸积雪）")
leap_until(b, 1.0)
check(LAND in played and b.Physics == 2, "空中姿势撑满滞空后接落地动画，中间不留空档")
b.Physics = 1
run_out(b)
check(not attacks.leaping() and not attacks.steering(), "落地动画放完、落了地就能走")
b = fresh("EXP")
leap_to_air(b)
leap_until(b, 0.3)
b.Physics = 1
waited = leap_until(b, 1.0)
check(LAND in played and waited <= 0.4, "提前落地就马上接落地动画（原版 Landed 事件停掉空中姿势）")
run_out(b)
b = fresh("EXP")
leap_to_air(b)
leap_until(b, 0.3)
b.SMComponent.current = None
leap_until(b, 0.1)
check(played.count(IDLE) == 2 and LAND not in played and 0.0 < held_for[IDLE] < 1.0,
      "空中姿势提前停了就按剩下的滞空时间续放，不留空档")
b.Physics = 1
run_out(b)
for name in leap_lengths:
    attacks._lengths.pop(name, None)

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
check([o for n, o in events if n == "AISeqOp_Action_4"] == [0, 3, 2, 1], "飞行中按 V 俯冲：开始→转向（俯冲姿势）→出招（火箭，4000 内）→结束")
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
shared_run = O("SharedRun")
child_run = O("ChildRun")
check(control._run_stance(O("p", BodyClass=O("child", RunStance=child_run, AnimationParentBody=O("parent", RunStance=shared_run),
                                                ScrapedStances=[shared_run]))) is shared_run,
      "子体型另有一份跑步姿态、动画树不认时，用父体型那份，避免停在散步")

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
check(control.native_speed(fb) == 250.0, "巡逻姿态不进入散步，按战斗跑步的速度")
control._combat_stance(fb)
st = fb.CurrentStance
check(st is run and run.MovementStyle == 1 and run.Turns == "TurnDef_Patrol" and run.bCanUseAimOffsets,
      "用身体自己的战斗姿态（动画树认得），移动转身临时照巡逻姿态")
check(control.native_speed(fb) == 250.0, "战斗姿态下按原生速度走")
blend = O("blend", Class=O("WillowAnimNodeBlendByStance"), bApplyRateScale=True,
          DefaultStances=["STANCE_Run"], ChildStanceTypes=[], ReferencesSpeeds=[300.0], Children=[])
fb.Mesh = O("mesh", Animations=O("tree", Class=O("AnimTree"), Children=[O("ch", Anim=blend)]))
check(control.native_speed(fb) == 300.0, "迈腿按动画树参考速度，不按比它更快的地面速度")
del fb.Mesh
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
check(fb.CurrentStance is st and not control._stance_given_up, "朝向写不进去也不退回散步")
check(control._patched, "战斗姿态的转身修改还留着")
control._stance_at = -100.0
control._combat_stance(fb)
check(fb.CurrentStance is st, "之后仍是持枪的战斗姿态")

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
check(camera.distance_option.identifier == "CameraDistance" and camera.height_option.identifier == "CameraEyeOffset"
      and camera.height_option.value == 0, "镜头距离按角色自己的背后视角，高度对齐眼睛")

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
check("它原生没有的招" not in msg and "不做" not in msg and "V：" not in msg, "说明不写没做的键")
body.session = body.Session("r", "GD_Population_Loader.Balance.PawnBalance_LoaderJET")
title, msg = attacks.help_text(fresh("JET", "gun"))
print(title + "\n" + msg)
check(title.startswith("JET 装载机") and "起飞 / 降落" in msg and "V（飞行中）" in msg, "JET 的说明：喷射装载机，有起降和飞行中俯冲")
check(attacks._loader_code(O("b")) == "JET", "PawnBalance 路径里的 Population 不会被认成 ION")
body.session = None

# --- 别的敌人：种类表、霸王猿、守卫装载机 ---
from become_enemies import relics, species  # noqa: E402

check(species.of_path("GD_Population_PrimalBeast.Balance.PawnBalance_PrimalBeast_Badass") is species.PRIMAL_BEAST
      and species.of_path("GD_Population_Loader.Balance.PawnBalance_LoaderGUN") is species.LOADER
      and species.of_path("GD_Population_Warrior.Balance.PawnBalance_Warrior") is None, "种类表：认得霸王猿和装载机，还没做的敌人不认")
check(relics.can_become(O("PawnBalance_PrimalBeastAdult")) and not relics.can_become(O("PawnBalance_Warrior")),
      "只有种类表里的敌人才掉圣物")
relics.known_maps.value = {"GD_Population_PrimalBeast.Balance.PawnBalance_PrimalBeast_Slinger": "southernshelf_p"}
pk = relics.packages_for("GD_Population_PrimalBeast.Balance.PawnBalance_PrimalBeast_Slinger")
check(pk[:2] == ["Glacial_Dynamic", "SouthernShelf_Dynamic"] and "southernshelf_Combat" in pk and len(pk) == len(set(pk)),
      "读包顺序：种类表里的包，再加掉落地图的刷怪包，不重复")
relics.known_maps.value = {}

b = fresh("PrimalBeast")
b.BalanceDefinitionState = O("bds", BalanceDefinition=O("PawnBalance_PrimalBeast"))
kit = attacks.kit_for(b)
check(kit.left(False).key == "AnimRandom_PrimalBeast_Throw" and kit.right(False) is None, "霸王猿：左键扔石头，右键留空")
check([m.key for m in kit.melee] == ["AnimRandom_PrimalBeastMelee"], "霸王猿的 V=挥拳")
check(all("ThrowSpike" not in m.key for m in kit.ranged + kit.melee + kit.skills) and any("ThrowSpike" in u for u in kit.unknown),
      "扔冰刺（只在高处扔得出来）不给玩家用")
check(kit.leap is not None and not kit.leap.suicide and kit.skill is None and kit.grenade is None, "霸王猿空格飞扑，不算自爆；没有 F 和 G")
kit.leap.action().Range = O("range", MinVal=1024.0, MaxVal=3072.0)
check(attacks._leap_range(kit.leap.action()) == (1024.0, 3072.0), "飞扑距离照原版 1024～3072")
b.Location = V(0.0, 0.0, 0.0)
attacks._aim = (300.0, 0.0, 0.0)
attacks._aim_actor.replace(None)
t = attacks._leap_target(b, kit.leap.action())
check(t is not None and abs(t.Location.X - 1024.0) < 1.0, "准星太近时飞扑距离按原版最近 1024")
attacks._aim = (9000.0, 0.0, 0.0)
attacks._dummy.replace(None)
t = attacks._leap_target(b, kit.leap.action())
check(t is not None and abs(t.Location.X - 3072.0) < 1.0, "准星太远时飞扑距离按原版最远 3072")
frame(b, jump=1)
run_out(b, sec=12.0)
check(not attacks.suicide_pending(), "霸王猿飞扑完不进自爆窗口，死了照常倒地")
body.session = body.Session("r", "GD_Population_PrimalBeast.Balance.PawnBalance_PrimalBeast")
title, msg = attacks.help_text(b)
print(title + "\n" + msg)
check(title == "霸王猿 的招式" and "扔石头" in msg and "挥拳" in msg and "1024～3072" in msg and "自爆" not in msg,
      "霸王猿的说明：名字、扔石头、挥拳、飞扑距离")
body.session = None

b2 = make_body("WAR", "gun")
attacks.reset()
k2 = attacks.kit_for(b2)
check(k2.left(True) is None and k2.right(True).key == "Anim_LoaderWAR_ArmGun_Loop" and k2.right(True).hold
      and k2.grenade.key == "Anim_LoaderShared_EyeBlast", "有枪又有臂炮（精英装载机）：左键开枪、右键臂炮、G 眼部激光")
b = fresh("Guard", "gun")
kit = attacks.kit_for(b)
check([m.key for m in kit.skills] == ["Anim_LoaderShared_EyeLaser_Loop", "AnimRandom_LoaderShared_EyeLaserSweep"],
      "守卫装载机：两种持续眼部激光都在 F 上")
frame(b, skill=1)
run_out(b, sec=12.0)
first = [x for x in played if "EyeLaser" in x and "Start" not in x and "Stop" not in x and not x.startswith("stop:")]
played.clear()
frame(b, skill=1)
check(attacks.busy(clock[0]) and "Anim_LoaderShared_EyeLaser_Start" in played, "第一种冷却中，F 放第二种")
run_out(b, sec=12.0)
check("AnimRandom_LoaderShared_EyeLaserSweep" in played and first == ["Anim_LoaderShared_EyeLaser_Loop"], "F 轮流放持续激光和横扫")
played.clear()
frame(b, skill=1)
check(not attacks.busy(clock[0]), "两种都在冷却时 F 不出招")

# --- 阶段 2：掠夺者、疯子、矮人、拉克 ---
P = "GD_Population_{}.Balance.PawnBalance_{}"
for path, want in ((P.format("Psycho", "Psycho"), species.PSYCHO), (P.format("Psycho", "PsychoMidget"), species.PSYCHO),
                   (P.format("Psycho", "PsychoSuicide"), species.PSYCHO), (P.format("Marauder", "MarauderPsycho"), species.PSYCHO),
                   (P.format("Midget", "MidgetShotgun"), species.MIDGET), (P.format("Midget", "MarauderMidget"), species.MIDGET),
                   (P.format("Marauder", "MarauderGrunt"), species.MARAUDER), (P.format("Rakk", "Rakk"), species.RAKK),
                   (P.format("Rakk", "RakkBadass"), species.RAKK), (P.format("Loot", "LootMidget_LoaderGUN"), species.LOADER),
                   (P.format("Marauder", "MarauderRider"), None), (P.format("RakkMan", "RakkMan"), species.RAKKMAN),
                   (P.format("Nomad", "NomadShieldwMidget"), species.NOMAD),
                   (P.format("Nomad", "Nomad"), species.NOMAD),
                   (P.format("Nomad", "LootMidget_Nomad"), species.NOMAD),
                   (P.format("Bruiser", "Bruiser"), species.NOMAD),
                   (P.format("BadMaw", "BadMaw"), species.NOMAD),
                   (P.format("Flynt", "Flynt"), species.NOMAD),
                   (P.format("Juggernaught", "Juggernaught"), species.NOMAD),
                   (P.format("MrMercy", "MrMercy"), species.NOMAD),
                   (P.format("MadMike", "MadMike"), species.NOMAD),
                   (P.format("Prospector", "Prospector"), species.NOMAD),
                   (P.format("Rat", "ProspectorRat"), species.RAT),
                   (P.format("Midget", "MidgetGoliath"), species.GOLIATH),
                   (P.format("Turret", "ForemanTurret"), species.TURRET),
                   (P.format("Turret", "HyperionSoliderTurret"), species.TURRET),
                   (P.format("Turret", "Hyperion_TurretGun"), species.TURRET),
                   (P.format("Turret", "Bandit_TurretGun"), species.TURRET),
                   (P.format("Turret", "Hyperion_TurretGun_Barge"), species.TURRET),
                   (P.format("Turret", "Hyperion_VOGTurret"), species.TURRET),
                   (P.format("Turret", "Hyperion_AutoCannon"), species.TURRET),
                   (P.format("Turret", "Hyperion_LargeTurret"), species.TURRET),
                   ("pawn_balance_jackdeployableturret", species.TURRET),
                   ("pawn_balance_constructorturret", species.TURRET),
                   ("pawn_balance_bigloaderturret", species.LOADER),
                   (P.format("Goliath", "GoliathTurret"), species.GOLIATH),
                   ("pawn_balance_rolanddeployableturret", None),
                   (P.format("Bloodwing", "Bloodwing"), species.BLOODWING),
                   (P.format("Skag", "SkagSpitter_MinusTwo_Bloodwing"), species.SKAG),
                   (P.format("Engineer", "BlackOps"), species.BLACKOPS),
                   (P.format("Engineer", "HyperionInfiltrator"), species.INFILTRATOR),
                   (P.format("Engineer", "HyperionHawk"), species.HAWK),
                   (P.format("Psycho", "SavageLee"), species.PSYCHO),
                   (P.format("Nomad", "Deputy"), species.NOMAD),
                   (P.format("Nomad", "Marshal"), species.NOMAD),
                   ("BD_MarshallFriedman", None),
                   (P.format("Skag", "PoseRider"), species.SKAG),
                   (P.format("Marauder", "MarauderRider"), None),
                   (P.format("Goliath", "SmashHead"), species.GOLIATH),
                   (P.format("Rat", "Laney"), species.RAT),
                   (P.format("Midget", "LaneyDwarf1"), species.RAT),
                   (P.format("Midget", "Leprechaun"), species.MIDGET),
                   ("BD_OneWinner", species.SCRIPTED),
                   (P.format("Jack", "JackCloneMelee_Shield"), None),
                   ("balance_rocko", species.SCRIPTED),
                   (P.format("Crystalisk", "Blue"), species.CRYSTALISK)):
    check(species.of_path(path) is want, f"种类表：{path.rsplit('_', 1)[-1]} → {getattr(want, 'name', '不认')}")


def kit_of(kind, balance, weapon=None):
    bb = fresh(kind, weapon)
    bb.BalanceDefinitionState = O("bds", BalanceDefinition=O(f"PawnBalance_{balance}"))
    return bb, attacks.kit_for(bb)


b, kit = kit_of("Marauder", "MarauderGrunt", "gun")
check(kit.left(True) is None and kit.grenade.key == "Anim_MarauderShared_Throw" and kit.right(True) is None,
      "掠夺者：左键开枪，G 扔手雷（AI 定义里的 Throw 就是手雷），右键留空")
check(sorted(m.key for m in kit.melee) == ["AnimRandom_MarauderMelee", "Anim_MarauderShared_Melee"], "掠夺者的 V=两种近战轮流")
check(kit.mode_on.key.endswith("GunToCharge") and kit.mode_off.key.endswith("ChargeToGun")
      and kit.alt.grenade.key.endswith("ChargeThrow") and not kit.alt.melee, "冲锋模式：F 进出，模式里 G=冲锋扔雷")
check(all("ChargeThrow" not in m.key for m in kit.ranged + kit.melee + [kit.grenade]), "冲锋扔雷不在射击模式里")
frame(b, skill=1)
check(attacks.in_mode() and not attacks.gun_allowed() and played[-1].endswith("GunToCharge"), "按 F 播收枪动作，进入冲锋模式，不能开枪")
run_out(b)
check([o for n, o in events if n == "AISeqOp_Action_2"] == [0, 1], "收枪动作只触发开始（换冲锋姿态）和结束")
played.clear()
frame(b, fire=1)
check(not attacks.busy(clock[0]), "冲锋模式里左键不做事")
frame(b, grenade=1)
check(played[-1].endswith("ChargeThrow"), "冲锋模式里 G 放冲锋扔雷")
run_out(b)
frame(b, melee=1)
check(played[-1] in ("AnimRandom_MarauderMelee", "Anim_MarauderShared_Melee"), "小兵没有冲锋近战，V 用平常的近战")
run_out(b)
frame(b, skill=1)
check(not attacks.in_mode() and attacks.gun_allowed() and played[-1].endswith("ChargeToGun"), "再按 F 掏枪回射击模式")
run_out(b)
frame(b, grenade=1)
check(played[-1] == "Anim_MarauderShared_Throw", "回到射击模式后 G 又是普通手雷")
run_out(b)
attacks.reset()
check(not attacks.in_mode(), "收招后不留在冲锋模式")
b, kit = kit_of("MarauderIntro", "MarauderIntro", "gun")
check([m.key for m in kit.alt.melee] == ["AnimMotion_MarauderShared_ChargeMelee1"], "有冲锋近战的掠夺者：冲锋模式里 V=冲锋近战")
b, kit = kit_of("Nomad", "Nomad", "gun")
check(kit.left(True) is None and kit.grenade.key == "Anim_NomadShared_Throw" and [m.key for m in kit.melee] == ["Anim_NomadShared_Melee"],
      "游牧者：左键开枪，G 扔手雷，V 近战")
check(any(m.key.startswith("Action_ChargeTarget") for m in kit.skills) and kit.right(True) is None,
      "游牧者的冲锋在 F 上，右键留空")
b, kit = kit_of("NomadShield", "NomadShieldwMidget", "gun")
check(kit.grenade is None and [m.key for m in kit.melee] == ["Anim_NomadShield_Melee2"],
      "持盾游牧者没有扔雷，V 是盾击")
check(sorted(m.key for m in kit.skills) == ["Anim_NomadShield_SignalCharge", "Anim_NomadShield_SignalGrenade"],
      "持盾游牧者：挥手叫人放 F，SignalGrenade 不占 G")
check(species.TURRET.fixed and not species.GOLIATH.fixed, "炮台在地面上不能走；重甲巨汉炮台仍是巨人，能走")
b, kit = kit_of("Bloodwing", "Bloodwing")
check(not kit.flies and kit.takeoff.key == "SpecialMove_GroundToFlight" and kit.land.key == "SpecialMove_FlightToGround",
      "血翼：空格起飞、再按降落，不是一直飞")
check([m.key for m in kit.ranged] == ["SpecialMove_BreatheFire", "SpecialMove_GroundSpit"]
      and [m.key for m in kit.melee] == ["SpecialMove_GroundPeck"] and kit.swoop.action().BehaviorName == "AISeqOp_Action_12",
      "血翼：左键喷火，右键吐，V 啄；飞着时 V 用会放特殊动作的那次俯冲")
b, kit = kit_of("BlackOps", "BlackOps", "gun")
check(kit.left(True) is None and kit.grenade.key == "Anim_BlackOps_Throw" and [m.key for m in kit.melee] == ["Anim_EngineerShared_Melee"],
      "黑衣人：左键开枪，G 扔手雷，V 近战")
check(species.HAWK.flies and species.INFILTRATOR is not None, "猎鹰一直飞；渗入者单独一种")
body.session = body.Session("r", P.format("Marauder", "MarauderGrunt"))
title, msg = attacks.help_text(make_body("Marauder", "gun"))
print(title + "\n" + msg)
check(title == "掠夺者 的招式" and "冲锋模式里不能开枪" in msg and "收枪进入冲锋模式" in msg and "冲锋中扔手雷" in msg,
      "掠夺者的说明：开枪、F 切模式、冲锋模式里的招")
body.session = None

b, kit = kit_of("MarauderMidget", "MidgetShotgun", "gun")
check(kit.left(True) is None and kit.grenade.key == "Anim_MarauderShared_Throw" and [m.key for m in kit.melee] == ["Anim_MarauderShared_Melee"]
      and kit.alt is None and kit.skill is None, "矮人：左键开枪、G 扔手雷、V 近战，没有模式和大招")

b, kit = kit_of("Psycho", "Psycho")
check(kit.left(False).key == "Anim_PsychoShared_ThrowAxe" and kit.right(False) is None, "疯子：左键扔斧头（两个同名动作合成一招）")
check(sorted(m.key for m in kit.melee) == ["AnimRandom_HeadButt", "AnimRandom_PsychoMelee"], "疯子的 V=挥斧、头槌轮流")
check(sum("（不给玩家用）" in u for u in kit.unknown) == 2, "普通疯子不吐熔渣、不用熔渣挥砍")
b, kit = kit_of("Psycho", "PsychoSlag")
check(kit.right(False).key == "AnimMotion_InfectedVomit" and "AnimRandom_SlagMelee" in [m.key for m in kit.melee],
      "熔渣疯子：右键吐熔渣，V 多一招熔渣挥砍")
b, kit = kit_of("PsychoBurning", "PsychoBurning")
check(kit.left(False).key.endswith("Burnzerker") and kit.right(False).key.endswith("Burnzerker2")
      and kit.grenade.key.endswith("ThrowAxe") and "AnimMotion_FireBreath" in [m.key for m in kit.melee],
      "燃烧疯子：左右键两种燃烧斧头，G 普通斧头，喷火在 V")
b, kit = kit_of("SuicidePsycho", "PsychoSuicide")
check(kit.left(False).key == "Anim_PsychoShared_Suicide" and kit.left(False).suicide and kit.arm is None
      and kit.grenade.key == "Anim_PsychoShared_ThrowGrenade" and any("ThoughtLock" in u for u in kit.unknown),
      "自爆疯子：左键自爆、G 扔手雷，思维锁定版扔雷不给玩家用")
frame(b, fire=1)
check(attacks.suicide_pending() and played[-1] == "Anim_PsychoShared_Suicide", "自爆疯子按左键直接自爆，身体死了按原生死亡处理")
run_out(b)
b, kit = kit_of("PsychoMidget", "PsychoMidget")
check(kit.left(False).key == "Anim_PsychoShared_ThrowAxe" and [m.key for m in kit.melee] == ["AnimRandom_PsychoMelee"],
      "矮人疯子：左键扔斧头、V 挥斧，钉背扔不算")

b, kit = kit_of("Rakk", "Rakk")
check(kit.flies and kit.swoop.event == "AISeqOp_Action_10" and kit.left(False) is None and not kit.melee,
      "拉克：一直飞，V 用会咬人的那种俯冲，没有别的招")
frame(b)
check(attacks.flying() and b.Physics == attacks.PHYS_FLYING and attacks.hover_height() == attacks.HOVER, "拉克一变身就在飞")
frame(b, sec=1.0, jump=2)
check(attacks.hover_height() == attacks.HOVER + attacks.HOVER_RATE, "按住空格升高")
for _ in range(20):
    frame(b, sec=1.0, crouch=2)
check(attacks.hover_height() == attacks.HOVER_MIN and not attacks.busy(clock[0]), "按住 C 降低，最低不贴地；空格 / C 不出招")
check(attacks._swoop_plan(kit.swoop.action()) == (4, [500.0, 3200.0], 256.0), "拉克的俯冲：转向是第 4 个输出，出招距离 500 和 3200")
events.clear()
b.Location = V(700.0, 0.0, 0.0)
frame(b, melee=1)
run_out(b)
outs = [o for n, o in events if n == "AISeqOp_Action_10"]
check(outs[:2] == [0, 4] and 2 in outs and 3 in outs and outs[-1] == 1, "拉克俯冲：开始→转向→进到 500 内触发咬人、3200 内触发 Attack2→结束")
body.session = body.Session("r", P.format("Rakk", "Rakk"))
title, msg = attacks.help_text(b)
print(title + "\n" + msg)
check(title == "拉克 的招式" and "按住升高" in msg and "俯冲咬人" in msg and "左键" not in msg and "原生没有" not in msg,
      "拉克的说明：空格 / C 调高度，V 俯冲咬人，没做的左键不写")
body.session = None
attacks.reset()

# --- 阶段 3：狂暴犬 ---
for path, want in ((P.format("Skag", "SkagAdult"), species.SKAG), (P.format("Skag", "SkagBadassFire"), species.SKAG),
                   ("GD_Population_Skag.Balance.Unique.PawnBalance_SkagRabid", species.SKAG),
                   (P.format("Marauder", "MarauderSkagRider"), None)):
    check(species.of_path(path) is want, f"种类表：{path.rsplit('_', 1)[-1]} → {getattr(want, 'name', '不认')}")
b, kit = kit_of("SkagAdult", "SkagAdult")
check(kit.left(False).key == "AnimRandom_SkagTongue" and len(kit.left(False).variants) == 2 and kit.right(False) is None
      and [m.key for m in kit.melee] == ["AnimRandom_SkagPupMelee"], "成年狂暴犬：左键舌头鞭（跑动版并进来），V 咬")
check(kit.leap.event == "AISeqOp_Action_0" and kit.leap_run.event == "AISeqOp_Action_16", "两种飞扑：站着起跳、跑动中起跳")
played.clear()
frame(b, moving=True, fire=1)
check(played[-1] == "Anim_Skag_RunTongue" and not attacks.rooted(clock[0]), "移动中按左键放跑动版舌头鞭，不定住身体")
run_out(b)
played.clear()
frame(b, fire=1)
check(played[-1] == "AnimRandom_SkagTongue" and attacks.rooted(clock[0]), "站着按左键放站立版")
run_out(b)
events.clear()
frame(b, moving=True, jump=1)
run_out(b, sec=12.0)
check(("AISeqOp_Action_16", 0) in events and not any(n == "AISeqOp_Action_0" for n, _ in events), "移动中按空格用跑动起跳的飞扑")
events.clear()
frame(b, jump=1)
run_out(b, sec=12.0)
check(("AISeqOp_Action_0", 0) in events and not attacks.suicide_pending(), "站着按空格用站立起跳的飞扑，不算自爆")
b, kit = kit_of("SkagAlpha", "SkagAlpha")
check(kit.left(False).key == "Anim_Skag_Spit" and kit.skill is not None and kit.skill.kind == "charge"
      and [m.key for m in kit.melee] == ["AnimRandom_SkagClawMelee"], "狂暴犬头领：左键吐口水，F 冲锋，V 爪击；吼叫不算招")
check(attacks.move_name(kit.skill, species.SKAG).startswith("冲锋：冲向准星，冲起来"), "头领冲锋的说明用狂暴犬自己的")
b, kit = kit_of("SkagBadassFire", "SkagBadassFire")
check(kit.left(False).key.endswith("FireBall") and kit.right(False).key.endswith("FireBreath"), "火焰狂暴犬：左键火球，右键喷火")
b, kit = kit_of("SkagBadassCorrosive", "SkagBadassCorrosive")
check(kit.left(False).key.endswith("AcidSpit") and kit.right(False).key.endswith("Corrosive_Breath"),
      "腐蚀狂暴犬：投射物排在喷吐前面（左键酸液，右键喷吐）")
b, kit = kit_of("SkagBarfer", "SkagBarfer")
check(kit.left(False).key == "Anim_SkagBarfer_Breath" and any("UpChuck" in u for u in kit.unknown)
      and all("UpChuck" not in m.key for m in kit.ranged + kit.melee + kit.skills + [kit.grenade] if m is not None),
      "臭气犬：左键喷吐（三个同名动作合成一招），吐战利品不给玩家用")
b, kit = kit_of("SkagPup", "SkagPup")
check([m.key for m in kit.melee] == ["Anim_Skag_BiteRun"] and kit.leap is not None and kit.left(False) is None, "狂暴幼犬：V 扑咬，空格飞扑")
body.session = body.Session("r", P.format("Skag", "SkagAdult"))
title, msg = attacks.help_text(make_body("SkagAdult", None))
print(title + "\n" + msg)
check(title == "狂暴犬 的招式" and "舌头鞭" in msg and "384～800" in msg, "狂暴犬的说明：舌头鞭、飞扑距离")
body.session = None
attacks.reset()

# --- 阶段 4：蜘蛛蚁、巨人 ---
S = "GD_Population_SpiderAnt.Balance.PawnBalance_{}"
for path, want in ((S.format("SpiderantSoldier"), species.SPIDERANT), (S.format("SpiderantSpiderling"), species.SPIDERANT),
                   ("GD_Population_SpiderAnt.Balance.Unique.PawnBalance_SpiderantScorch", species.SPIDERANT),
                   (P.format("Goliath", "GoliathBadass"), species.GOLIATH), (P.format("Goliath", "GoliathLootGoon"), species.GOLIATH)):
    check(species.of_path(path) is want, f"种类表：{path.rsplit('_', 1)[-1]} → {want.name}")
b, kit = kit_of("SpiderantSoldier", "SpiderantSoldier")
check(kit.left(False).kind == "loop" and kit.left(False).key == "Anim_Spiderant_AbdomenShot_Loop" and kit.left(False).loops == 11
      and kit.left(False).cooldown == 0.0, "蜘蛛蚁士兵：左键腹部连射（两个同循环的动作合并，取 11 次），没有冷却")
check(kit.right(False).key == "AnimRandom_SpiderantShot" and kit.grenade.key == "Anim_Spiderant_SpikeThrow2"
      and [m.key for m in kit.skills] == ["Anim_Spiderant_ChargeScream"] and kit.skills[0].cooldown > 0,
      "右键单发、G 扔尖刺、F 尖叫（有冷却）")
check(any("AbdomenShotM" in u for u in kit.unknown) and kit.alt is None, "边走边射版不单独算；普通蜘蛛蚁不会钻地")
frame(b, fire=1)
run_out(b, sec=60.0)
check([x for x in played if "AbdomenShot_Loop" in x and not x.startswith("stop:")] == ["Anim_Spiderant_AbdomenShot_Loop"] * 11,
      "左键照原版循环 11 次")
b, kit = kit_of("SpiderantFire", "SpiderantFire")
check(kit.mode_on.key.endswith("Burrow_Bomb") and kit.mode_off.key.endswith("Burrow_BombExit") and kit.mode_key == "jump"
      and attacks._empty(kit.alt), "火蜘蛛蚁：空格丢炸弹钻地 / 钻出来，地下不能出招")
check(kit.left(False).key.endswith("AbdomenShot_Loop") and kit.right(False).key.endswith("AbdomenShotFire_Loop")
      and kit.grenade.key == "AnimRandom_SpiderantFireShot" and [m.key for m in kit.skills] == ["Anim_Spiderant_RadiusFire"],
      "火蜘蛛蚁：左键腹部射击、右键喷火弹连射、G 单发喷火弹、F 喷火环")
check(len(kit.melee) == 3, "火蜘蛛蚁的 V=三种火钳轮流")
events.clear()
frame(b, jump=1)
check(attacks.in_mode() and played[-1] == "Anim_Spiderant_Burrow_Bomb" and ("AISeqOp_Action_16", 2) in events,
      "空格播丢炸弹钻地（动画攻击，照常触发出招输出）")
run_out(b)
played.clear()
for key in ("fire", "melee", "skill", "grenade"):
    frame(b, **{key: 1})
check(not attacks.busy(clock[0]) and not played, "钻在地里按什么都不出招")
frame(b, jump=1)
check(not attacks.in_mode() and played[-1] == "Anim_Spiderant_Burrow_BombExit", "再按空格钻出来")
run_out(b)
b, kit = kit_of("SpiderantScorch", "SpiderantScorch")
check(kit.alt is None and kit.leap is not None and attacks._leap_range(kit.leap.action()) == (800.0, 1600.0)
      and sorted(m.kind for m in kit.skills) == ["anim", "charge"], "灼热蜘蛛蚁：飞扑 800 起（没写最远按两倍），F 喷火环和冲锋轮流")
b, kit = kit_of("SpiderantSpiderling", "SpiderantSpiderling")
check(len(kit.leaps) == 3 and len(kit.melee) == 2, "小蜘蛛蚁：三种距离的飞扑、两种钳击；没动画的动作不算")
b.Location = V(0.0, 0.0, 0.0)
for dist, want in ((500.0, "AISeqOp_Action_4"), (1000.0, "AISeqOp_Action_15"), (1500.0, "AISeqOp_Action_9"),
                   (5000.0, "AISeqOp_Action_9"), (1100.0, "AISeqOp_Action_15")):
    attacks._aim = (dist, 0.0, 0.0)
    attacks._aim_actor.replace(None)
    got = attacks._pick_leap(b, kit, False)
    check(got.event == want, f"小蜘蛛蚁：准星 {dist:.0f} 远用射程合适的飞扑（{want}）")
body.session = body.Session("r", S.format("SpiderantSpiderling"))
title, msg = attacks.help_text(b)
print(title + "\n" + msg)
check("按准星距离选" in msg and "0～960" in msg and "1280～2048" in msg, "小蜘蛛蚁的说明列出三种飞扑距离")
body.session = body.Session("r", S.format("SpiderantFire"))
title, msg = attacks.help_text(make_body("SpiderantFire", None))
print(title + "\n" + msg)
check("丢炸弹并钻进地里 / 从地里钻出来" in msg and "钻地里：\n  不能出招" in msg and "喷火环" in msg, "火蜘蛛蚁的说明：空格钻地、地下不能出招")
body.session = None

b, kit = kit_of("Goliath", "Goliath", "gun")
check(kit.left(True) is None and [m.key for m in kit.melee] == ["Anim_GoliathShared_MeleeClose1"] and kit.skill is None
      and kit.auto == "helmet" and kit.mode_off is None and kit.mode_on.key.endswith("Transform"),
      "巨人：开枪、V 挥拳；头盔掉了自动变身，回不去")
check([m.key for m in kit.alt.melee] == ["AnimRandom_GoliathShared_RageMelee"] and [m.key for m in kit.alt.skills] == ["Anim_GoliathShared_RageRadius"],
      "狂暴里 V 狂暴挥拳、F 狂暴砸地")
helmet = O("Helmet")
hp = [100.0]
b.GetHitRegions = lambda: (Ellipsis, [O("Head"), helmet])
b.GetHitRegionHealthValues = lambda r: (Ellipsis, hp[0] if r is helmet else 50.0, 100.0)
frame(b, skill=1)
check(not attacks.in_mode() and not attacks.busy(clock[0]), "头盔还在：F 不做事，不会自己变身")
hp[0] = 0.0
events.clear()
frame(b, sec=1.0)
check(attacks.in_mode() and played[-1] == "AnimMotion_GoliathShared_Transform" and not attacks.gun_allowed(),
      "头盔被打掉：照原版自动播变身，进入狂暴，不能开枪")
run_out(b)
check([o for n, o in events if n == "AISeqOp_Action_1"] == [0, 1], "变身动作触发开始和结束（结束里立 Flag_Rage）")
played.clear()
frame(b, skill=1)
check(played[-1] == "Anim_GoliathShared_RageRadius", "狂暴里 F 狂暴砸地")
run_out(b)
frame(b, melee=1)
check(played[-1] == "AnimRandom_GoliathShared_RageMelee", "狂暴里 V 狂暴挥拳")
run_out(b)
frame(b, skill=1)
check(attacks.in_mode() and not attacks.busy(clock[0]), "狂暴回不去，F 冷却中也不切模式")
body.session = body.Session("r", P.format("Goliath", "Goliath"))
title, msg = attacks.help_text(b)
print(title + "\n" + msg)
check(title == "巨人 的招式" and "头盔被打掉后变身狂暴（自动" in msg and "狂暴砸地" in msg and "狂暴里不能开枪" in msg,
      "巨人的说明：自动变身、狂暴里的招")
body.session = None
attacks.reset()

# --- 阶段 5：潜猎者、打谷兽、触手 ---
T = "GD_Population_Thresher.Balance.PawnBalance_{}"
for path, want in ((P.format("Stalker", "StalkerNeedle"), species.STALKER),
                   ("GD_Population_Stalker.Balance.Unique.PawnBalance_StalkerRabid", species.STALKER),
                   (T.format("Thresher"), species.THRESHER), (T.format("ThresherBadassFire"), species.THRESHER),
                   (T.format("ThresherWormHole"), species.THRESHER), (T.format("TentacleA"), species.TENTACLE),
                   ("GD_Population_Thresher.Balance.Unique.PawnBalance_TentacleSlappy", species.TENTACLE)):
    check(species.of_path(path) is want, f"种类表：{path.rsplit('_', 1)[-1]} → {want.name}")
b, kit = kit_of("Stalker", "StalkerNeedle")
check(kit.left(False).key == "AnimRandom_StalkerSpikeThrow" and kit.right(False) is None and [m.key for m in kit.melee] == ["Anim_Stalker_TailSwipe"]
      and not kit.fixed and kit.alt is None, "潜猎者：左键扔尖刺（三个动作合成一招），V 甩尾，能走")
b.bCloaked = True
frame(b)
check(attacks._cloaked is True, "身体自己隐身时记下来")
b, kit = kit_of("StalkerBadass", "StalkerBadass")
check(sorted(m.key for m in kit.melee) == ["AnimRandom_ShadowClaw", "Anim_Stalker_LeapBite", "Anim_Stalker_TailSwipe"] and kit.leap is not None,
      "精英潜猎者：V 甩尾、扑咬、暗影爪轮流，空格飞扑")
b, kit = kit_of("StalkerName1", "StalkerRabid")
check(kit.left(False).key == "AnimRandom_StalkerName1_SpikeShotgun" and kit.right(False).key == "Anim_StalkerName1_Quills",
      "独特潜猎者：左键散射尖刺，右键尖刺齐射")

real_find = attacks.find
attacks.find = lambda cls, path: smd(path.rsplit(".", 1)[-1]) if cls == "SpecialMove_Cloak" and "_Burrow_" in path else None
b, kit = kit_of("Thresher", "Thresher")
check(kit.left(False).key == "AnimRandom_ThresherShoot" and sorted(m.key for m in kit.skills) == ["Anim_ThresherShared_Roar", "Anim_ThresherShared_Slam"]
      and sorted(m.key for m in kit.melee) == ["AnimRandom_ThresherMelee", "Anim_ThresherShared_Melee_Stretch"],
      "打谷兽：左键喷射，F 吼叫、砸地轮流，V 鞭打、伸长鞭打")
check(kit.fixed and kit.mode_on.key == "Anim_ThresherShared_Burrow_Enter1" and kit.mode_off.key == "Anim_ThresherShared_Burrow_Exit1"
      and kit.mode_key == "jump", "打谷兽：钻地动画不在 AI 定义里，按种类表的路径找；空格切换")
frame(b)
check(attacks.held_in_place(), "打谷兽在地面上不能走")
frame(b, jump=1)
check(attacks.in_mode() and played[-1] == "Anim_ThresherShared_Burrow_Enter1" and not attacks.held_in_place(), "空格钻进地里，钻在地里能移动")
run_out(b)
played.clear()
frame(b, fire=1)
frame(b, melee=1)
check(not played, "钻在地里不能出招")
frame(b, jump=1)
check(not attacks.in_mode() and played[-1] == "Anim_ThresherShared_Burrow_Exit1" and attacks.held_in_place(), "再按空格钻出来，又不能走了")
run_out(b)
body.session = body.Session("r", T.format("Thresher"))
title, msg = attacks.help_text(b)
print(title + "\n" + msg)
check(title == "打谷兽 的招式" and "钻进地里" in msg and "钻地后才能移动" in msg and "钻地里：\n  不能出招" in msg, "打谷兽的说明：空格钻地、地面上不能走")
body.session = None
b, kit = kit_of("ThresherBadassFire", "ThresherBadassFire")
check(kit.mode_on.key == "Anim_ThresherFire_Burrow_Enter2" and kit.left(False).key.endswith("ThresherShoot")
      and kit.right(False).key.endswith("FireShoot") and [m.key for m in kit.skills] == ["Anim_ThresherFire_Slam"],
      "火焰打谷兽：用火焰版钻地动画，右键喷火球，F 砸地")
b, kit = kit_of("ThresherGluttonous", "ThresherGluttonous")
check(kit.left(False).kind == "loop" and kit.left(False).key == "AnimRandom_ThresherShoot" and kit.left(False).cooldown == 0.0
      and kit.skills[0].key == "Anim_ThresherShared_Tentacle_Loop", "贪婪打谷兽：左键连续喷射，F 触手连击")
attacks.find = lambda cls, path: None
b, kit = kit_of("Thresher", "Thresher")
check(kit.alt is None and kit.fixed, "找不到钻地动画就不给钻地，仍然不能走")
attacks.find = real_find

b, kit = kit_of("TentacleA", "TentacleA")
check(kit.left(False).key == "Anim_TentacleShared_Shoot1" and [m.key for m in kit.melee] == ["Anim_TentacleShared_Melee2"]
      and kit.alt is None and kit.fixed and not kit.skills, "触手：左键喷射，V 鞭打，不能走")
frame(b, jump=1)
check(attacks.held_in_place() and not attacks.busy(clock[0]), "触手一直不能走，空格不做事")
b, kit = kit_of("TentacleHoldObject", "TentacleHoldObject")
check(kit.left(False).key == "Anim_TentacleShared_ThrowRock" and [m.key for m in kit.skills] == ["Anim_TentacleShared_Regen1"],
      "举石触手：左键扔石头，F 长回石头")
body.session = body.Session("r", T.format("TentacleA"))
title, msg = attacks.help_text(make_body("TentacleA", None))
print(title + "\n" + msg)
check(title == "触手 的招式" and "移动：不能走，只能转身" in msg, "触手的说明：不能走")
body.session = None
attacks.reset()

# --- 阶段 6：亥伯龙士兵、工程师、建造者、勘测机 ---
from become_enemies import summons  # noqa: E402

for path, want in ((P.format("Engineer", "HyperionSoldier"), species.HYPERION_SOLDIER),
                   (P.format("Engineer", "Engineer"), species.ENGINEER), (P.format("Engineer", "EngineerArms"), species.ENGINEER),
                   (P.format("Constructor", "Constructor"), species.CONSTRUCTOR),
                   (P.format("Constructor", "ConstructorBadass"), species.CONSTRUCTOR),
                   (P.format("Probe", "ProbeRepair"), species.PROBE), (P.format("Probe", "ProbeShieldBadass"), species.PROBE),
                   (P.format("Turret", "HyperionSoliderTurret"), species.TURRET),
                   (P.format("Constructor", "ConstructorTurret"), species.TURRET),
                   ("GD_Population_Constructor.Balance.Unique.PawnBalance_ConstructorRoland", None),
                   (P.format("Constructor", "ConstructorLaserStatue"), None),
                   (P.format("Loot", "LootMidget_Engineer"), species.ENGINEER),
                   (P.format("Loot", "LootMidget_CombatEngineer"), species.ENGINEER),
                   (P.format("Probe", "JackShieldProbes"), species.PROBE)):
    check(species.of_path(path) is want, f"种类表：{path.rsplit('_', 1)[-1]} → {getattr(want, 'name', '不认')}")

player_side, bandit = O("Allegiance_Player"), O("Allegiance_Bandit")
b, kit = kit_of("HyperionSoldier", "HyperionSoldier", "gun")
check(kit.left(True) is None and kit.right(True) is None and kit.grenade.key == "Anim_EngineerShared_Throw"
      and [m.key for m in kit.skills] == ["Anim_HyperionSoldier_ThrowTurret"] and kit.skills[0].cooldown > 0
      and [m.key for m in kit.melee] == ["Anim_EngineerShared_Melee"], "亥伯龙士兵：开枪，G 扔手雷，F 扔炮台，V 近战")
b.Allegiance = player_side
real_is_a = summons.is_a
summons.is_a = lambda obj, cls: cls == "WillowAIPawn"
frame(b, skill=1)
check(played[-1] == "Anim_HyperionSoldier_ThrowTurret" and summons._word == "turret", "按 F 扔炮台，开始盯着召唤出来的炮台")
turret_regs = []
turret = O("WillowAIPawn_77", Location=V(400.0), Health=100.0, bDeleteMe=False, NextPawn=None, Allegiance=bandit,
           BalanceDefinitionState=O("bds", BalanceDefinition=O("PawnBalance_HyperionSoliderTurret")))
turret.SetAllegiance = lambda a: setattr(turret, "Allegiance", a)
turret.Behavior_RegisterTargetable = lambda bUnregister: turret_regs.append(bUnregister)
stranger = O("WillowAIPawn_78", Location=V(600.0), Health=100.0, bDeleteMe=False, NextPawn=turret, Allegiance=bandit,
             BalanceDefinitionState=O("bds", BalanceDefinition=O("PawnBalance_Engineer")))
b.WorldInfo = O("wi", PawnList=stranger)
run_out(b)
summons.tick(b, 0.5)
check(turret.Allegiance is player_side and turret_regs == [True, False] and summons.count("turret") == 1
      and stranger.Allegiance is bandit, "炮台展开后改成身体的阵营；同时冒出来的别的敌人不动")
attacks._cool.clear()
played.clear()
frame(b, skill=1)
check(not attacks.busy(clock[0]) and not played, "炮台还在：原版不再扔第二个")
turret.Health = 0.0
frame(b, skill=1)
check(played and played[-1] == "Anim_HyperionSoldier_ThrowTurret", "炮台没了才能再扔")
run_out(b)
summons.tick(b, summons.WATCH_AFTER + 1.0)
check(summons._word == "", "召唤招式放完一阵后不再盯")
summons.reset()
summons.is_a = real_is_a

b, kit = kit_of("EngineerRifle", "Engineer", "gun")
check(kit.left(True) is None and kit.grenade.key == "Anim_EngineerShared_Throw" and not kit.skills
      and [m.key for m in kit.melee] == ["Anim_EngineerShared_Melee"], "步枪工程师：开枪，G 扔手雷，V 近战")

b, kit = kit_of("EngineerArms", "EngineerArms")
left, right = kit.left(False), kit.right(False)
check(left.kind == "loop" and left.key == "Anim_EngineerArmsShared_AttackShoulderGunLoop" and left.loops == 5 and left.cooldown == 0.0,
      "机械臂工程师：左键肩炮（循环 5 轮）")
check(right.key == "Anim_EngineerArmsShared_AttackArcWeld" and right.loops == 3
      and right.start().Name == "Anim_EngineerArmsShared_AttackShoulderGunStart", "右键电焊（3 轮，起手借肩炮的）")
check(kit.grenade.key == "Anim_EngineerArmsShared_Throw1" and not kit.skills and len(kit.leaps) == 3,
      "G 抓石块扔，F 没有，空格飞扑")
check([m.key for m in kit.melee] == ["AnimRandom_EngineerMelee", "Anim_EngineerArmsShared_AttackHammerLoop"],
      "V 随机近战和锤击连打轮流（锤击是循环攻击）")
frame(b, melee=1)
run_out(b)
played.clear()
frame(b, melee=1)
check(played == ["Anim_EngineerArmsShared_AttackHammerStart"], "第二次按 V 放锤击：先起手")
run_out(b, sec=20.0)
check(played.count("Anim_EngineerArmsShared_AttackHammerLoop") == 3 and played[-1] == "Anim_EngineerArmsShared_AttackHammerEnd",
      "锤击照原版最多 3 轮再收手")

b, kit = kit_of("Constructor", "Constructor")
check(kit.left(False).key == "Anim_Constructor_Laser_Loop" and kit.left(False).loops == 5
      and kit.right(False).key == "Anim_Constructor_Mortar_Loop" and kit.grenade.key == "Anim_Constructor_BigMissile_Loop",
      "建造者：左键激光（5 轮），右键迫击火箭，G 大导弹")
check([m.key for m in kit.melee] == ["Anim_Constructor_GroundBlast"], "建造者 V=砸地（名字里的 blast 不算远程）")
check([m.key for m in kit.skills] == ["Anim_Constructor_Turret_Loop", "Anim_Constructor_Spawn3_Loop", "Anim_Constructor_Spawn_Loop",
                                     "Anim_Drone_Spawn_Loop"] and all(m.cooldown > 0 for m in kit.skills),
      "F 轮流：造炮台、造三台装载机、造装载机、造勘测机（重复的动作合并）")
frame(b)
check([attacks._summon(m)[1:] for m in kit.skills] == [("turret", 2), ("loader", 0), ("loader", 0), ("probe", 0)],
      "召唤招式各自认召唤物：炮台最多两个，装载机、勘测机不限")
body.session = body.Session("r", P.format("Constructor", "Constructor"))
title, msg = attacks.help_text(b)
print(title + "\n" + msg)
check(title == "建造者 的招式" and "激光" in msg and "召唤出来的东西和你一个阵营" in msg, "建造者的说明：激光、召唤物一个阵营")
body.session = None

b, kit = kit_of("ProbeRepair", "ProbeRepair")
check(kit.flies and [m.key for m in kit.ranged] == ["Swoop_AISeqOp_Action_13"] and kit.swoop is None and not kit.melee,
      "勘测机：一直飞，左键单发俯冲，三连发只给精英，V 不俯冲")
events.clear()
frame(b, fire=1)
run_out(b)
check(("AISeqOp_Action_13", 2) in events and events[-1] == ("AISeqOp_Action_13", 1), "左键俯冲：进入出招距离触发出招输出（扔电浆球）")
b, kit = kit_of("ProbeRepair", "ProbeRepairBadass")
check([m.key for m in kit.ranged] == ["Swoop_AISeqOp_Action_4", "Swoop_AISeqOp_Action_13"], "精英勘测机：左键三连发，右键单发")
body.session = body.Session("r", P.format("Probe", "ProbeRepairBadass"))
title, msg = attacks.help_text(b)
print(title + "\n" + msg)
check(title == "勘测机 的招式" and "俯冲连射三颗电浆球" in msg and "俯冲射电浆球" in msg, "勘测机的说明：两种俯冲")
body.session = None
attacks.release(b)
attacks.reset()

# --- 阶段 7：晶石兽、异变虫、爬行者 ---
for path, want in ((P.format("Crystalisk", "CrystaliskExplosive"), species.CRYSTALISK),
                   (P.format("Crystalisk", "CrystaliskMini"), species.CRYSTALISK),
                   ("GD_Population_Crystalisk.Balance.Unique.PawnBalance_CrystaliskVolcanic", species.CRYSTALISK),
                   (P.format("BugMorph", "BugMorph"), species.BUGMORPH), (P.format("BugMorph", "BugMorphUltimateBadass"), species.BUGMORPH),
                   (P.format("BugMorph", "BugMorphBadass_Mutated"), species.BUGMORPH), (P.format("BugMorph", "BugMorphRaid"), None),
                   (P.format("Creeper", "Creeper"), species.CREEPER), (P.format("Creeper", "CreeperBadass"), species.CREEPER)):
    check(species.of_path(path) is want, f"种类表：{path.rsplit('_', 1)[-1]} → {getattr(want, 'name', '不认')}")
b, kit = kit_of("Crystalisk", "CrystaliskExplosive")
check(kit.left(False).key == "AnimRandom_VolatileCrystalisk_Ranged" and kit.right(False).key == "Anim_Crystalisk_SingleCrystalLaunch"
      and [m.key for m in kit.skills] == ["Anim_CrystaliskShared_MeleeAOE"] and [m.key for m in kit.melee] == ["AnimRandom_VolatileCrystalisk_Melee"],
      "晶石兽：左键射晶体，右键扔大晶体，F 范围踩踏，V 踩踏")
b, kit = kit_of("CrystaliskMini", "CrystaliskMini")
check(kit.explode is not None and kit.explode.suicide and kit.left(False) is kit.explode and len(kit.melee) == 1,
      "小晶石兽：左键自爆，V 踩踏")
b, kit = kit_of("BugMorph", "BugMorph")
check([m.key for m in kit.melee] == ["Anim_BugMorphShared_Sting"] and len(kit.leaps) == 2 and kit.left(False) is None
      and any("Transform" in u for u in kit.unknown), "异变虫幼虫：V 蛰刺，空格飞扑（两种距离），蜕变不给玩家用")
b, kit = kit_of("BugMorphAdult", "BugMorphAdult")
check(kit.left(False).key == "Anim_BugMorphShared_SpitAdultA" and kit.takeoff is not None and kit.land is not None and not kit.flies,
      "异变虫成虫：左键吐酸液，空格起飞 / 降落")
b, kit = kit_of("BugMorphBadass", "BugMorphBadass")
check(kit.left(False).key == "AnimRandom_BugMorph_SpitAdult" and [m.kind for m in kit.skills] == ["charge"]
      and [m.key for m in kit.melee] == ["Anim_BugMorphShared_Bite"], "精英异变虫：左键吐酸液，F 冲锋，V 咬")
b, kit = kit_of("Creeper", "Creeper")
check(kit.left(False) is kit.explode and kit.explode.key == "Anim_CreeperBlowUp" and not kit.melee, "爬行者：左键自爆（收尾杀死自己）")
body.session = body.Session("r", P.format("Creeper", "Creeper"))
title, msg = attacks.help_text(make_body("Creeper", None))
print(title + "\n" + msg)
check(title == "爬行者 的招式" and "自爆" in msg, "爬行者的说明")
body.session = None
attacks.reset()

# --- 阶段 8：鼠人、拉克人 ---
for path, want in ((P.format("Rat", "RatTunnel"), species.RAT), (P.format("Rat", "RatThief"), species.RAT),
                   (P.format("Rat", "RatLab"), species.RAT), (P.format("Midget", "MidgetRat"), species.RAT),
                   (P.format("Loot", "LootMidget_Rat"), species.RAT), (P.format("Midget", "MidgetShotgun"), species.MIDGET),
                   ("GD_Population_Psycho.Balance.Unique.PawnBalance_RakkMan", species.RAKKMAN),
                   ("GD_Population_Rakk.Balance.Unique.PawnBalance_RakkManDrone", None),
                   ("GD_Population_Rakk.Balance.Unique.PawnBalance_RakkManBadass_Zap", None),
                   (P.format("Engineer", "IncineratorVanya_Combat"), species.PSYCHO)):
    check(species.of_path(path) is want, f"种类表：{path.rsplit('.', 1)[-1]} → {getattr(want, 'name', '不认')}")
b, kit = kit_of("RatGrunt", "RatTunnel", "gun")
check(kit.left(True) is None and kit.grenade.key == "Anim_RatShared_Grenade" and [m.key for m in kit.melee] == ["Anim_RatShared_Melee1"]
      and kit.mode_on.key.endswith("GunToCharge") and kit.alt.grenade.key.endswith("ChargeThrow")
      and [m.key for m in kit.alt.melee] == ["AnimMotion_RatShared_ChargeMelee"], "鼠人：开枪、G 手雷、V 近战，F 冲锋模式（冲锋里 G 扔雷、V 冲锋近战）")
b, kit = kit_of("RatLab", "RatLab")
check(kit.left(False).key == "Anim_PsychoShared_ThrowAxe" and [m.key for m in kit.skills] == ["Anim_RatLab_WarCry"]
      and [m.key for m in kit.melee] == ["Anim_RatLab_Melee3"] and kit.alt is None, "实验鼠：左键扔斧头，F 战吼，V 近战，没有冲锋模式")
b, kit = kit_of("RatThief", "RatThief")
check([m.key for m in kit.melee] == ["Anim_RatThief_Steal"] and kit.left(False) is None and any("BurrowMoney" in u for u in kit.unknown),
      "窃贼鼠：V 偷钱一击，钻地藏钱不给玩家用")
b, kit = kit_of("RakkMan", "RakkMan")
check([m.key for m in kit.ranged] == ["Anim_PsychoRakkMan_ThrowRakkarangClose", "Anim_PsychoRakkMan_ThrowRakkarang"]
      and kit.grenade.key == "Anim_PsychoRakkMan_Throw" and len(kit.melee) == 2, "拉克人：左右键扔拉克镖，G 扔拉克弹，V 挥砍、头槌")
check(sorted(m.key for m in kit.skills) == sorted(["Anim_PsychoRakkMan_ThrowAtFeet", "Anim_PsychoShared_SignalAttack",
                                                   "Anim_PsychoShared_SignalWarcry", "Anim_PsychoRakkMan_ThrowRakkarangSide"]),
      "F 轮流：烟雾弹隐身、指挥进攻、战吼、侧身扔拉克镖")
frame(b)
check(attacks._summon(kit.grenade) == ("psychorakkman_throw", "rakkmandrone", 0), "扔拉克弹放出的随从拉克算召唤物")
attacks.reset()

cyl = O("b", CylinderComponent=O("cyl", CollisionRadius=40.0, CollisionHeight=80.0))
check(abs(camera.size_scale(cyl) - 0.8) < 1e-6, "镜头按体型缩放：疯子大小 0.8 倍")
cyl.CylinderComponent.CollisionHeight = 1000.0
check(camera.size_scale(cyl) == camera.SCALE_MAX, "体型再大镜头也有上限")
camera.end(None, None, first_person=False)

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
attacks.reset()
fb.CurrentStance = run
control._sprint_hold(fb, True)
check(fb.CurrentStance is run, "AI 定义里没有追人的冲刺姿态时冲刺键不做事（体型的冲刺姿态动画树不一定认）")


def stance(name, scale, path):
    return O(name, MovementStyle=1, Turns=None, bCanUseTurns=False, bCanUseAimOffsets=False, RotationScale=0.5,
             SpeedScale=scale, _path_name=lambda: path)


def set_stance(ai_path, name, st):
    return O(name, StanceType=st, _path_name=lambda: f"{ai_path}:AIBehaviorProviderDefinition_1.{name}")


sprint_run = stance("Stance_SprintRun", 1.25, "GD_PsychoShared.Anims.Stance_SprintRun")
sprint_baby = stance("Stance_SprintRunBaby", 1.5, "GD_PrimalBeastShared.Anims.Stance_SprintRunBaby")
psycho_ai = "GD_Psycho.Character.AIDef_Psycho"
baby_ai = "GD_PrimalBeastBaby.Character.AIDef_PrimalBeastBaby"
set_stances = [
    set_stance(baby_ai, "Behavior_SetStance_12", sprint_baby),
    set_stance(baby_ai, "Behavior_SetStance_13", sprint_run),
    set_stance(psycho_ai, "Behavior_SetStance_144", sprint_run),
    set_stance("GD_Other.Character.AIDef_Other", "Behavior_SetStance_1", stance("Stance_SprintRun", 9.0, "x")),
]
unrealsdk.find_all = lambda cls, exact=True: iter(set_stances if cls == "Behavior_SetStance" else [])
fb.AIClass = O("ac", AIDef=O("AIDef_Psycho", _path_name=lambda: psycho_ai))
control._run_fast = None
check(control.ai_sprint_stance(fb) is sprint_run, "找到原版 AI 追人时换的冲刺姿态（只认这只敌人 AI 定义下的）")
fb.OverrideStance, fb.base_stance = None, fb.CurrentStance


def fb_set_stance(st):
    """游戏的 SetStance：体型默认之外的姿态记在覆盖姿态上，覆盖姿态在就压着默认姿态。"""
    if st in (sprint_run, sprint_baby):
        fb.OverrideStance = st
    else:
        fb.base_stance = st
    fb.CurrentStance = fb.OverrideStance or fb.base_stance
    return True


def fb_clear_stance():
    fb.OverrideStance = None
    fb.CurrentStance = fb.base_stance


fb.SetStance, fb.ClearStance = fb_set_stance, fb_clear_stance
control._sprint_hold(fb, True)
check(fb.CurrentStance is sprint_run and abs(control.native_speed(fb) - 312.5) < 1e-6,
      "疯子按住冲刺键换原版的 Stance_SprintRun，速度照它的系数 ×1.25")
check(sprint_run.bCanUseAimOffsets is False and sprint_run.RotationScale == 1.0,
      "冲刺姿态只改转身方式，上半身瞄准照原版关着")
control._sprint_hold(fb, False)
check(fb.CurrentStance is run and fb.OverrideStance is None and control._stance_hold is None,
      "松开冲刺键清掉覆盖姿态，回战斗姿态")
fb.SetStance = lambda st: setattr(fb, "CurrentStance", st)
del fb.OverrideStance, fb.ClearStance
fb.AIClass = O("ac", AIDef=O("AIDef_PrimalBeastBaby", _path_name=lambda: baby_ai))
control._run_fast = None
check(control.ai_sprint_stance(fb) is sprint_baby, "霸王猿幼崽用幼崽版冲刺姿态")
del fb.AIClass
control._run_fast = None
control.restore_stances()
check(sprint_run.bCanUseAimOffsets is False and sprint_run.RotationScale == 0.5, "变回玩家时冲刺姿态还原")
charge = O("Stance_SprintCharge", MovementStyle=0, Turns=None, bCanUseTurns=False, bCanUseAimOffsets=False, RotationScale=0.5,
           SpeedScale=1.6, _path_name=lambda: "GD_MarauderShared.Anims.Stance_SprintCharge")
fb.CurrentStance = charge
attacks._mode = True
control._combat_stance(fb, force=True)
check(fb.CurrentStance is charge and charge.RotationScale == 1.0, "冲锋模式的姿态不去换，只改转身方式让身体跟准星")
control._sprint_hold(fb, True)
check(fb.CurrentStance is charge, "冲锋模式里冲刺键不换姿态")
attacks._mode = False
control.restore_stances()
check(charge.RotationScale == 0.5, "变回玩家时冲锋姿态也还原")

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

# --- 仇恨：敌人的目标是藏在身体里的玩家本体，身体打的伤害记成玩家打的 ---
from become_enemies import aggro  # noqa: E402

player_side, bandit = O("Allegiance_Player"), O("Allegiance_Bandit")
regs = []
ab = O("body", Allegiance=bandit)
ab.SetAllegiance = lambda a: setattr(ab, "Allegiance", a)
ab.Behavior_RegisterTargetable = lambda bUnregister: regs.append((bUnregister, ab.Allegiance))
aggro._guard(O("player", Allegiance=player_side), ab)
check(ab.Allegiance is player_side and regs == [(True, bandit)],
      "身体阵营被改回去：退出可瞄准名单、改回玩家阵营，不再登记（目标只留玩家本体）")
regs.clear()
aggro._guard(O("player", Allegiance=player_side), ab)
check(regs == [], "阵营没变就不动")
aggro.unlist(ab)
check(regs == [(True, player_side)], "摘掉控制器后身体退出可瞄准名单")
pregs = []
lp = O("player", Behavior_RegisterTargetable=lambda bUnregister: pregs.append(bUnregister))
aggro.list_player(lp)
check(pregs == [True, False], "玩家本体留在可瞄准名单：先退再登，名单里只有一份")

told = []
pp = O("player")
victim = O("enemy", Class=O("WillowAIPawn"), Controller=O(
    "mind",
    NotifyShotAtBy=lambda ShootingPawn: told.append(("shot", ShootingPawn)),
    NotifyAttackedBy=lambda Attacker, bDamaged: told.append(("attacked", Attacker, bDamaged)),
    AddHitTargetRecord=lambda HitByPawn, flNewDamage, NewHitLocation: told.append(("hit", HitByPawn, flNewDamage)),
))
aggro.reset()
aggro.credit(pp, victim, O("args", InstigatedBy=None, Damage=30.0, HitLocation=None))
check(told == [("hit", pp, 30.0), ("shot", pp), ("attacked", pp, True)],
      f"摘掉控制器时开枪打中敌人：照原版受击记成玩家本体打的（{told}）")
told.clear()
aggro.credit(pp, victim, O("args", InstigatedBy=O("mind", Pawn=ab), Damage=20.0, HitLocation=None))
check(told == [("hit", pp, 20.0)], f"0.25 秒内再打中：伤害照记，“被谁打了”不连发（{told}）")
told.clear()
aggro.credit(pp, victim, O("args", InstigatedBy=O("pc", Pawn=pp), Damage=30.0, HitLocation=None))
check(told == [], "伤害来源本来就是玩家：交给游戏自己记，不重复记")
told.clear()
aggro.tick(pp, O("body", Allegiance=player_side, Location=V(), CylinderComponent=O("c", CollisionHeight=50.0)), 0.3)
aggro.credit(pp, victim, O("args", InstigatedBy=None, Damage=5.0, HitLocation=None))
check(told == [("hit", pp, 5.0), ("shot", pp), ("attacked", pp, True)], f"过了 0.25 秒再打中会再通知（{told}）")

logged = []
real_log, real_is_a = aggro.log, aggro.is_a
aggro.log = logged.append
aggro.is_a = lambda obj, cls: cls == "WillowAIPawn"


def enemy(name, x, target=None, enemy_of_body=True, broken=False):
    mind = O("mind", IsEnemy=lambda obj: enemy_of_body, GetCurrentTarget=lambda: target)
    e = O(name, Location=V(x), Health=0.0 if broken else 100.0, bDeleteMe=False, Controller=mind, NextPawn=None)
    if broken:
        del e.Health
    return e


chain = [enemy("e1", 100.0, ab), enemy("e2", 200.0, pp), enemy("e3", 300.0), enemy("e4", 400.0, enemy_of_body=False),
         enemy("bad", 500.0, broken=True), enemy("far", 99999.0, ab)]
for a, nxt in zip(chain, chain[1:]):
    a.NextPawn = nxt
ab.Location, ab.bDeleteMe, ab.NextPawn = V(), False, None
ab.WorldInfo = O("wi", PawnList=chain[0])
aggro.reset()
aggro._diagnose(pp, ab)
check(len(logged) == 1 and "玩家 1，身体 1，没目标 1，不当玩家是敌人 1" in logged[0] and "角色列表 6 个" in logged[0],
      f"仇恨诊断：一个角色读出错也接着数后面的（{logged}）")
ab.WorldInfo = O("wi", PawnList=None)
aggro._diagnose(pp, ab)
check(len(logged) == 2 and "没有敌人" in logged[1], "附近没敌人也记一行")
aggro.log, aggro.is_a = real_log, real_is_a


def mesh(hidden):
    m = O("mesh", HiddenGame=hidden, CollideActors=True, BlockActors=False)
    m.SetHidden = lambda h: setattr(m, "HiddenGame", h)

    def set_col(NewCollideActors, NewBlockActors):
        m.CollideActors, m.BlockActors = NewCollideActors, NewBlockActors

    m.SetActorCollision = set_col
    return m


body.session = body.Session("r", "l")
gun = O("gun", bHidden=False)
gun.SetHidden = lambda h: setattr(gun, "bHidden", h)
hair, gone = mesh(False), mesh(True)
hp_ = O("player", bHidden=True, Mesh=mesh(True), Arms=mesh(False), HeadMesh=mesh(False), Weapon=gun)
hp_.Mesh.Attachments = [O("a", Component=hair), O("a", Component=gone)]
hp_.SetHidden = lambda h: setattr(hp_, "bHidden", h)
body._set_hidden(hp_, True)
check(not hp_.bHidden and hp_.Mesh.HiddenGame and hp_.Arms.HiddenGame and hp_.HeadMesh.HiddenGame and gun.bHidden
      and hair.HiddenGame, "藏玩家：角色本身不隐藏（不然原生寻敌当它隐藏），模型、挂件和武器藏起")
hp_.Mesh.HiddenGame = False
body._set_hidden(hp_, True)
check(hp_.Mesh.HiddenGame, "模型被游戏放出来了，下一帧再藏")
body._set_hidden(hp_, False)
check(not hp_.bHidden and hp_.Mesh.HiddenGame and not hp_.Arms.HiddenGame and not hp_.HeadMesh.HiddenGame and not gun.bHidden
      and not hair.HiddenGame and gone.HiddenGame,
      "放出玩家：模型按变身前的样子还原（原本就藏着的身体、挂件还藏着）")
body._set_hidden(hp_, True)
check(not hp_.Mesh.CollideActors and not hp_.Arms.CollideActors, "藏玩家时关掉模型碰撞，敌人的子弹打在身体上")
body._set_hidden(hp_, False)
check(hp_.Mesh.CollideActors and hp_.Arms.CollideActors and not hp_.Mesh.BlockActors, "放出玩家时模型碰撞按原样恢复")
body.session = None

# --- 血条盾条显示身体的 ---
from become_enemies import hud  # noqa: E402


def pool(now, top, base=None):
    return O("pool", CurrentValue=now, MaxValue=top, LastCurrentValue=now, LastMaxValue=top, RegenerationDisabled=0,
             RegenerationDisabledBaseValue=0, MaxValueBaseValue=top if base is None else base)


hpool, spool = pool(300.0, 300.0), pool(120.0, 150.0)
hpl = O("player", HealthPool=O("ref", Data=hpool), ShieldArmor=O("ref", Data=spool))
hb = O("body", GetHealth=lambda: 20.0, GetMaxHealth=lambda: 29.0, GetShieldStrength=lambda: 0.0, GetMaxShieldStrength=lambda: 0.0)
hs = O("s", downed=False, dead=False)
hud.tick(hpl, hb, hs)
check((hpool.CurrentValue, hpool.MaxValue, spool.CurrentValue, spool.MaxValue) == (20.0, 29.0, 0.0, 0.0)
      and (spool.LastCurrentValue, spool.LastMaxValue) == (0.0, 0.0) and spool.RegenerationDisabled == 1,
      "身体没盾：玩家护盾写成 0/0，上一帧的值也写 0，关掉护盾回复")
spool.CurrentValue = 5.0
hud.tick(hpl, hb, hs, 0.1)
check(spool.CurrentValue == 0.0 and spool.RegenerationDisabled == 1, "护盾被游戏改了：照样写回 0，记一次")
shield_body = O("body", GetHealth=lambda: 20.0, GetMaxHealth=lambda: 29.0, GetShieldStrength=lambda: 0.0,
                GetMaxShieldStrength=lambda: 40.0)
hud.tick(hpl, shield_body, hs)
check((spool.CurrentValue, spool.MaxValue) == (0.0, 40.0) and spool.RegenerationDisabled == 1
      and hpool.RegenerationDisabled == 1 and hpool.RegenerationDisabledBaseValue == 1,
      "身体有盾：盾条照抄身体的护盾，打空就是 0；玩家自己的血盾回复连底数一起关着")
hud.tick(hpl, hb, hs)
hud.release(hpl)
check((spool.CurrentValue, spool.MaxValue) == (120.0, 150.0) and spool.RegenerationDisabled == 0
      and spool.RegenerationDisabledBaseValue == 0 and hpool.RegenerationDisabled == 0
      and (spool.LastCurrentValue, spool.LastMaxValue) == (120.0, 150.0) and spool.MaxValueBaseValue == 150.0
      and (hpool.CurrentValue, hpool.MaxValue) == (300.0, 300.0), "变回：护盾、血量、回复、上限底数都还原")
hud.tick(hpl, hb, hs)
hs.downed = True
hpool.CurrentValue = 0.0
hud.tick(hpl, hb, hs)
check(hpool.CurrentValue == 0.0, "为生存而战期间不改玩家的血量")
hud.release(hpl, keep_current=True)
check(hpool.MaxValue == 300.0 and hpool.CurrentValue == 0.0 and spool.MaxValue == 150.0, "倒地时变回：只还原上限，当前值交给原版")
hs.downed = False
hud.tick(hpl, hb, hs)
hud.release(hpl)
check((hpool.CurrentValue, hpool.MaxValue, spool.CurrentValue, spool.MaxValue) == (0.0, 300.0, 0.0, 150.0)
      and spool.RegenerationDisabled == 0, "重新记下的是当时玩家自己的数值")
hpool.CurrentValue, hpool.MaxValue, spool.CurrentValue, spool.MaxValue = 300.0, 300.0, 120.0, 150.0
hud.tick(hpl, hb, hs)
hud.release(hpl)
check((hpool.CurrentValue, hpool.MaxValue, spool.CurrentValue, spool.MaxValue) == (300.0, 300.0, 120.0, 150.0),
      "变回玩家：血量护盾还原成变身前的")

# 游戏按底数和加成重算上限：血量 = 底数 × 1.29，护盾 = (底数 + 装备的 111) × 1.2
gh, gs = pool(129.0, 129.0, 100.0), pool(133.2, 133.2, 0.0)
gpl = O("player", HealthPool=O("ref", Data=gh), ShieldArmor=O("ref", Data=gs))


def recompute():
    gh.MaxValue = gh.MaxValueBaseValue * 1.29
    gs.MaxValue = max(0.0, (gs.MaxValueBaseValue + 111.0) * 1.2)
    gh.CurrentValue = min(gh.CurrentValue, gh.MaxValue)
    gs.CurrentValue = min(gs.CurrentValue, gs.MaxValue)


big = O("body", GetHealth=lambda: 500.0, GetMaxHealth=lambda: 927.0, GetShieldStrength=lambda: 0.0, GetMaxShieldStrength=lambda: 0.0)
for _ in range(6):
    hud.tick(gpl, big, hs)
    recompute()
check(abs(gh.MaxValue - 927.0) < 1.0 and abs(gs.MaxValue) < 1.0 and gs.RegenerationDisabledBaseValue == 1,
      f"游戏重算上限几次后，底数修到重算结果就是身体的（血 {gh.MaxValue:.1f}，盾 {gs.MaxValue:.1f}）")
hud.release(gpl)
recompute()
check((gh.MaxValueBaseValue, gs.MaxValueBaseValue) == (100.0, 0.0) and abs(gh.MaxValue - 129.0) < 0.01
      and abs(gs.MaxValue - 133.2) < 0.01, "变回后底数还原，重算出来是玩家自己的上限")

aggro._records.clear()
rec_me = O("player", Location=O("v", X=0.0, Y=0.0, Z=100.0))
aggro._read_record(O("mind", GetCurrentTargetInfo=lambda _r: (True, O(
    "rec", bCanFireAt=0, bCanSeeOrHearTarget=True, MyExposureToTarget=0.5, TargetExposureToMe=0.25, Exposure=2,
    CoverExposure=0, ThreatLevel=1, WeaponDotToTarget=0.9, DotTargetFacing=0.5, DotFromTarget=0.8, bTargetLost=False,
    LastKnownLocation=O("v", X=30.0, Y=40.0, Z=100.0), GetTargetLocation=lambda: O("v", X=0.0, Y=0.0, Z=70.0)))),
    rec_me, (0.0, 0.0, 0.0))
rtext = aggro._record_text()
check("能开火 0、看得见 1、跟丢 0" in rtext and "枪口对准 0.90" in rtext and "记忆位置偏 50" in rtext and "等级 201" in rtext
      and "瞄准点离中心 70" in rtext,
      f"诊断读出敌人对玩家的开火、可见、枪口、记忆位置和瞄准点（{rtext}）")
aggro._records.clear()
aggro._read_record(O("mind", GetCurrentTargetInfo=lambda _r: (True, O(
    "rec", bCanFireAt=1, bCanSeeOrHearTarget=True, MyExposureToTarget=0.0, TargetExposureToMe=1.0))), rec_me, (0.0, 0.0, 0.0))
check("能开火 1" in aggro._record_text() and "等级 -1-1-1" in aggro._record_text(),
      "目标记录缺字段时照样记下有的那些")
check("偏 0 度" in aggro._facing(O("p", Rotation=O("r", Yaw=65000), Controller=O("c", Rotation=O("r", Yaw=65000)))),
      "本体朝向和镜头一致时偏 0 度")
check("偏 90 度" in aggro._facing(O("p", Rotation=O("r", Yaw=16384), Controller=O("c", Rotation=O("r", Yaw=0)))),
      "本体朝向比镜头偏 90 度")


from become_enemies.util import forward as _fwd, look_rot as _look  # noqa: E402

ap = O("player", Location=O("v", X=0.0, Y=0.0, Z=100.0))
ab = O("body", Location=O("v", X=0.0, Y=0.0, Z=0.0), GetTargetableLocation=lambda: O("v", X=0.0, Y=0.0, Z=10.0),
       CylinderComponent=O("cyl", CollisionRadius=40.0, CollisionHeight=80.0))
a_target = [ap]
amind = O("mind", GetCurrentTarget=lambda: a_target[0],
          GetCurrentTargetInfo=lambda _r: (True, O("rec", GetTargetLocation=lambda: O("v", X=0.0, Y=0.0, Z=110.0))))
aenemy = O("enemy", Controller=amind)
astart = O("v", X=1000.0, Y=0.0, Z=10.0)
native_calls = []


def _native(start):
    native_calls.append(start)
    return _look((1000.0, 0.0, 10.0), (0.0, 50.0, 110.0))


aweapon = O("weapon", Instigator=aenemy, GetAdjustedAim=_native)
aggro._take_stats()
got = aggro.enemy_aim(aweapon, astart, ap, ab)
d = _fwd(got)
k = -1000.0 / d[0]
hit = (1000.0 + d[0] * k, d[1] * k, 10.0 + d[2] * k)
check(len(native_calls) == 1 and abs(hit[1] - 50.0) < 3.0 and abs(hit[2] - 10.0) < 3.0,
      f"敌人开枪：原版弹道偏离瞄准点 50，套到身体上同样偏 50（落点 {hit[1]:.1f}, {hit[2]:.1f}）")
stats = aggro._take_stats()
check("开枪 1 次" in stats and "离身体平均 100" in stats, f"开枪统计记下次数和原版瞄准点离身体多远（{stats}）")
a_target[0] = O("other")
check(aggro.enemy_aim(aweapon, astart, ap, ab) is None and len(native_calls) == 1, "敌人没盯着玩家本体时照原版打")
a_target[0] = ap
check(aggro.enemy_aim(O("w", Instigator=ab), astart, ap, ab) is None, "身体自己的枪不归这里管")
aggro._in_aim = True
check(aggro.enemy_aim(aweapon, astart, ap, ab) is None, "算原版弹道时再进来直接交给游戏，不会套娃")
aggro._in_aim = False
far_body = O("body", Location=O("v", X=0.0, Y=0.0, Z=0.0), GetTargetableLocation=lambda: O("v", X=0.0, Y=0.0, Z=900.0),
             CylinderComponent=O("cyl", CollisionRadius=40.0, CollisionHeight=80.0))
check(aggro._body_point(far_body) == (0.0, 0.0, 0.0), "可瞄准位置跑出身体就瞄身体中心")
aggro.note_follow(True)
aggro.note_follow(False)
check("直接写位置 1/2 帧" in aggro._take_stats(), "记下本体有几帧是直接写的位置")
check("离本体 30" in aggro._mesh_gap(O("p", Location=O("v", X=0.0, Y=0.0, Z=0.0),
                                        Mesh=O("m", GetPosition=lambda: O("v", X=0.0, Y=0.0, Z=-30.0)))),
      "量出本体模型离本体多远")


print("\nFAILS:", len(fails))
sys.exit(1 if fails else 0)
