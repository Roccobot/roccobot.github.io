"""Write the logo in the header of roccobot.me: the sign and ROCCOBOT, in letters thinner than the
giant ones.

The letters keep the outer edges of roccobot-outline.svg, and only their THICKNESS changes: at
GIANT they are that same drawing, and brandcheck.py verifies it. STEP gives the strokes of the sign
the thickness of the letters. It is for a dark background; the PNG next to it, 2500 px wide, is
what Squarespace shows. Prints the place of the three O's, in % of the logo: the custom CSS of the
site draws three rings there, for the change of colors under the mouse.
Author: Rocco Casadei, a.k.a. Roccobot"""
import math

import bold

GIANT, GIANT_SLOPE = 64, .71   # the thickness of the giant letters, and the slope of the leg of their R
THICKNESS, SLOPE = 54, .8      # the same two, here
STEP = 7                       # how much thicker the sign is than the original mark (bold.STEP for the giant name)
OUT = 142                      # half the height of the O and of the C
FLAT = 138                     # half the height of the straight letters: the round ones pass them by 4 on each side
PLACES = (363, 667, 921, 1175, 1343, 1711, 1867)  # the center of O, C, C, O, the left of B, the center of O, the left of T
RIGHT = 2097                   # the right edge of the T
INK, CORAL, TURQUOISE, PETROL = '#e9fff8', '#ff6c57', '#43b59e', '#1d8a92'
FILE = 'roccobot-me-logo.svg'


def num(v):
    return (f'{v:.2f}'.rstrip('0').rstrip('.') or '0').replace('-0', '0') if abs(v) < .005 else f'{v:.2f}'.rstrip('0').rstrip('.')


def at(*values):
    return ' '.join(num(v) for v in values)


def ring(x, t):
    i = OUT - t
    return (f'M{num(x)} -142A142 142 0 0 1 {num(x)} 142A142 142 0 0 1 {num(x)} -142Z'
            f'M{num(x)} {num(-i)}A{num(i)} {num(i)} 0 0 0 {num(x)} {num(i)}A{num(i)} {num(i)} 0 0 0 {num(x)} {num(-i)}Z')


def letter_c(x, t):
    o, i, r = OUT * math.sqrt(.5), (OUT - t) * math.sqrt(.5), num(OUT - t)
    return f'M{at(x + o, o)}A142 142 0 1 1 {at(x + o, -o)}L{at(x + i, -i)}A{r} {r} 0 1 0 {at(x + i, i)}Z'


def letter_r(t, slope):
    """The stem and the bowl, and the straight leg from the corner where they meet to the baseline."""
    r = (FLAT + 10 - t / 2) / 2
    o, i, cy = r + t / 2, r - t / 2, 10 - r
    cx, wide = 202 - o, t * math.sqrt(1 + slope * slope)

    def edge(y):
        return t + slope * (y - 10 - t / 2) + wide
    a, b = cy, float(FLAT)
    for _ in range(80):  # where the right side of the leg leaves the bowl
        m = (a + b) / 2
        a, b = (m, b) if (edge(m) - cx) ** 2 + (m - cy) ** 2 < o * o else (a, m)
    foot = edge(FLAT) - wide
    return (f'M0 {-FLAT}H{num(cx)}A{num(o)} {num(o)} 0 0 1 {at(edge(a), a)}L{at(foot + wide, FLAT)}H{num(foot)}'
            f'L{at(t, 10 + t / 2)}V{FLAT}H0ZM{num(t)} {num(t - FLAT)}V{num(10 - t / 2)}H{num(cx)}'
            f'A{num(i)} {num(i)} 0 0 0 {at(cx, t - FLAT)}Z')


def letter_b(x, t):
    r = (FLAT - t / 2) / 2
    o, i = r + t / 2, r - t / 2
    up, low = x + 197 - o, x + 205 - o
    dx, dy = low - up, 2 * r
    d = math.hypot(dx, dy)
    h = math.sqrt(o * o - d * d / 4)
    big, small = f'A{num(o)} {num(o)} 0 0 1', f'A{num(i)} {num(i)} 0 0 0'
    return (f'M{num(x)} {-FLAT}H{num(up)}{big} {at((up + low) / 2 + h * dy / d, -h * dx / d)}{big} {at(low, FLAT)}H{num(x)}Z'
            f'M{num(x + t)} {num(t - FLAT)}V{num(-t / 2)}H{num(up)}{small} {at(up, t - FLAT)}Z'
            f'M{num(x + t)} {num(t / 2)}V{num(FLAT - t)}H{num(low)}{small} {at(low, t / 2)}Z')


def letter_t(x, t):
    return f'M{num(x)} {-FLAT}H{num(x + 230)}V{num(t - FLAT)}H{num(x + 115 + t / 2)}V{FLAT}H{num(x + 115 - t / 2)}V{num(t - FLAT)}H{num(x)}Z'


def letters(t, slope):
    """The eight letters of ROCCOBOT at thickness t, in order."""
    o1, c1, c2, o2, b, o3, last = PLACES
    return [letter_r(t, slope), ring(o1, t), letter_c(c1, t), letter_c(c2, t), ring(o2, t), letter_b(b, t), ring(o3, t), letter_t(last, t)]


def files():
    """The text of the logo, by name."""
    width, write = bold.bold_sign(STEP, bold.FLAT)
    left = -bold.GAP - width
    paints = (INK, CORAL, INK, INK, TURQUOISE, INK, PETROL, INK)
    name = ''.join(f'\n  <path fill="{p}" d="{d}"/>' for p, d in zip(paints, letters(THICKNESS, SLOPE)))
    return {FILE: (
        f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" viewBox="{left:.2f} {-OUT} {RIGHT - left:.2f} {2 * OUT}">\n'
        '  <title>Roccobot</title>\n'
        '  <!-- The logo in the header of roccobot.me, for a dark background. Written by build/melogo.py.\n'
        '       Author: Rocco Casadei, a.k.a. Roccobot -->\n'
        f'  <path fill="{TURQUOISE}" fill-rule="evenodd" d="{write(left)}"/>{name}\n</svg>\n')}


if __name__ == '__main__':
    for file, text in files().items():
        (bold.LETTERS / file).write_text(text, encoding='utf-8')
        print('scritto', file, len(text), 'caratteri')
    left = -bold.GAP - bold.bold_sign(STEP, bold.FLAT)[0]
    for x in (PLACES[0], PLACES[3], PLACES[5]):
        print(f'O: left {(x - OUT - left) / (RIGHT - left) * 100:.3f}%, width {2 * OUT / (RIGHT - left) * 100:.3f}%')
