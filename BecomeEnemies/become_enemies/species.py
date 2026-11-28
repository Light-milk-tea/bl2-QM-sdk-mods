"""能变身的敌人种类。只有表里的敌人才掉圣物；每种写明怎么认、找不到定义时读哪些包、哪些动作不给玩家用。"""

from __future__ import annotations

from unrealsdk.unreal import UObject


class Species:
    def __init__(
        self,
        key: str,
        name: str,
        words: tuple[str, ...],
        packages: tuple[str, ...],
        fallback: str = "",
        skip: tuple[str, ...] = (),
        moves: tuple[tuple[str, str], ...] = (),
        exclude: tuple[str, ...] = (),
        only: tuple[tuple[str, str], ...] = (),
        roles: tuple[tuple[str, str], ...] = (),
        mode: tuple[str, str, str, str] | None = None,
        flies: bool = False,
        sprint: bool = False,
        swoop: str = "",
        order: tuple[str, ...] = (),
        moving: tuple[tuple[str, str], ...] = (),
        loops: tuple[tuple[str, str], ...] = (),
        mode_key: str = "skill",
        auto: str = "",
        fixed: bool = False,
        mode_anims: tuple[tuple[str, str, str], ...] = (),
        summons: tuple[tuple[str, str, int], ...] = (),
        swoops: tuple[tuple[str, str, str], ...] = (),
    ) -> None:
        self.key = key
        self.name = name
        # 平衡定义名（去掉 PawnBalance_）里含这些词就是这种敌人，含 exclude 里的词就不是，不分大小写
        self.words = tuple(w.lower() for w in words)
        self.exclude = tuple(w.lower() for w in exclude)
        # 当前地图里没有它的定义时读入的包；掉落时所在地图的包另外记着，也会去试
        self.packages = packages
        # 哪个包里都找不到时改用的平衡定义（只对同一种敌人有意义）
        self.fallback = fallback
        # 动画名里含这些词的动作不给玩家用：原版只在特定场合放，平地上放不出来
        self.skip = tuple(w.lower() for w in skip)
        # (动画词, 平衡词)：动画名含前者的动作，只有平衡定义名含后者的敌人才用（例如只有熔渣疯子吐熔渣）
        self.only = tuple((a.lower(), b.lower()) for a, b in only)
        # (动画词, 用途)：先于通用规则决定动作放在哪个键，用途是 grenade / ranged / melee / explode
        self.roles = tuple((w.lower(), r) for w, r in roles)
        # (进入动画词, 退出动画词, 模式招动画词, 模式名)：按 mode_key 在两种模式间切换，模式里换一套招、不能开枪。
        # 退出词为空的是回不去的模式
        self.mode = tuple(w.lower() for w in mode[:3]) + (mode[3],) if mode else None
        self.mode_key = mode_key
        # 不由玩家切的模式：名字含这个词的受击部位被打掉（血量归零）时，照原版自动播进入动作
        self.auto = auto.lower()
        # 进出模式的动作不在 AI 定义里（打谷兽钻地由 AI 树直接放）：(平衡词, 进入动画路径, 退出动画路径)，
        # 平衡定义名含平衡词的用这一组，平衡词为空的谁都能用
        self.mode_anims = tuple((w.lower(), a, b) for w, a, b in mode_anims)
        # 在地面上不能走（打谷兽、触手）：只能转身；进了模式（钻在地里）才能移动
        self.fixed = fixed
        # 一直在飞：生成后就进入飞行，不能降落，空格 / C 调高度
        self.flies = flies
        # 原版 AI 追人时会换冲刺姿态（AI 定义里 Behavior_SetStance 换上 Stance_SprintRun）：按住冲刺键换上它
        self.sprint = sprint
        # 有好几种俯冲时用哪一种（动作的事件名）
        self.swoop = swoop
        # 远程招的先后（决定左键、右键、G）：动画名里含靠前的词就排前面
        self.order = tuple(w.lower() for w in order)
        # (跑动版动画词, 站立版动画词)：跑动版并进站立版那一招，移动中按键时放跑动版，不定住身体
        self.moving = tuple((a.lower(), b.lower()) for a, b in moving)
        # (循环动画词, 用途)：循环攻击默认是 F 大招，这里改放 ranged（左右键）/ melee（V）/ grenade（G），这些没有冷却
        self.loops = tuple((w.lower(), r) for w, r in loops)
        # (动画词, 召唤物平衡词, 同时最多几个)：放这一招会召唤出平衡定义名含召唤物平衡词的敌人，0 是不限。
        # 词按顺序认，更具体的写前面
        self.summons = tuple((a.lower(), b.lower(), n) for a, b, n in summons)
        # (俯冲动作的事件名, 用途, 平衡词)：出招时扔东西的俯冲当远程招用；平衡词不空的只给平衡定义名含它的敌人
        self.swoops = tuple((e, r, w.lower()) for e, r, w in swoops)
        # 招式说明：动画名里的关键词 → 说明，先于通用说明
        self.moves = moves


