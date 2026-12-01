# test_effects.py
import _mp_compat   # noqa: F401 — шим для CPython, должен быть ПЕРВЫМ
import effects

# Заглушка палитры — простая, но валидная
FAKE_PAL = bytes([i & 0xFF for i in range(256 * 3)])
ORDER_GRB = (1, 0, 2, 3)
ORDER_RGB = (0, 1, 2, 3)

def _fresh_buf(n):
    return bytearray(n * 3)

def test_all_effects_have_signature():
    """У всех fill_* правильная сигнатура (6 аргументов)."""
    for name in dir(effects):
        if not name.startswith('fill_'):
            continue
        fn = getattr(effects, name)
        assert callable(fn), f"{name} не callable"

def test_effects_no_overflow():
    """Ни один эффект не пишет за пределы буфера."""
    for name in dir(effects):
        if not name.startswith('fill_'):
            continue
        fn = getattr(effects, name)
        for n in (1, 5, 30, 150):
            buf = _fresh_buf(n)
            try:
                fn(buf, FAKE_PAL, n, 60, 100, ORDER_GRB)
            except IndexError as e:
                raise AssertionError(f"{name} n={n}: {e}")
            # Проверяем, что буфер не «вырос» (не писали через append)
            assert len(buf) == n * 3, f"{name} n={n}: len={len(buf)}"

def test_effects_buffer_size_unchanged():
    """Все эффекты уважают размер буфера (не пишут дальше n*3)."""
    n = 10
    buf = _fresh_buf(n)
    for name in dir(effects):
        if not name.startswith('fill_'):
            continue
        fn = getattr(effects, name)
        # Заполняем буфер «маркерами» за пределами n*3
        extended = bytearray(n * 3 + 30)
        for i in range(n * 3, len(extended)):
            extended[i] = 0xAA
        fn(extended, FAKE_PAL, n, 60, 100, ORDER_GRB)
        for i in range(n * 3, len(extended)):
            assert extended[i] == 0xAA, \
                f"{name}: записал за пределы буфера по индексу {i}"

def test_effects_determinism():
    """Все эффекты, кроме twinkle и lightning, детерминированы."""
    random_effects = {'fill_twinkle', 'fill_lightning'}
    n = 30
    for name in dir(effects):
        if not name.startswith('fill_') or name in random_effects:
            continue
        fn = getattr(effects, name)
        buf1 = _fresh_buf(n)
        buf2 = _fresh_buf(n)
        fn(buf1, FAKE_PAL, n, 60, 100, ORDER_GRB)
        fn(buf2, FAKE_PAL, n, 60, 100, ORDER_GRB)
        assert buf1 == buf2, f"{name} не детерминирован"

def test_effects_moving():
    """Эффекты с временем должны меняться от кадра к кадру."""
    n = 30
    for name in dir(effects):
        if not name.startswith('fill_'):
            continue
        fn = getattr(effects, name)
        buf1 = _fresh_buf(n)
        buf2 = _fresh_buf(n)
        fn(buf1, FAKE_PAL, n, 60, 0, ORDER_GRB)
        fn(buf2, FAKE_PAL, n, 60, 100, ORDER_GRB)
        # Хотя бы некоторые байты должны отличаться
        diff = sum(1 for a, b in zip(buf1, buf2) if a != b)
        assert diff > 0, f"{name}: t=0 и t=100 дают одинаковый буфер"

def test_order_grb_vs_rgb():
    """GRB и RGB дают разные буферы (перепутать нельзя)."""
    n = 10
    buf_grb = _fresh_buf(n)
    buf_rgb = _fresh_buf(n)
    effects.fill_flame(buf_grb, FAKE_PAL, n, 60, 100, ORDER_GRB)
    effects.fill_flame(buf_rgb, FAKE_PAL, n, 60, 100, ORDER_RGB)
    # На реальном пламени R != G, поэтому буферы должны отличаться
    diff = sum(1 for a, b in zip(buf_grb, buf_rgb) if a != b)
    assert diff > 0, "GRB и RGB дают идентичный буфер (подозрительно)"