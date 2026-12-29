"""Write the thicker sign that goes with the giant name, and the sign and name together.

The shape of the mark never changes: every edge of the original path moves outwards by the same
STEP, so angles, curves and cuts stay the owner's, and the result is scaled to the height of the
straight giant letters. The name comes from letters/roccobot-outline.svg, the thirteen pieces of
roccobot-letters.svg as closed outlines. Both files are drawn for turquoise: assets.py writes the
cuts for the dark theme. The third file is the icon of roccobot.me: the sign in white, its box centered on a
full turquoise square, with no shape of its own because the system cuts it. brandcheck.py computes the sign again and compares it with the files.
Author: Rocco Casadei, a.k.a. Roccobot"""
import math
import re
from pathlib import Path

HERE = Path(__file__).parent
LETTERS = HERE.parent / 'assets' / 'letters'
FAVICON = HERE.parent.parent / 'hub' / 'favicon.svg'
STEP = 6.5          # in the units of the original mark
TOP, HEIGHT = -142, 284  # the giant O, in the units of its drawing, and the sign alone
FLAT = 276          # the straight giant letters, and the sign in front of them: the O and the C are 4 taller on each side
GAP = 52            # between the sign and the R: about half a word space
COLOR = '#fcfbf8'   # mosaico-lettera-chiara, the paint of the second O
ICON, SHARE = 300, .62  # roccobot.me's icon: its side, and the part of it as wide as the sign


def parse(d):
    """The closed contours of a path (M, L, H, V, C, Z) as lists of lines (2 points) and cubics (4)."""
    tokens, i, out, cur, cmd = re.findall(r'[A-Za-z]|-?\d*\.?\d+', d), 0, [], [], ''
    x = y = 0.0
    start = (0.0, 0.0)
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd, i = tokens[i], i + 1
        c, rel = cmd.upper(), cmd.islower()
        if c == 'Z':
            if math.dist((x, y), start) > 1e-3:
                cur.append(((x, y), start))
            out.append(cur)
            x, y = start
            continue
        n = [float(v) for v in tokens[i:i + {'M': 2, 'L': 2, 'H': 1, 'V': 1, 'C': 6}[c]]]
        i += len(n)
        p = (x, y)
        ox, oy = p if rel else (0.0, 0.0)
        if c == 'H':
            x = ox + n[0]
        elif c == 'V':
            y = oy + n[0]
        else:
            q = [(ox + n[k], oy + n[k + 1]) for k in range(0, len(n), 2)]
            x, y = q[-1]
        if c == 'M':
            start, cur = (x, y), []
        else:
            cur.append((p, *q) if c == 'C' else (p, (x, y)))
    return out


def point(s, t):
    if len(s) == 2:
        return tuple(a + (b - a) * t for a, b in zip(*s))
    u = 1 - t
    return tuple(u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d for a, b, c, d in zip(*s))


def tangent(s, t):
    if len(s) == 2:
        v = (s[1][0] - s[0][0], s[1][1] - s[0][1])
    else:
        u = 1 - t
        v = tuple(3 * u * u * (b - a) + 6 * u * t * (c - b) + 3 * t * t * (d - c) for a, b, c, d in zip(*s))
    size = math.hypot(*v)
    return v[0] / size, v[1] / size


def moved(s, t, d):
    p, v = point(s, t), tangent(s, t)
    return p[0] + v[1] * d, p[1] - v[0] * d


def meet(p, v, q, w):
    """Where the line from p along v meets the line from q along w."""
    k = ((q[0] - p[0]) * w[1] - (q[1] - p[1]) * w[0]) / (v[0] * w[1] - v[1] * w[0])
    return p[0] + k * v[0], p[1] + k * v[1]


def trim(a, b, d):
    """The two parameters where the moved edges a and b cross, in an inner corner."""
    _, ta, tb = min((math.dist(moved(a, 1 - i / 200, d), moved(b, j / 200, d)), 1 - i / 200, j / 200)
                    for i in range(200) for j in range(200))
    e = 1e-6
    for _ in range(40):
        p, q = moved(a, ta, d), moved(b, tb, d)
        pa, qb = moved(a, ta + e, d), moved(b, tb + e, d)
        j = ((pa[0] - p[0]) / e, (q[0] - qb[0]) / e, (pa[1] - p[1]) / e, (q[1] - qb[1]) / e)
        r, det = (q[0] - p[0], q[1] - p[1]), j[0] * j[3] - j[1] * j[2]
        ta += (r[0] * j[3] - j[1] * r[1]) / det
        tb += (j[0] * r[1] - j[2] * r[0]) / det
    return ta, tb


def fit(s, t0, t1, d):
    """One cubic along the moved piece t0-t1 of a cubic, with the same ends and directions."""
    p, q, a, b = moved(s, t0, d), moved(s, t1, d), tangent(s, t0), tangent(s, t1)
    aim = [moved(s, t0 + (t1 - t0) * k / 16, d) for k in range(1, 16)]
    m = n = size = math.dist(p, q) / 3

    def error(m, n):
        c = (p, (p[0] + a[0] * m, p[1] + a[1] * m), (q[0] - b[0] * n, q[1] - b[1] * n), q)
        near = [point(c, k / 64) for k in range(65)]
        return max(min(math.dist(u, v) for v in near) for u in aim), c
    best, curve = error(m, n)
    h = size * .2
    while h > size * 1e-4:
        for x, y in ((h, 0), (-h, 0), (0, h), (0, -h), (h, -h), (-h, h)):
            e, c = error(m + x, n + y)
            if e < best:
                best, curve, m, n = e, c, m + x, n + y
                break
        else:
            h /= 2
    return curve


