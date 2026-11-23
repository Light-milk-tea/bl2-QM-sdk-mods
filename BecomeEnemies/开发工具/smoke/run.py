"""Import the mod against stand-in SDK modules, to catch import-time and name errors."""
import enum
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def mod(name, **attrs):
    m = types.ModuleType(name)
    m.__dict__.update(attrs)
    sys.modules[name] = m
    return m


class _Opt:
    def __init__(self, identifier, value=None, *a, **k):
        self.identifier, self.value = identifier, value


hooks = []


def hook(name, kind=None):
    def deco(fn):
        hooks.append((name, getattr(fn, "__name__", fn)))
        return fn
    return deco


class _Mod:
    is_enabled = True

    def save_settings(self):
        pass


built = {}


def build_mod(**kw):
    built.update(kw)
    return _Mod()


keybinds = []


def keybind(identifier, key=None, callback=None, **kw):
    def deco(fn):
        keybinds.append((identifier, key))
        return fn

    return deco(callback) if callback is not None else deco


mod("mods_base", HiddenOption=_Opt, SliderOption=_Opt, BoolOption=_Opt, hook=hook, build_mod=build_mod, keybind=keybind,
    get_pc=lambda: None, ENGINE=None, CoopSupport=enum.Enum("CoopSupport", "HostOnly ClientSide"),
    Game=enum.Enum("Game", "BL2 TPS"))


class _Type(enum.Enum):
    PRE = 0
    POST = 1


un = mod("unrealsdk", find_object=lambda c, n: (_ for _ in ()).throw(ValueError()), construct_object=None,
         load_package=None, make_struct=lambda *a, **k: None, find_class=None)
un.hooks = mod("unrealsdk.hooks", Block=object(), Type=_Type)
un.logging = mod("unrealsdk.logging", info=print, warning=print)


class WeakPointer:
    def __init__(self, o=None):
        self.o = o

    def __call__(self):
        return self.o

    def replace(self, o):
        self.o = o


un.unreal = mod("unrealsdk.unreal", UObject=object, WeakPointer=WeakPointer)

sys.path.insert(0, str(ROOT))
import become_enemies  # noqa: E402

print("import ok")
print("hooks:", len(hooks))
for h in hooks:
    print("  ", h)
print("options:", [o.identifier for o in built["options"]])
print("hooks passed to build_mod:", len(built["hooks"]))
become_enemies._on_disable()
print("disable with no session ok")
