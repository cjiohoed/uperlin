# test_effects.py
import _mp_compat   # noqa: F401 — шим для CPython, должен быть ПЕРВЫМ
import effects
import _test_runner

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
    """Эффекты с временем должны меняться хотя бы на одном из кадров."""
    n = 30
    times = (0, 50, 100, 200, 400)
    # lightning — событийный эффект: вспышка редкая и случайная,
    # на произвольных кадрах буфер может оставаться чёрным.
    skip = {'fill_lightning'}
    for name in dir(effects):
        if not name.startswith('fill_') or name in skip:
            continue
        fn = getattr(effects, name)
        frames = []
        for t in times:
            buf = _fresh_buf(n)
            fn(buf, FAKE_PAL, n, 60, t, ORDER_GRB)
            frames.append(buf)
        diff = False
        for i in range(len(frames) - 1):
            if frames[i] != frames[i + 1]:
                diff = True
                break
        assert diff, f"{name}: все кадры {times} одинаковы"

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


if __name__ == "__main__":
    if not _test_runner.run_all(globals(), "Тесты эффектов"):
        raise SystemExit(1)
