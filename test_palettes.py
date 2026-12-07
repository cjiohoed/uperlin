# test_palettes.py
import palette
import _test_runner

ALL = {
    'FIRE': palette.FIRE,
    'ICE': palette.ICE,
    'ARCANE': palette.ARCANE,
    'PLASMA': palette.PLASMA,
    'TOXIC': palette.TOXIC,
    'BLOOD': palette.BLOOD,
    'AURORA': palette.AURORA,
    'SUNSET': palette.SUNSET,
    'OCEAN': palette.OCEAN,
    'GOLD': palette.GOLD,
    'GHOST': palette.GHOST,
    'VOLCANO': palette.VOLCANO,
    'CANDLE': palette.CANDLE,
    'NEON': palette.NEON,
    'RAINBOW': palette.RAINBOW,
}


def test_palette_length():
    for name, pal in ALL.items():
        assert len(pal) == 256 * 3, f"{name}: len={len(pal)}"
        assert isinstance(pal, bytes), f"{name}: type={type(pal)}"

def test_palette_range():
    for name, pal in ALL.items():
        for i, b in enumerate(pal):
            assert 0 <= b <= 255, f"{name}[{i}]={b}"

def test_palette_smoothness():
    """Соседние значения не должны прыгать по перцептивной яркости."""
    MAX_LUMA_JUMP = 70   # порог для «естественного» перехода в белый

    def luma(r, g, b):
        # Rec. 601 — приблизительная перцептивная яркость
        return (299 * r + 587 * g + 114 * b) // 1000

    for name, pal in ALL.items():
        prev = luma(pal[0], pal[1], pal[2])
        for v in range(1, 256):
            cur = luma(pal[v * 3], pal[v * 3 + 1], pal[v * 3 + 2])
            diff = abs(cur - prev)
            assert diff <= MAX_LUMA_JUMP, \
                f"{name} v={v}: luma jump {prev}->{cur} = {diff}"
            prev = cur

def test_palette_endpoints():
    """У большинства палитр v=0 должен быть тёмным."""
    DARK_THRESHOLD = 30
    for name, pal in ALL.items():
        if name == 'RAINBOW':  # исключение — радуга начинается с красного
            continue
        total = pal[0] + pal[1] + pal[2]
        assert total <= DARK_THRESHOLD * 3, \
            f"{name} v=0: слишком яркий старт {pal[0]},{pal[1]},{pal[2]}"

def test_palette_no_gaps():
    """Палитра должна покрывать весь диапазон (нет плоских зон в конце)."""
    for name, pal in ALL.items():
        if name in ('RAINBOW',):
            continue
        # Последнее значение должно быть светлым
        last = pal[255 * 3] + pal[255 * 3 + 1] + pal[255 * 3 + 2]
        assert last > 300, f"{name}: v=255 слишком тёмный ({last})"


if __name__ == "__main__":
    if not _test_runner.run_all(globals(), "Тесты палитр"):
        raise SystemExit(1)