LOADER = Species(
    "loader",
    "装载机",
    ("loader", "jimmy", "pinocchio", "bonehead"),
    ("TundraTrain_Dynamic", "TundraTrain_Combat"),
    fallback="GD_Population_Loader.Balance.PawnBalance_LoaderGUN",
)
PRIMAL_BEAST = Species(
    "primalbeast",
    "霸王猿",
    ("primalbeast",),
    ("Glacial_Dynamic", "SouthernShelf_Dynamic"),
    fallback="GD_Population_PrimalBeast.Balance.PawnBalance_PrimalBeast",
    # 扔冰刺是 Behavior_CombatPerchThrow：只有爬到高处（CombatPerch）时才扔得出来
    skip=("throwspike",),
    sprint=True,
    moves=(("throw", "扔石头（抛物线）"), ("melee", "挥拳")),
)
PSYCHO = Species(
    "psycho",
    "疯子",
    ("psycho", "undertaker", "savagelee", "assassin3", "matchstick", "incinerator", "maddog",
     "fleshstick", "mcnally"),
    ("SouthernShelf_Dynamic", "Frost_Dynamic", "Ice_Dynamic"),
    fallback="GD_Population_Psycho.Balance.PawnBalance_Psycho",
    # 思维锁定版扔雷是被玛雅的 Thoughtlock 控住、替玩家打仗时才扔；钉在背上扔是骑在大块头身上时用
    skip=("thoughtlock", "attachedthrow"),
    # 吐熔渣、熔渣挥砍只给名字里带 slag 的，以及鲜肉棒子、麦克奈利（他俩的平衡定义名不带 slag）
    only=(("infectedvomit", "slag"), ("infectedvomit", "fleshstick"), ("infectedvomit", "mcnally"),
          ("slagmelee", "slag"), ("slagmelee", "fleshstick"), ("slagmelee", "mcnally")),
    loops=(("throwaxe", "ranged"),),
    # 喷火是 Behavior_MeleeAttack（贴身才烧得到），和挥斧一起放 V
    roles=(("firebreath", "melee"), ("suicide", "explode")),
    sprint=True,
    moves=(
        ("throwaxe", "扔斧头"),
        ("throwpipe", "扔铁管"),
        ("throwgrenade", "扔手雷"),
        ("burnzerker", "扔燃烧斧头"),
        ("firebreath", "喷火（近距离）"),
        ("infectedvomit", "吐熔渣（近距离）"),
        ("slagmelee", "熔渣挥砍"),
        ("headbutt", "头槌"),
        ("suicide", "自爆：抱着手雷炸开，本体死亡"),
        ("melee", "挥斧"),
    ),
)
MIDGET = Species(
    "midget",
    "矮人",
    ("midget", "midge", "leprechaun"),
    ("SouthernShelf_Dynamic", "Frost_Dynamic"),
    fallback="GD_Population_Midget.Balance.PawnBalance_MidgetShotgun",
    exclude=("lootmidget", "midgetrat", "midgetgoliath", "nomad"),
    roles=(("maraudershared_throw", "grenade"), ("leprechaun_throw", "grenade")),
    moves=(("maraudershared_throw", "扔手雷"), ("melee", "近战")),
)
MARAUDER = Species(
    "marauder",
    "掠夺者",
    ("marauder", "scavenger", "gettle", "hodunkgrunt", "mickzaford", "mobley", "shirtless",
     "tectorhodunk", "zafordgrunt", "tundrapatrol", "brningredneck", "boom", "mortar",
     "assassin1", "assassin4", "ep6_roland", "ep13_roland", "jimboriding"),
    ("SouthernShelf_Dynamic", "Frost_Dynamic", "Interlude_Dynamic"),
    fallback="GD_Population_Marauder.Balance.PawnBalance_MarauderGrunt",
    # 只挡空降掠夺者。吉姆波的内部名里也有 riding，不能用太宽的 rider
    exclude=("marauderrider", "skagrider", "marauderpsycho"),
    roles=(("maraudershared_throw", "grenade"), ("chargethrow", "grenade"), ("throw", "grenade")),
    loops=(("triplegrenade", "grenade"), ("wristgun", "ranged")),
    mode=("guntocharge", "chargetogun", "charge", "冲锋模式"),
    moves=(
        ("guntocharge", "收枪进入冲锋模式"),
        ("chargetogun", "掏枪回到射击模式"),
        ("chargethrow", "冲锋中扔手雷"),
        ("chargemelee", "冲锋中近战"),
        ("maraudershared_throw", "扔手雷"),
        ("melee", "近战"),
    ),
)
NOMAD = Species(
    "nomad",
    "游牧者",
    # 齐克的内部名是 prospector，鼠人矿工是 prospectorrat，用排除词把鼠人留下
    ("nomad", "bruiser", "badmaw", "flynt", "juggernaught", "mrmercy", "madmike", "prospector",
     "deputy", "sheriff", "marshal", "assassin2"),
    ("Frost_Dynamic", "TundraExpress_Combat", "SouthernShelf_Dynamic"),
    fallback="GD_Population_Nomad.Balance.PawnBalance_Nomad",
    exclude=("prospectorrat", "friedman"),
    # 挥手叫人的 SignalGrenade 名字里有 grenade，不指定就会占掉 G
    roles=(("signal", "skill"), ("warcry", "skill"), ("throw", "grenade")),
    loops=(("grenade", "grenade"), ("loopmelee", "melee"), ("flynt_throw", "grenade")),
    moves=(
        ("signalgrenade", "挥手：叫人扔雷"),
        ("signalcharge", "挥手：叫人冲锋"),
        ("signalattack", "挥手：叫人开火"),
        ("signalformation", "整队"),
        ("throw", "扔手雷"),
        ("melee", "近战"),
        ("warcry", "战吼"),
        ("charge", "冲锋"),
    ),
)
RAKK = Species(
    "rakk",
    "拉克",
    ("rakk", "monstermash2"),
    ("Frost_Dynamic", "Ice_Dynamic", "Fyrestone_Dynamic"),
    fallback="GD_Population_Rakk.Balance.PawnBalance_Rakk",
    exclude=("rakkman", "rakkhive"),
    flies=True,
    # 七种俯冲里只有这一种出招时咬人（Attack 输出播 Anim_Rakk_Melee），别的是编队、佯攻
    swoop="AISeqOp_Action_10",
    moves=(("swoop", "俯冲咬人：冲向准星，离目标 500 以内咬一口"),),
)
BLOODWING = Species(
    "bloodwing",
    "血翼",
    ("bloodwing",),
    ("PandoraPark_Dynamic",),
    fallback="GD_Population_Bloodwing.Balance.PawnBalance_Bloodwing",
    # 地上啄、空中三种吐息、一种会放特殊动作的俯冲。任务里的弱化变异犬名字里有 skag，先被狂暴犬认走
    roles=(("peck", "melee"), ("breath", "ranged"), ("wind", "ranged"), ("shockcharge", "ranged")),
    order=("breathefire", "groundspit", "groundbreath", "corrosive", "shock"),
    swoop="AISeqOp_Action_12",
    moves=(
        ("breathefire", "喷火"),
        ("groundspit", "吐"),
        ("groundbreath", "吐息"),
        ("corrosivewind", "腐蚀风"),
        ("shockcharge", "电击"),
        ("peck", "啄"),
        ("groundtoflight", "起飞"),
        ("flighttoground", "降落"),
        ("swoop", "俯冲"),
    ),
)
SKAG = Species(
    "skag",
    "狂暴犬",
    ("skag", "freewilly", "tumbaa", "poserider"),
    ("Frost_Dynamic", "Ice_Dynamic", "Stockade_Combat"),
    fallback="GD_Population_Skag.Balance.PawnBalance_SkagAdult",
    exclude=("skagrider",),
    # 臭气犬吐东西会生成战利品（Behavior_SpawnItems），原版偶尔吐一次，交给玩家就成了刷装备
    skip=("upchuck",),
    # 舌头鞭和喷吐是 Behavior_MeleeAttack / FireBeam，打得比咬远，放左右键；元素球是投射物。
    # 狂暴犬的动画攻击都没写瞄准方式，名字认不出来会被当成近战
    roles=(("tongue", "ranged"), ("breath", "ranged"), ("ball", "ranged")),
    order=("ball", "spit", "breath", "tongue"),
    moving=(("runtongue", "skagtongue"),),
    moves=(
        ("tongue", "舌头鞭（中距离）"),
        ("acidspit", "吐酸液"),
        ("fireball", "吐火球"),
        ("shockball", "吐电球"),
        ("slagball", "吐熔渣球"),
        ("breathspit", "喷电光束"),
        ("breath", "喷吐（近距离）"),
        ("spit", "吐口水"),
        ("biterun", "扑咬"),
        ("clawmelee", "爪击"),
        ("melee", "咬"),
        ("chargetarget", "冲锋：冲向准星，冲起来和撞到人时各咬一口"),
    ),
)
SPIDERANT = Species(
    "spiderant",
    "蜘蛛蚁",
    ("spiderant", "monstermash1"),
    ("IceCanyon_Combat", "IceCanyon_Dynamic"),
    fallback="GD_Population_SpiderAnt.Balance.PawnBalance_SpiderantSoldier",
    # 边走边射的版本和站着射是同一招
    skip=("abdomenshotm",),
    # 尖叫动画里没挂行为，只触发 AI 事件；砸地、喷火环是打身边一圈的 Behavior_MeleeAttack
    roles=(
        ("shot", "ranged"),
        ("spikethrow", "ranged"),
        ("scream", "skill"),
        ("radius", "skill"),
        ("groundsmash", "skill"),
    ),
    loops=(("abdomenshot", "ranged"),),
    order=("abdomenshot", "spiderantshot", "fireshot", "spike", "web"),
    # 火蜘蛛蚁丢炸弹后钻进地里（隐身），再从地里钻出来
    mode=("burrow_bomb", "bombexit", "burrowed", "钻地"),
    mode_key="jump",
    moves=(
        ("abdomenshotfire", "腹部喷火弹（连发）"),
        ("abdomenshot", "腹部射击（连发）"),
        ("spiderantfireshot", "喷火弹"),
        ("spiderantshot", "腹部射击（单发）"),
        ("spikethrow", "扔尖刺"),
        ("webtangle", "喷网"),
        ("chargescream", "尖叫"),
        ("groundsmash", "砸地：打身边一圈"),
        ("radiuspound", "重砸：打身边一圈"),
        ("radiusfire", "喷火环：烧身边一圈"),
        ("bombexit", "从地里钻出来"),
        ("burrow_bomb", "丢炸弹并钻进地里"),
        ("clawsmash", "双钳重砸"),
        ("clawfireboth", "双钳火击"),
        ("clawfire", "火钳"),
        ("claw", "钳击"),
        ("chargetarget", "冲锋：冲向准星"),
    ),
)
GOLIATH = Species(
    "goliath",
    "巨人",
    ("goliath", "smashhead"),
    ("IceCanyon_Combat",),
    fallback="GD_Population_Goliath.Balance.PawnBalance_Goliath",
    # 头盔被打掉后变身（Flag_Rage），之后扔掉枪，换一套狂暴近战
    mode=("transform", "", "rage", "狂暴"),
    auto="helmet",
    roles=(("rageradius", "skill"),),
    moves=(
        ("transform", "头盔被打掉后变身狂暴"),
        ("ragemelee", "狂暴挥拳"),
        ("rageradius", "狂暴砸地：打身边一圈"),
        ("melee", "挥拳"),
    ),
)
STALKER = Species(
    "stalker",
    "潜猎者",
    ("stalker", "henry", "smagal"),
    ("Grass_Dynamic", "Outwash_Dynamic", "Grass_Combat"),
    fallback="GD_Population_Stalker.Balance.PawnBalance_StalkerNeedle",
    # 隐身是身体自己按护盾状态做的（WillowPawn.ShouldCloak），不是招式
    roles=(("spike", "ranged"), ("quills", "ranged")),
    order=("spikethrow", "slagspike", "spikeshotgun", "quills"),
    moves=(
        ("spikeshotgun", "散射尖刺"),
        ("quills", "尖刺齐射"),
        ("slagspike", "扔熔渣尖刺"),
        ("spikethrow", "扔尖刺"),
        ("slagtailswipe", "熔渣甩尾"),
        ("tailswipe", "甩尾"),
        ("leapbite", "扑咬"),
        ("shadowclaw", "暗影爪"),
    ),
)
_BURROW = "GD_ThresherShared.Anims.Anim_Thresher{}_Burrow_{}"
THRESHER = Species(
    "thresher",
    "打谷兽",
    ("thresher", "slappy"),
    ("CraterLake_Combat", "CreatureSlaughter_Dynamic", "Grass_Dynamic", "Outwash_Dynamic"),
    fallback="GD_Population_Thresher.Balance.PawnBalance_Thresher",
    # 斯拉皮的拍击触角名字里也有 slappy，那是触手
    exclude=("tentacle",),
    # 吼叫的动画里没挂行为，只触发 AI 事件；砸地 1.16 秒打身边一圈
    roles=(("roar", "skill"), ("slam", "skill"), ("shoot", "ranged")),
    loops=(("threshershoot", "ranged"),),
    order=("shoot",),
    fixed=True,
    # 钻进去：立起 Flag_Burrowed、隐身；钻出来：1.58 秒爆炸伤人
    mode=("burrow_enter", "burrow_exit", "burrowed", "钻地"),
    mode_key="jump",
    mode_anims=(
        ("badassfire", _BURROW.format("Fire", "Enter2"), _BURROW.format("Fire", "Exit2")),
        ("", _BURROW.format("Shared", "Enter1"), _BURROW.format("Shared", "Exit1")),
    ),
    moves=(
        ("burrow_enter", "钻进地里（隐身，可以移动）"),
        ("burrow_exit", "钻出地面：出土时炸开伤人"),
        ("roar", "吼叫"),
        ("slam", "砸地：打身边一圈"),
        ("fireshoot", "喷火球"),
        ("slagshoot", "喷熔渣"),
        ("shoot", "喷射"),
        ("tentacle", "触手连击"),
        ("vibrate", "震动"),
        ("stretch", "伸长鞭打"),
        ("melee", "鞭打"),
    ),
)
TENTACLE = Species(
    "tentacle",
    "触手",
    ("tentacle",),
    ("CraterLake_Combat", "CreatureSlaughter_Dynamic", "Grass_Dynamic", "Outwash_Dynamic"),
    fallback="GD_Population_Thresher.Balance.PawnBalance_TentacleA",
    # 长回手里的石头（扔石头之后），放 F
    roles=(("regen", "skill"),),
    fixed=True,
    moves=(
        ("fireball", "喷火球"),
        ("throwrock", "扔石头"),
        ("shoot", "喷射"),
        ("regen", "长回石头"),
        ("melee", "鞭打"),
    ),
)
HYPERION_SOLDIER = Species(
    "hyperionsoldier",
    "亥伯龙士兵",
    ("hyperionsoldier",),
    ("Fyrestone_Combat", "Ash_Combat", "Stockade_Combat"),
    fallback="GD_Population_Engineer.Balance.PawnBalance_HyperionSoldier",
    exclude=("turret",),
    roles=(("throwturret", "skill"), ("engineershared_throw", "grenade")),
    # 扔出去的炮台落地展开；原版扔完立起 Flag_TurretDeployed，炮台还在就不再扔
    summons=(("throwturret", "turret", 1),),
    moves=(
        ("throwturret", "扔炮台：落地展开成自动炮台（同时只有一个）"),
        ("engineershared_throw", "扔手雷"),
        ("melee", "近战"),
    ),
)
BLACKOPS = Species(
    "blackops",
    "黑衣人",
    ("blackops",),
    ("HyperionCity_Dynamic", "FinalBossAscent_Combat"),
    fallback="GD_Population_Engineer.Balance.PawnBalance_BlackOps",
    roles=(("throw", "grenade"),),
    moves=(("throw", "扔手雷"), ("melee", "近战")),
)
INFILTRATOR = Species(
    "infiltrator",
    "渗入者",
    ("infiltrator",),
    ("FinalBossAscent_Combat",),
    fallback="GD_Population_Engineer.Balance.PawnBalance_HyperionInfiltrator",
    moves=(("melee", "近战"),),
)
HAWK = Species(
    "hawk",
    "猎鹰",
    ("hawk",),
    ("FinalBossAscent_Combat",),
    fallback="GD_Population_Engineer.Balance.PawnBalance_HyperionHawk",
    # 精神锁手雷和普通手雷会合成同一招，G 只放先加进去的那下
    skip=("thoughtlock",),
    roles=(("grenade", "grenade"),),
    flies=True,
    moves=(("grenade", "扔手雷"), ("melee", "近战"), ("swoop", "俯冲")),
)
ENGINEER = Species(
    "engineer",
    "工程师",
    ("engineer", "foreman", "djhyperion", "requisitionofficer"),
    ("Fyrestone_Combat", "HyperionCity_Combat", "HyperionCity_Dynamic"),
    fallback="GD_Population_Engineer.Balance.PawnBalance_Engineer",
    # 鼠人劫财侏儒归鼠人，流窜犯劫财侏儒归游牧者。工头的炮台仍是炮台
    exclude=("lootmidget_rat", "lootmidget_nomad", "turret"),
    # 机械臂工程师：肩炮每轮射三发，电焊是贴近的光束，锤击是近战连打；抓起地上的石块扔出去
    roles=(("engineershared_throw", "grenade"), ("engineerarmsshared_throw", "grenade"),
           ("djhyperion_throw", "grenade"), ("travelingsalesman_throw", "grenade"),
           ("sonicblast", "ranged")),
    loops=(("shouldergun", "ranged"), ("arcweld", "ranged"), ("hammer", "melee")),
    order=("shouldergun", "arcweld"),
    moves=(
        ("shouldergun", "肩炮（每轮三发）"),
        ("arcweld", "电焊光束（近距离）"),
        ("hammer", "锤击连打"),
        ("engineerarmsshared_throw", "抓起石块扔出去"),
        ("engineershared_throw", "扔手雷"),
        ("melee", "近战"),
    ),
)
CONSTRUCTOR = Species(
    "constructor",
    "建造者",
    ("constructor",),
    ("Grass_Combat", "DamTop_Combat", "Fyrestone_Combat"),
    fallback="GD_Population_Constructor.Balance.PawnBalance_Constructor",
    exclude=("turret", "laserstatue", "roland", "willhelm"),
    # 砸地是 Behavior_MeleeAttack 打身边一圈；激光挂在 AI 事件的循环输出上
    roles=(("groundblast", "melee"),),
    loops=(("laser", "ranged"), ("mortar", "ranged"), ("bigmissile", "grenade")),
    order=("laser", "mortar"),
    # 炮台是前后两个（Flag_TurretCurrentlySpawned / Flag_RearTurretCurrentlySpawned）
    summons=(("drone_spawn", "probe", 0), ("constructor_turret", "turret", 2), ("spawn", "loader", 0)),
    moves=(
        ("laser", "激光（连续五轮）"),
        ("mortar", "迫击火箭齐射"),
        ("bigmissile", "大导弹"),
        ("constructor_turret", "造炮台（前后各一个）"),
        ("spawn3", "一次造三台装载机"),
        ("drone_spawn", "造勘测机"),
        ("spawn", "造装载机"),
        ("groundblast", "砸地：打身边一圈"),
    ),
)
TURRET = Species(
    "turret",
    "炮台",
    ("turret", "autocannon"),
    ("Grass_Combat", "HyperionCity_Dynamic", "Ash_Combat", "CraterLake_Combat",
     "FinalBossAscent_Combat", "VOGChamber_Combat", "TundraExpress_Dynamic"),
    fallback="GD_Population_Turret.Balance.PawnBalance_Hyperion_TurretGun",
    # 巨人和大型装载机的炮台名字里也有 turret，它们各自归类；罗兰炮台是玩家技能
    exclude=("goliath", "loader", "roland"),
    fixed=True,
    moves=(("shoot", "开火"),),
)
PROBE = Species(
    "probe",
    "勘测机",
    ("probe",),
    ("Fyrestone_Combat", "DamTop_Combat"),
    fallback="GD_Population_Probe.Balance.PawnBalance_ProbeRepair",
    flies=True,
    # 勘测机自己的攻击只有俯冲时扔电浆球：单发的谁都用，三连发的是精英版的电浆球。
    # 绕着目标扫（Action_SweepAttack）只是走位；支援模式和 DeathTrap 是给盟友接修理 / 护盾光束
    swoops=(("AISeqOp_Action_13", "ranged", ""), ("AISeqOp_Action_4", "ranged", "badass")),
    moves=(
        ("swoop_aiseqop_action_13", "俯冲射电浆球"),
        ("swoop_aiseqop_action_4", "俯冲连射三颗电浆球"),
    ),
)
CRYSTALISK = Species(
    "crystalisk",
    "晶石兽",
    ("crystalisk", "blue"),
    ("Fridge_Combat", "Caverns_Dynamic", "Boss_Volcano_Combat_Monster"),
    fallback="GD_Population_Crystalisk.Balance.PawnBalance_CrystaliskExplosive",
    # 范围踩踏三次 Behavior_MeleeAttack 打身边一圈；远程（Shoot1/2）、扔晶体都是投射物，动作没写瞄准方式
    roles=(("meleeaoe", "skill"), ("_ranged", "ranged"), ("crystallaunch", "ranged"), ("crystaliskmini_explode", "explode")),
    order=("_ranged", "crystallaunch"),
    moves=(
        ("meleeaoe", "范围踩踏：连踩三下，打身边一圈"),
        ("_ranged", "射晶体"),
        ("crystallaunch", "扔大晶体"),
        ("crystaliskmini_explode", "自爆"),
        ("volatilecrystalisk_melee", "踩踏（腿上的晶体跟着爆开）"),
        ("melee", "踩踏"),
    ),
)
BUGMORPH = Species(
    "bugmorph",
    "异变虫",
    ("bugmorph",),
    ("TundraExpress_Combat", "CreatureSlaughter_Dynamic"),
    fallback="GD_Population_BugMorph.Balance.PawnBalance_BugMorph",
    exclude=("raid",),
    # 蜕变（结茧再孵出下一阶段）会换成另一只敌人，先不给玩家用
    skip=("transform",),
    moves=(
        ("spit", "吐酸液"),
        ("sting", "蛰刺"),
        ("bite", "咬"),
        ("chargetarget", "冲锋：冲向准星"),
    ),
)
CREEPER = Species(
    "creeper",
    "爬行者",
    ("creeper",),
    # 定义只在腐蚀洞穴的地图本体（Caverns_P）里，地图本体不能在别的地图读入：只能在腐蚀洞穴变身
    (),
    fallback="GD_Population_Creeper.Balance.PawnBalance_Creeper",
    # 收尾时 Behavior_Kill 杀死自己
    roles=(("blowup", "explode"),),
    moves=(("blowup", "自爆：本体死亡"),),
)
RAT = Species(
    "rat",
    "鼠人",
    # 名字里只有 rat 太宽（IncineratorVanya、Pirate 都含 rat），逐个写
    ("rattunnel", "ratlab", "ratplague", "ratrider", "ratthief", "midgetrat", "prospectorrat",
     "rateasteregg", "laney", "lootmidget_rat", "dan", "ralph", "mick", "lee"),
    ("Dam_Combat", "Grass_Lynchwood_Combat", "BanditSlaughter_Combat"),
    fallback="GD_Population_Rat.Balance.PawnBalance_RatTunnel",
    # 里奥的内部名就是 lee，近战分身的 melee 里也含这三字
    exclude=("melee",),
    # 窃贼鼠钻地藏钱：8 秒后改自己的背包，是逃跑用的
    skip=("burrowmoney",),
    # 冲锋中扔手雷和掠夺者一样放 G；实验鼠的战吼 0.8 秒带近战判定；偷钱是一次近战判定
    roles=(("chargethrow", "grenade"), ("warcry", "skill"), ("steal", "melee")),
    mode=("guntocharge", "chargetogun", "charge", "冲锋模式"),
    moves=(
        ("guntocharge", "收枪进入冲锋模式"),
        ("chargetogun", "掏枪回到射击模式"),
        ("chargethrow", "冲锋中扔手雷"),
        ("chargemelee", "冲锋中近战"),
        ("grenade", "扔手雷"),
        ("throwaxe", "扔斧头"),
        ("warcry", "战吼"),
        ("steal", "偷钱（近战）"),
        ("melee", "近战"),
    ),
)
RAKKMAN = Species(
    "rakkman",
    "拉克人",
    ("rakkman",),
    ("Fridge_Combat",),
    fallback="GD_Population_Psycho.Balance.Unique.PawnBalance_RakkMan",
    # 带着的拉克（RakkManBadass_*、RakkManDrone）是拉克，不算
    exclude=("badass", "drone"),
    # 往脚下扔烟雾弹，1.6 秒后 Behavior_AICloak 隐身；扔拉克弹放出随从拉克（个数照 Attr_RakkManMinionsNeeded）；
    # 指挥动作只触发 AI 事件，命令随从拉克
    roles=(("throwatfeet", "skill"), ("throwrakkarang", "ranged"), ("psychorakkman_throw", "grenade"), ("signal", "skill")),
    summons=(("psychorakkman_throw", "rakkmandrone", 0),),
    moves=(
        ("throwrakkarangclose", "近距离扔拉克镖"),
        ("throwrakkarangside", "侧身扔拉克镖"),
        ("throwrakkarang", "扔拉克镖"),
        ("throwatfeet", "往脚下扔烟雾弹，随后隐身"),
        ("psychorakkman_throw", "扔拉克弹：放出随从拉克"),
        ("signalattack", "指挥拉克进攻"),
        ("signalwarcry", "战吼"),
        ("headbutt", "头槌"),
        ("melee", "挥砍"),
    ),
)
SCRIPTED = Species(
    "scripted",
    "脚本敌人",
    ("shootyface", "rocko", "onewinner"),
    ("Grass_Cliffs_Dynamic",),
    moves=(),
)
# 先认更具体的：矮人疯子是疯子，矮人掠夺者是矮人
ALL = (
    LOADER, PRIMAL_BEAST, PSYCHO, MIDGET, NOMAD, MARAUDER, RAKK, SKAG, BLOODWING, SPIDERANT, GOLIATH, STALKER, THRESHER, TENTACLE,
    HYPERION_SOLDIER, BLACKOPS, INFILTRATOR, HAWK, ENGINEER, CONSTRUCTOR, TURRET, PROBE, CRYSTALISK, BUGMORPH, CREEPER, RAT, RAKKMAN,
    SCRIPTED,
)


def balance_key(balance_path: str) -> str:
    """平衡定义路径的最后一段去掉 PawnBalance_，小写。"""
    return balance_path.rsplit(".", 1)[-1].lower().replace("pawnbalance_", "")


def of_path(balance_path: str | None) -> Species | None:
    if not balance_path:
        return None
    name = balance_key(balance_path)
    return next(
        (s for s in ALL if any(w in name for w in s.words) and not any(w in name for w in s.exclude)),
        None,
    )


def of_balance(balance: UObject | None) -> Species | None:
    if balance is None:
        return None
    try:
        return of_path(str(balance.Name))
    except Exception:  # noqa: BLE001
        return None
