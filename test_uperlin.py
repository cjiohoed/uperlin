# test_uperlin.py — тесты для uperlin_viper.uperlin8
#
# Работает на MicroPython (ESP32) и на CPython.
# На CPython ставит shim вместо micropython.viper — так можно быстро
# прототипировать и отлаживать без перепрошивки.
#
# Запуск на ESP32:
#   $ mpremote run test_uperlin.py
#   (или в REPL: import test_uperlin; test_uperlin.run_all())
#
# Запуск на CPython:
#   $ python test_uperlin.py

import sys
import time


# ============================================================
# Shim для CPython
# ============================================================

try:
    import micropython as _mp_mod
    _ON_MICROPYTHON = hasattr(_mp_mod, 'viper') and hasattr(_mp_mod, 'native')
except ImportError:
    _ON_MICROPYTHON = False

if not _ON_MICROPYTHON:
    import types
    _shim = types.ModuleType('micropython')
    _shim.viper = lambda f: f
    _shim.native = lambda f: f
    sys.modules['micropython'] = _shim
    import builtins
    for _t in ('ptr8', 'ptr16', 'ptr32', 'ptr'):
        if not hasattr(builtins, _t):
            setattr(builtins, _t, bytes)


# Теперь можно импортировать — viper-декоратор станет no-op
from uperlin_viper import uperlin8, _uperlin8_1d, _uperlin8_2d, _PERM


# ============================================================
# Утилиты для времени (разные API на CPython и MicroPython)
# ============================================================

if hasattr(time, 'ticks_us'):
    def now_us():
        return time.ticks_us()

    def diff_us(a, b):
        return time.ticks_diff(a, b)
else:
    def now_us():
        return int(time.perf_counter() * 1e6)

    def diff_us(a, b):
        return a - b


# ============================================================
# Мини-фреймворк (без unittest для совместимости)
# ============================================================

_passed = 0
_failed = 0


def check(name, condition, detail=""):
    global _passed, _failed
    if condition:
        _passed += 1
        print("  [OK]   {}".format(name))
    else:
        _failed += 1
        print("  [FAIL] {}  {}".format(name, detail))


def section(title):
    print()
    print("=" * 60)
    print("  " + title)
    print("=" * 60)


# ============================================================
# 0. Санитарные проверки таблицы перестановок
# ============================================================

def test_perm_table():
    section("0. Таблица _PERM")

    check("_PERM — bytes", isinstance(_PERM, (bytes, bytearray)))
    check("_PERM длины 257", len(_PERM) == 257,
          "len={}".format(len(_PERM)))
    check("_PERM[0] == 151", _PERM[0] == 151, "got {}".format(_PERM[0]))
    check("_PERM[256] == _PERM[0] (дубликат)", _PERM[256] == _PERM[0],
          "got {} vs {}".format(_PERM[256], _PERM[0]))

    bad = [i for i in range(257) if _PERM[i] > 255]
    check("все значения 0..255", len(bad) == 0, "нарушений: {}".format(len(bad)))


# ============================================================
# 1. Детерминированность
# ============================================================

def test_determinism():
    section("1. Детерминированность")

    for x in (0, 1, 100, 1000, 65535, 100000):
        v1 = uperlin8(x)
        v2 = uperlin8(x)
        v3 = uperlin8(x)
        check("uperlin8({}) стабилен".format(x),
              v1 == v2 == v3, "({}, {}, {})".format(v1, v2, v3))

    for (x, y) in ((0, 0), (100, 200), (1000, 5000)):
        v1 = uperlin8(x, y)
        v2 = uperlin8(x, y)
        check("uperlin8({}, {}) стабилен".format(x, y), v1 == v2)


# ============================================================
# 2. Диапазон
# ============================================================

