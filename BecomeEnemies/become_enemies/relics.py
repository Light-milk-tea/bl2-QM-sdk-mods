from __future__ import annotations

import hashlib
import random

import unrealsdk
from mods_base import HiddenOption, SliderOption
from unrealsdk.unreal import UObject

from . import species
from .util import find, keep_alive, log, make, tell, v3, vec, warn, warn_once

TEMPLATE_BALANCE = "GD_Artifacts.A_Item_Unique.A_VaultHunter"

drop_chance = SliderOption(
    "DropChance",
    100,
    0,
    100,
    display_name="掉落概率 (%)",
    description="打死能变身的敌人（装载机、霸王猿、掠夺者、疯子、矮人、拉克、狂暴犬、蜘蛛蚁、巨人、潜猎者、打谷兽、触手）时掉出它的圣物的概率。测试阶段默认 100。",
)
# 掉过的敌人：平衡定义路径 -> 显示名。启用模组时按它预建圣物，读档时才找得到。存档里的键名沿用最早只有装载机时的
known = HiddenOption("KnownLoaders", {})
# 掉过的敌人：平衡定义路径 -> 掉落时的地图。别的地图里找不到它的定义时，去读那张地图的包
known_maps = HiddenOption("KnownMaps", {})

mod = None
_relic_to_enemy: dict[str, str] = {}
_pending: list[tuple[str, str, tuple[float, float, float], str]] = []
_pool: UObject | None = None
_behavior: UObject | None = None


def can_become(balance: UObject | None) -> bool:
    return species.of_balance(balance) is not None


def balance_of(pawn: UObject) -> UObject | None:
    try:
        return pawn.BalanceDefinitionState.BalanceDefinition
    except Exception:  # noqa: BLE001
        return None


def display_name(pawn: UObject, balance: UObject) -> str:
    try:
        name = str(pawn.GetTransformedName()).strip()
        if name:
            return name
    except Exception:  # noqa: BLE001
        pass
    return str(balance.Name).replace("PawnBalance_", "")


def _key(enemy_path: str) -> str:
    return hashlib.sha1(enemy_path.encode("utf-8")).hexdigest()[:12]


def _clone(template: UObject, name: str) -> UObject:
    path = f"{template.Outer._path_name()}.{name}"
    existing = find(str(template.Class.Name), path)
    if existing is not None:
        return existing
    obj = unrealsdk.construct_object(template.Class, template.Outer, name, 0, template)
    keep_alive(obj)
    return obj


PATH_SLOTS = 6


def _slots(obj: UObject) -> tuple[str, list[str]]:
    """资源库按“包名 + 最多 6 段右对齐的路径”记物品：GD_Artifacts.A_Item.A_Vitality 记成 [None×4, A_Item, A_Vitality]。"""
    package, *rest = obj._path_name().split(".")
    return package, ["None"] * (PATH_SLOTS - len(rest)) + rest


def _entry_slots(entry) -> list[str]:
    try:
        return [str(n) for n in entry.PathComponentNames]
    except Exception:  # noqa: BLE001
        return []


def _write_slots(entry, slots: list[str]) -> bool:
    try:
        entry.PathComponentNames = tuple(slots)
    except Exception:  # noqa: BLE001
        try:
            names = entry.PathComponentNames
            for i, n in enumerate(slots):
                names[i] = n
        except Exception as e:  # noqa: BLE001
            warn_once("asset-write", f"写不进资源库路径: {e!r}")
            return False
    return _entry_slots(entry) == slots


def _encode(obj: UObject) -> str:
    try:
        mgr = next(iter(unrealsdk.find_all("AssetLibraryManager", exact=False)), None)
        if mgr is None:
            return "找不到资源库管理器"
        result = mgr.Encode(obj, 0)
        return repr(result[0] if isinstance(result, tuple) else result)
    except Exception as e:  # noqa: BLE001
        return f"出错 {e!r}"


def register_asset(obj: UObject, template: UObject) -> None:
    """把复制出来的定义登记进模板所在的资源子表。存档把物品写成资源库编号，不在表里的定义存不下来。"""
    tpackage, tslots = _slots(template)
    package, slots = _slots(obj)
    if package != tpackage:
        warn(f"{obj._path_name()} 和模板不在同一个包，没法登记进资源库")
        return
    for sub in unrealsdk.find_all("PackageAssetSublibrary"):
        try:
            if str(sub.Outer.Name) != tpackage:
                continue
            paths = sub.AssetPaths
            rows = [_entry_slots(e) for e in paths]
        except Exception:  # noqa: BLE001
            continue
        if tslots not in rows:
            continue
        if slots in rows:
            return
        index = len(paths)
        assets = sub.Assets
        mirror = len(assets) == index
        paths.emplace_struct()
        if not _write_slots(paths[index], slots):
            paths.pop(index)
            return
        if mirror:
            text = str(assets[rows.index(tslots)])
            assets.append(text.replace(str(template.Name), str(obj.Name)))
        log(f"登记进资源库 {sub._path_name()} 第 {index} 位：{obj.Name}，编码={_encode(obj)}（模板编码={_encode(template)}）")
        return
    warn(f"找不到 {template._path_name()} 所在的资源子表，{obj.Name} 存档会丢")


