# test_config.py
import _mp_compat   # noqa: F401 — шим для CPython, должен быть ПЕРВЫМ
import config
import palette
import effects
import _test_runner

def test_effect_callable():
    assert callable(config.EFFECT), "config.EFFECT не функция"
    assert config.EFFECT.__name__.startswith('fill_'), \
        f"config.EFFECT = {config.EFFECT.__name__}, ожидался fill_*"

def test_palette_valid():
    assert isinstance(config.PAL, bytes), "config.PAL не bytes"
    assert len(config.PAL) == 256 * 3, f"len={len(config.PAL)}"

def test_numeric_params():
    assert config.NUM_LEDS > 0, "NUM_LEDS <= 0"
    assert config.NUM_LEDS <= 2000, "NUM_LEDS > 2000 — подозрительно"
    assert 0 <= config.DATA_PIN <= 39, "DATA_PIN вне диапазона GPIO"
    assert config.DATA_PIN not in (6, 7, 8, 9, 10, 11), \
        "DATA_PIN занят flash"
    assert config.DATA_PIN not in (34, 35, 36, 37, 38, 39), \
        "DATA_PIN — input-only, не может выдавать сигнал"
    assert config.X_SCALE > 0, "X_SCALE <= 0"
    assert config.TIME_STEP > 0, "TIME_STEP <= 0"
    assert 1 <= config.FRAME_MS <= 1000, "FRAME_MS вне разумного диапазона"
    assert 0.0 <= config.BRIGHTNESS <= 1.0, "BRIGHTNESS вне [0, 1]"

def test_effect_is_from_effects_module():
    """EFFECT должен быть функцией из effects.py, а не случайной."""
    assert config.EFFECT in [
        getattr(effects, name)
        for name in dir(effects)
        if name.startswith('fill_')
    ], f"EFFECT = {config.EFFECT.__name__} не из effects.py"


if __name__ == "__main__":
    if not _test_runner.run_all(globals(), "Тесты конфига"):
        raise SystemExit(1)