def test_range():
    section("2. Диапазон [0, 255]")

    bad = 0
    mn = 255
    mx = 0
    for x in range(0, 100000, 7):
        v = uperlin8(x)
        if v < 0 or v > 255:
            bad += 1
        if v < mn: mn = v
        if v > mx: mx = v
    check("1D: все значения в [0, 255]", bad == 0, "нарушений: {}".format(bad))
    print("       1D фактический диапазон: [{}..{}]".format(mn, mx))

    bad = 0
    mn = 255
    mx = 0
    for x in range(0, 10000, 13):
        for y in range(0, 10000, 17):
            v = uperlin8(x, y)
            if v < 0 or v > 255:
                bad += 1
            if v < mn: mn = v
            if v > mx: mx = v
    check("2D: все значения в [0, 255]", bad == 0, "нарушений: {}".format(bad))
    print("       2D фактический диапазон: [{}..{}]".format(mn, mx))


# ============================================================
# 3. Покрытие диапазона
# ============================================================

def test_coverage():
    section("3. Покрытие диапазона")

    buckets = [0] * 16
    for i in range(20000):
        v = uperlin8(i * 337)
        buckets[v >> 4] += 1

    filled = sum(1 for b in buckets if b > 0)
    check("1D: все 16 корзин (по 16 уровней) заполнены", filled == 16,
          "заполнено {}".format(filled))
    print("       распределение: {}".format(buckets))

    buckets = [0] * 16
    for i in range(20000):
        v = uperlin8(i * 337, i * 911)
        buckets[v >> 4] += 1
    filled = sum(1 for b in buckets if b > 0)
    check("2D: все 16 корзин заполнены", filled == 16,
          "заполнено {}".format(filled))


# ============================================================
# 4. Непрерывность
# ============================================================

def _max_step_along(fn, start, end):
    """Возвращает максимальный |f(i+1)-f(i)| на отрезке."""
    prev = fn(start)
    mx = 0
    at = start
    for i in range(start + 1, end):
        cur = fn(i)
        d = cur - prev
        if d < 0: d = -d
        if d > mx:
            mx = d
            at = i
        prev = cur
    return mx, at


def test_continuity_1d():
    section("4. Непрерывность 1D")
    mx, at = _max_step_along(uperlin8, 0, 50000)
    print("       max |Δv| = {}  (при x={})".format(mx, at))
    # Для плавного шума разумный порог — 64 (четверть диапазона).
    check("скачок < 64", mx < 64)
    # Более строгая проверка — нет разрывов на уровне 128+
    check("скачок < 128", mx < 128)


def test_continuity_2d():
    section("5. Непрерывность 2D")

    mx_x, at_x = _max_step_along(lambda x: uperlin8(x, 1000), 0, 5000)
    print("       вдоль X: max |Δv| = {}  (при x={})".format(mx_x, at_x))
    check("вдоль X скачок < 64", mx_x < 64)

    mx_y, at_y = _max_step_along(lambda y: uperlin8(1000, y), 0, 5000)
    print("       вдоль Y: max |Δv| = {}  (при y={})".format(mx_y, at_y))
    check("вдоль Y скачок < 64", mx_y < 64)


# ============================================================
# 6. Периодичность
# ============================================================

def test_periodicity():
    section("6. Периодичность (65536 единиц)")

    # cx = (x >> 8) & 0xFF → период 256 «ячеек» по 256 единиц = 65536
    period = 65536
    for x in (0, 1, 100, 1000, 10000, 65535):
        v1 = uperlin8(x)
        v2 = uperlin8(x + period)
        v3 = uperlin8(x + 2 * period)
        check("uperlin8({}) == uperlin8({}) == uperlin8({})".format(
                  x, x + period, x + 2 * period),
              v1 == v2 and v2 == v3,
              "({}, {}, {})".format(v1, v2, v3))

    for x in (0, 1000, 10000):
        v1 = uperlin8(x, 1000)
        v2 = uperlin8(x + period, 1000)
        check("2D: uperlin8({}, 1000) == uperlin8({}, 1000)".format(
                  x, x + period),
              v1 == v2, "({}, {})".format(v1, v2))


# ============================================================
# 7. Диспетчеризация
# ============================================================

