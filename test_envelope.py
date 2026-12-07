import _mp_compat  # noqa: F401
import envelope
import _test_runner


def test_length_and_type():
    for shape in ('quadratic', 'gaussian', 'dual'):
        env = envelope.build(shape, 150)
        assert len(env) == 150, f"{shape}: len={len(env)}"
        assert isinstance(env, bytes), f"{shape}: type={type(env)}"


def test_range():
    for shape in ('quadratic', 'gaussian', 'dual'):
        env = envelope.build(shape, 150)
        for i, v in enumerate(env):
            assert 0 <= v <= 255, f"{shape}[{i}]={v}"


def test_peak_at_center():
    env = envelope.build('quadratic', 150, center=0.5)
    peak = max(env)
    peak_idx = [i for i, v in enumerate(env) if v == peak]
    center = (peak_idx[0] + peak_idx[-1]) / 2.0
    assert abs(center - 75) <= 2, \
        f"peak plateau at {peak_idx[0]}..{peak_idx[-1]}"


def test_edges_darker():
    env = envelope.build('gaussian', 150, floor=0)
    assert env[0] < env[75] // 2, f"edges not darker: {env[0]} vs {env[75]}"
    assert env[149] < env[75] // 2


def test_floor_respected():
    env = envelope.build('gaussian', 150, floor=20)
    assert min(env) >= 20, f"min={min(env)} < floor=20"


def test_symmetric():
    env = envelope.build('quadratic', 150, center=0.5)
    for i in range(75):
        assert abs(env[i] - env[149 - i]) <= 1, f"asymmetric at i={i}"


def test_apply_no_overflow():
    """Огибающая не должна выводить буфер за [0, 255]."""
    env = envelope.build('quadratic', 30, floor=0)
    buf = bytearray([255] * 90)
    envelope.apply(buf, env, 30)
    for v in buf:
        assert 0 <= v <= 255


def test_apply_full_brightness_kept():
    """При env=255 яркость должна остаться прежней."""
    env = bytes([255] * 10)
    buf = bytearray([100] * 30)
    envelope.apply(buf, env, 10)
    for v in buf:
        assert v == 100, f"expected 100, got {v}"


def test_apply_zero_black():
    """При env=0 LED должен погаснуть."""
    env = bytes([0] * 10)
    buf = bytearray([255] * 30)
    envelope.apply(buf, env, 10)
    assert all(v == 0 for v in buf), "LEDs not black when env=0"


if __name__ == "__main__":
    if not _test_runner.run_all(globals(), "Тесты огибающих"):
        raise SystemExit(1)