def ensure_relic(enemy_path: str, display: str) -> UObject | None:
    """敌人对应的圣物平衡定义。对象名由敌人的平衡定义路径算出，每次启动都一样，存档里的圣物读回来时能找到。"""
    template = find("InventoryBalanceDefinition", TEMPLATE_BALANCE)
    if template is None:
        warn(f"找不到圣物模板 {TEMPLATE_BALANCE}")
        return None
    key = _key(enemy_path)
    balance = _clone(template, f"BE_Relic_{key}")
    item_def = template.InventoryDefinition
    if item_def is not None:
        new_def = _clone(item_def, f"BE_RelicDef_{key}")
        new_def.ItemName = f"圣物·{display}"
        new_def.bItemNameIsFullName = True
        # 模板秘藏猎人圣物是 EPD_Sellable（只能卖不能丢），普通圣物是默认的 EPD_Droppable
        new_def.PlayerDroppability = 0
        balance.InventoryDefinition = new_def
        parts = template.PartListCollection
        if parts is not None and getattr(parts, "AssociatedItem", None) == item_def:
            new_parts = _clone(parts, f"BE_RelicParts_{key}")
            new_parts.AssociatedItem = new_def
            balance.PartListCollection = new_parts
        try:
            register_asset(new_def, item_def)
        except Exception as e:  # noqa: BLE001
            warn(f"圣物定义登记进资源库失败: {e!r}")
    try:
        register_asset(balance, template)
    except Exception as e:  # noqa: BLE001
        warn(f"圣物平衡定义登记进资源库失败: {e!r}")
    _relic_to_enemy[balance._path_name()] = enemy_path
    return balance


def enemy_for(relic_balance: UObject | None) -> str | None:
    if relic_balance is None:
        return None
    try:
        return _relic_to_enemy.get(relic_balance._path_name())
    except Exception:  # noqa: BLE001
        return None


def pre_create_all() -> None:
    for enemy_path, display in dict(known.value).items():
        try:
            ensure_relic(enemy_path, display)
        except Exception as e:  # noqa: BLE001
            warn(f"预建圣物失败 {enemy_path}: {e!r}")
    if known.value:
        log(f"预建了 {len(known.value)} 种敌人圣物")


def display_for(enemy_path: str) -> str:
    found = species.of_path(enemy_path)
    return str(known.value.get(enemy_path) or (found.name if found is not None else "敌人"))


def packages_for(enemy_path: str) -> list[str]:
    """找不到这种敌人的定义时依次读入的包：种类表里写的，再加掉落时那张地图的刷怪包。"""
    out: list[str] = []
    found = species.of_path(enemy_path)
    if found is not None:
        out += found.packages
    where = str(known_maps.value.get(enemy_path) or "")
    if where.lower().endswith("_p"):
        base = where[:-2]
        out += [f"{base}_Dynamic", f"{base}_Combat"]
    return list(dict.fromkeys(out))


def _remember(enemy_path: str, display: str, where: str) -> None:
    if known.value.get(enemy_path) == display and (not where or known_maps.value.get(enemy_path) == where):
        return
    known.value = {**known.value, enemy_path: display}
    if where:
        known_maps.value = {**known_maps.value, enemy_path: where}
    try:
        if mod is not None:
            mod.save_settings()
    except Exception as e:  # noqa: BLE001
        warn(f"保存掉落记录失败: {e!r}")


def on_died(pawn: UObject) -> None:
    """死亡函数里只记下要掉什么，下一帧再生成。"""
    balance = balance_of(pawn)
    if not can_become(balance):
        return
    if random.random() * 100.0 >= float(drop_chance.value):
        return
    keep_alive(balance)
    try:
        where = v3(pawn.Location)
    except Exception:  # noqa: BLE001
        return
    from .body import current_map

    _pending.append((balance._path_name(), display_name(pawn, balance), where, current_map()))


def _attr(value: float):
    return unrealsdk.make_struct(
        "AttributeInitializationData",
        BaseValueConstant=float(value),
        BaseValueAttribute=None,
        InitializationDefinition=None,
        BaseValueScaleConstant=1.0,
    )


def _drop(pc: UObject, relic: UObject, where: tuple[float, float, float]) -> bool:
    global _pool, _behavior
    pawn = pc.Pawn
    if _pool is None:
        _pool = make("ItemPoolDefinition", "BE_RelicPool")
    if _behavior is None:
        _behavior = make("Behavior_SpawnLootAroundPoint", "BE_RelicDrop")
    _pool.BalancedItems = [
        unrealsdk.make_struct(
            "BalancedInventoryData",
            ItmPoolDefinition=None,
            InvBalanceDefinition=relic,
            Probability=_attr(1.0),
            bDropOnDeath=True,
        ),
    ]
    _pool.Quantity = _attr(1.0)
    _behavior.ItemPools = [_pool]
    _behavior.CustomLocation = unrealsdk.make_struct(
        "AttachmentLocationData",
        Location=vec(where[0], where[1], where[2] + 40.0),
        AttachmentBase=None,
        AttachmentName="None",
    )
    _behavior.CircularScatterRadius = 0.0
    _behavior.SpawnVelocity = vec(0.0, 0.0, 250.0)
    _behavior.ApplyBehaviorToContext(
        ContextObject=pawn,
        KernelInfo=unrealsdk.make_struct("BehaviorKernelInfo"),
        SelfObject=pawn,
        MyInstigatorObject=None,
        OtherEventParticipantObject=None,
        EventData=unrealsdk.make_struct("BehaviorParameters"),
    )
    return True


def tick(pc: UObject) -> None:
    if not _pending:
        return
    rows = list(_pending)
    _pending.clear()
    if pc is None or pc.Pawn is None:
        return
    for enemy_path, display, where, map_name in rows:
        try:
            relic = ensure_relic(enemy_path, display)
            if relic is None:
                continue
            _remember(enemy_path, display, map_name)
            _drop(pc, relic, where)
            log(f"掉落 圣物·{display}（{enemy_path}，地图 {map_name}）")
        except Exception as e:  # noqa: BLE001
            tell(f"圣物掉落失败：{e!r}")