def test_dispatch():
    section("7. Диспетчеризация 1D / 2D")

    for x in (0, 100, 1000):
        v_none = uperlin8(x, None)
        v_1d = uperlin8(x)
        check("uperlin8({}, None) == uperlin8({})".format(x, x),
              v_none == v_1d, "({}, {})".format(v_none, v_1d))

    for (x, y) in ((0, 0), (1000, 2000)):
        v_internal = _uperlin8_2d(x, y, _PERM)
        v_wrapper = uperlin8(x, y)
        check("uperlin8({}, {}) == _uperlin8_2d({}, {})".format(x, y, x, y),
              v_internal == v_wrapper,
              "({}, {})".format(v_internal, v_wrapper))


# ============================================================
# 8. Координата Y действительно влияет
# ============================================================

def test_2d_y_matters():
    section("8. Разные Y дают разные значения (обычно)")

    base = uperlin8(1000, 0)
    same = 0
    total = 100
    for k in range(total):
        y = k * 137
        if uperlin8(1000, y) == base:
            same += 1
    print("       при x=1000 совпадений с y=0: {}/{}".format(same, total))
    check("Y влияет на результат", same < 30, "совпадений {}".format(same))


# ============================================================
# 9. Отрицательные координаты
# ============================================================

def test_negative_coords():
    section("9. Отрицательные координаты")

    for x in (-1, -100, -65536, -1000000):
        try:
            v = uperlin8(x)
            check("uperlin8({}) = {}".format(x, v), 0 <= v <= 255)
        except Exception as e:
            check("uperlin8({})".format(x), False, "исключение: {}".format(e))


# ============================================================
# 10. Приём больших Python int
# ============================================================

def test_large_ints():
    section("10. Большие Python-int (маска 0xFFFFFFFF)")

    # 2^32 + 1000 == 1000 в нижних 32 битах
    huge = (1 << 32) + 1000
    check("uperlin8(2**32 + 1000) == uperlin8(1000)",
          uperlin8(huge) == uperlin8(1000),
          "({}, {})".format(uperlin8(huge), uperlin8(1000)))

    huge = (1 << 40) + 500
    check("uperlin8(2**40 + 500) == uperlin8(500)",
          uperlin8(huge) == uperlin8(500),
          "({}, {})".format(uperlin8(huge), uperlin8(500)))


# ============================================================
# 11. Бенчмарк
# ============================================================

def test_benchmark():
    section("11. Бенчмарк")

    N = 10000
    t0 = now_us()
    for i in range(N):
        uperlin8(i * 60, i)
    dt = diff_us(now_us(), t0)
    print("       {} вызовов 2D: {:.1f} мс = {:.1f} мкс/вызов".format(
              N, dt / 1000.0, dt / float(N)))
    check("Benchmark прошёл", dt > 0)

    t0 = now_us()
    for i in range(N):
        uperlin8(i * 60)
    dt = diff_us(now_us(), t0)
    print("       {} вызовов 1D: {:.1f} мс = {:.1f} мкс/вызов".format(
              N, dt / 1000.0, dt / float(N)))


# ============================================================
# Запуск всех тестов
# ============================================================

def run_all():
    tests = (
        test_perm_table,
        test_determinism,
        test_range,
        test_coverage,
        test_continuity_1d,
        test_continuity_2d,
        test_periodicity,
        test_dispatch,
        test_2d_y_matters,
        test_negative_coords,
        test_large_ints,
        test_benchmark,
    )

    print()
    print("=" * 60)
    print("  ТЕСТЫ  uperlin_viper.uperlin8")
    print("=" * 60)
    print("  Среда: {}".format("MicroPython" if _ON_MICROPYTHON else "CPython"))

    for t in tests:
        try:
            t()
        except Exception as e:
            global _failed
            _failed += 1
            print("  [EXCEPTION] {}: {}".format(t.__name__, e))

    print()
    print("=" * 60)
    total = _passed + _failed
    print("  РЕЗУЛЬТАТ: {} / {} passed, {} failed".format(
        _passed, total, _failed))
    print("=" * 60)
    return _failed == 0


if __name__ == "__main__":
    ok = run_all()
    if not ok:
        raise SystemExit(1)
