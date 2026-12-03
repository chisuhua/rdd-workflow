# Backward-compat identity-merge shim: real module lives at _lib/session_normalize.py
# (ADR-0064 session-layering contract). `skills._lib.session_normalize is
# _lib.session_normalize` returns True so module-level state is shared and callers
# that resolve `import _lib` to `skills/_lib/` still get the real implementation.
#
# Same exec-based pattern as skills/_lib/adr_catalog.py: a plain
# `import _lib.session_normalize` breaks when the caller's sys.path puts this
# shim's directory first, because Python then binds `import _lib` to
# `skills/_lib/` and returns a partially-initialised package.
import os as _os
import sys as _sys
import types as _types
import importlib.util as _importlib_util

_HERE = _os.path.dirname(_os.path.abspath(__file__))          # skills/_lib
_REPO_ROOT = _os.path.dirname(_os.path.dirname(_HERE))            # repo root (above skills/)
_REAL_PATH = _os.path.join(_REPO_ROOT, "_lib", "session_normalize.py")
_real = _sys.modules.get("_lib.session_normalize")
if _real is None:
    _real = _types.ModuleType("_lib.session_normalize")
    _real.__file__ = _REAL_PATH
    _real.__name__ = "_lib.session_normalize"
    # A hand-built ModuleType has __spec__ = None, which makes
    # importlib.util.find_spec(<public name>) raise ValueError. Give it a
    # real spec so the module is introspectable like any other.
    _real.__spec__ = _importlib_util.spec_from_file_location(
        "skills._lib.session_normalize", _REAL_PATH
    )
    _sys.modules[_real.__name__] = _real
    with open(_REAL_PATH, encoding="utf-8") as _f:
        exec(compile(_f.read(), _REAL_PATH, "exec"), _real.__dict__)
_sys.modules[__name__] = _real
