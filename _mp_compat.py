# _mp_compat.py — шим для запуска MicroPython-кода на CPython.
#
# На MicroPython ничего не делает (проверяет sys.implementation.name).
# На CPython ставит «заглушки» для micropython.viper/native и ptr8/ptr16/ptr32.
#
# Использование: импортировать ПЕРВЫМ в любом тесте.
#   import _mp_compat   # noqa: F401
#   import effects

import sys

if sys.implementation.name != 'micropython':
    # --- CPython: ставим шим ---
    import types
    import builtins

    _mp = types.ModuleType('micropython')
    _mp.viper = lambda f: f
    _mp.native = lambda f: f
    sys.modules.setdefault('micropython', _mp)

    # ptr8/ptr16/ptr32/ptr — builtin-имена в MicroPython, поэтому
    # на CPython их тоже нужно положить в builtins, иначе аннотации
    # в uperlin_viper.py вызовут NameError при импорте.
    for _t in ('ptr8', 'ptr16', 'ptr32', 'ptr'):
        if not hasattr(builtins, _t):
            setattr(builtins, _t, bytes)