def inside(contours, q):
    odd = False
    for c in contours:
        p = [point(s, k / 40) for s in c for k in range(40)]
        for a, b in zip(p, p[1:] + p[:1]):
            if (a[1] > q[1]) != (b[1] > q[1]) and q[0] < a[0] + (q[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
                odd = not odd
    return odd


def thicken(d, step):
    """The contours of a path with every edge moved outwards by step: [(start, [(command, *points)])]."""
    contours, out = parse(d), []
    for c in contours:
        by = -step if inside(contours, moved(c[0], .5, .5)) else step
        span, corner = [[0.0, 1.0] for _ in c], []
        for i, a in enumerate(c):
            k = (i + 1) % len(c)
            b, v, w = c[k], tangent(a, 1), tangent(c[k], 0)
            turn = v[0] * w[1] - v[1] * w[0]
            if abs(turn) < .03:                                       # one curve goes on into the next
                corner.append(None)
            elif turn * by > 0 or len(a) == len(b) == 2:              # an outer corner stays a corner
                corner.append(meet(moved(a, 1, by), v, moved(b, 0, by), w))
            else:
                span[i][1], span[k][0] = trim(a, b, by)
                corner.append(None)
        path = []
        for i, s in enumerate(c):
            if len(s) == 2:
                path.append(('L', corner[i] or moved(s, span[i][1], by)))
                continue
            if corner[i - 1]:
                path.append(('L', moved(s, 0, by)))
            t0, t1 = span[i]
            for k in range(3):
                path.append(('C', *fit(s, t0 + (t1 - t0) * k / 3, t0 + (t1 - t0) * (k + 1) / 3, by)[1:]))
            if corner[i]:
                path.append(('L', corner[i]))
        out.append((path[-1][-1], path))
    return out


def bold_sign(step=STEP, height=HEIGHT):
    """The thicker sign, height tall and centered on zero: (its width, a function that writes it at x)."""
    mark = re.search(r'<path [^>]*fill-rule="evenodd" d="([^"]+)"', FAVICON.read_text(encoding='utf-8')).group(1)
    contours = thicken(mark, step)
    pts = []
    for cur, path in contours:
        for _, *p in path:
            pts += [point((cur, *p), t / 40) for t in range(41)]
            cur = p[-1]
    left, right = min(p[0] for p in pts), max(p[0] for p in pts)
    top, bottom = min(p[1] for p in pts), max(p[1] for p in pts)
    k = height / (bottom - top)

    def write(x):
        def f(p):
            return ' '.join(f'{v:.2f}'.rstrip('0').rstrip('.') for v in ((p[0] - left) * k + x, (p[1] - top) * k - height / 2))
        return ''.join(f'M{f(start)}' + ''.join(c + ' '.join(map(f, p)) for c, *p in path) + 'Z' for start, path in contours)
    return (right - left) * k, write


def files():
    """The text of the three files, by name."""
    width, write = bold_sign()
    wide, beside = bold_sign(height=FLAT)
    name = re.search(r'<g id="roccobot">.*?</g>', (LETTERS / 'roccobot-outline.svg').read_text(encoding='utf-8'), re.S).group(0)

    def svg(left, right, title, body):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" viewBox="{left:.2f} {TOP} {right - left:.2f} {HEIGHT}">\n'
                f'  <title>{title}</title>\n'
                '  <!-- The thicker sign, for the giant name, on turquoise #43b59e. Written by build/bold.py from the\n'
                '       original mark. Author: Rocco Casadei, a.k.a. Roccobot -->\n'
                f'  {body}\n</svg>\n')

    def sign(d):
        return f'<path id="sign" fill="{COLOR}" fill-rule="evenodd" d="{d}"/>'
    k = ICON * SHARE / width
    icon = (f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="{ICON}" height="{ICON}" viewBox="0 0 {ICON} {ICON}">\n'
            '  <title>Roccobot</title>\n'
            '  <!-- The icon of roccobot.me: the thicker sign in white on a full #43b59e square. Written by\n'
            '       build/bold.py from the original mark. Author: Rocco Casadei, a.k.a. Roccobot -->\n'
            f'  <rect width="{ICON}" height="{ICON}" fill="#43b59e"/>\n'
            f'  <path transform="translate({ICON // 2} {ICON // 2}) scale({k:.5f}) translate({-width / 2:.3f} 0)" '
            f'fill="#ffffff" fill-rule="evenodd" d="{write(0)}"/>\n</svg>\n')
    return {'roccobot-me-icon.svg': icon,
            'tian-bold.svg': svg(0, width, 'Roccobot', sign(write(0))),
            'roccobot-lockup.svg': svg(-GAP - wide, 2097, 'ROCCOBOT', f'{sign(beside(-GAP - wide))}\n  {name}')}


if __name__ == '__main__':
    for file, text in files().items():
        (LETTERS / file).write_text(text, encoding='utf-8')
        print('scritto', file, len(text), 'caratteri')
