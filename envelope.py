# envelope.py — генераторы яркостных огибающих (яркостных профилей)
#
# Огибающая — это bytes-таблица длиной NUM_LEDS, где каждое значение
# (0..255) — множитель яркости для соответствующего LED. Применяется
# после эффекта, умножая RGB каждого светодиода на этот коэффициент.
#
# Использование:
#   env = envelope.build('gaussian', NUM_LEDS, center=0.5, sigma_ratio=0.5)
#   # env — bytes, готов к передаче в apply_envelope()


def build(shape, n, center=0.5, sigma_ratio=0.5, floor=0, centers=None):
    """Строит огибающую заданной формы.
    
    shape: 'quadratic' | 'gaussian' | 'dual'
    n: число LED
    center: 0.0..1.0 — где пик (0.5 = середина)
    sigma_ratio: 0.2..0.8 — ширина пика (0.5 = широкая)
    floor: 0..255 — минимальная яркость краёв (0 = чёрные)
    centers: для 'dual' — кортеж позиций пиков (по умолчанию (0.3, 0.7))
    """
    if shape == 'quadratic':
        return _build_quadratic(n, center, floor)
    if shape == 'gaussian':
        return _build_gaussian(n, center, sigma_ratio, floor)
    if shape == 'dual':
        if centers is None:
            centers = (0.3, 0.7)
        return _build_dual(n, centers, sigma_ratio, floor)
    raise ValueError("Unknown envelope shape: {}".format(shape))


def _build_quadratic(n, center, floor):
    """Параболическая огибающая — чистый integer math, без math.exp.
    
    factor(i) = 1 - (d / d_max)^2, где d — расстояние от центра.
    """
    env = bytearray(n)
    c = int(center * (n - 1) * 256)
    max_d = max(c, (n - 1) * 256 - c)
    if max_d == 0:
        return bytes([255]) * n
    max_d_sq = max_d * max_d
    for i in range(n):
        d = i * 256 - c
        if d < 0:
            d = -d
        v = 255 - ((d * d * 255) // max_d_sq)
        if v < floor:
            v = floor
        env[i] = v
    return bytes(env)


def _build_gaussian(n, center, sigma_ratio, floor):
    """Гауссова огибающая — мягче параболы, но чуть дороже при генерации.
    
    factor(i) = exp(-(d^2) / (2 * sigma^2))
    Генерируется один раз при старте, в горячем цикле не участвует.
    """
    env = bytearray(n)
    c = center * (n - 1)
    sigma = sigma_ratio * n / 2.0
    two_sigma_sq = 2.0 * sigma * sigma
    for i in range(n):
        d = i - c
        g = int(255.0 * (2.718281828459045 ** (-(d * d) / two_sigma_sq)))
        if g < floor:
            g = floor
        if g > 255:
            g = 255
        env[i] = g
    return bytes(env)


def _build_dual(n, centers, sigma_ratio, floor):
    """Две «горки» — камин с двумя поленьями.
    
    Суммирует несколько гауссиан, обрезая результат на 255.
    """
    env = bytearray(n)
    sigma = sigma_ratio * n / 2.0
    two_sigma_sq = 2.0 * sigma * sigma
    for i in range(n):
        total = 0.0
        for cr in centers:
            c = cr * (n - 1)
            d = i - c
            total += 255.0 * (2.718281828459045 ** (-(d * d) / two_sigma_sq))
        v = int(total)
        if v < floor:
            v = floor
        if v > 255:
            v = 255
        env[i] = v
    return bytes(env)


# ============================================================
# Применение огибающей к буферу (эта функция — в hot path)
# ============================================================

def apply(buf, env, n):
    """Умножает RGB каждого LED на значение огибающей.
    
    Формула: result = channel * (env[i] + 1) >> 8
    При env[i] = 255: result = channel (без изменений)
    При env[i] = 0:   result = 0     (LED погашен)
    
    Порядок каналов (GRB/RGB) не важен — все три байта обрабатываются
    одинаково, поэтому функция не зависит от strip.ORDER.
    """
    for i in range(n):
        f = env[i] + 1
        pos = i * 3
        buf[pos]     = (buf[pos]     * f) >> 8
        buf[pos + 1] = (buf[pos + 1] * f) >> 8
        buf[pos + 2] = (buf[pos + 2] * f) >> 8
