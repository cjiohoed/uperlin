# test_integration.py
import _mp_compat   # noqa: F401 — шим для CPython, должен быть ПЕРВЫМ
import palette
import effects
import _test_runner

# Все 15 палитр × все 10 эффектов = 150 комбинаций
PALETTES = {name: getattr(palette, name) for name in dir(palette)
            if name.isupper()}
EFFECTS = {name: getattr(effects, name) for name in dir(effects)
           if name.startswith('fill_')}

def test_all_combinations():
    """Каждая палитра × каждый эффект — без исключений."""
    n = 30
    for pname, pal in PALETTES.items():
        for ename, fn in EFFECTS.items():
            buf = bytearray(n * 3)
            try:
                fn(buf, pal, n, 60, 100, (1, 0, 2, 3))
            except Exception as e:
                raise AssertionError(f"{ename} + {pname}: {e}")


if __name__ == "__main__":
    if not _test_runner.run_all(globals(), "Интеграционные тесты (15 × 10)"):
        raise SystemExit(1)
