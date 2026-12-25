"""Write the logo in the header of roccobot.me: the sign, ROCCOBOT in letters thinner than the giant
ones, Rocco above the R and Casadei below the T.

The letters keep the outer edges of roccobot-outline.svg, and only their THICKNESS changes: at
GIANT they are that same drawing, and brandcheck.py verifies it. The sign gets thinner with them, so
the two keep the same visual weight. The words are Archivo Bold as outlines, in words.json (1000
units per em, on the baseline). There are two cuts, because on a phone the words of the first one
would be 9 px tall: the second has larger words. Both are for a dark background; the PNG files
next to them, 2500 px wide, are what Squarespace shows.
Author: Rocco Casadei, a.k.a. Roccobot"""
import json
import math
import re
from pathlib import Path

import bold

HERE = Path(__file__).parent
WORDS = json.loads((HERE / 'words.json').read_text(encoding='utf-8'))
GIANT, GIANT_SLOPE = 64, .71   # the thickness of the giant letters, and the slope of the leg of their R
THICKNESS, SLOPE = 54, .8      # the same two, here
STEP = 3.5                     # how much thicker the sign is than the original mark (bold.STEP for the giant name)
OUT = 142                      # half the height of the letters
PLACES = (363, 667, 921, 1175, 1343, 1711, 1867)  # the center of O, C, C, O, the left of B, the center of O, the left of T
RIGHT = 2097                   # the right edge of the T
CAP, OVERSHOOT = .686, .012    # of Archivo: the height of a capital, and what a C goes past the baseline
INK, CORAL, TURQUOISE, PETROL = '#e9fff8', '#ff6c57', '#43b59e', '#1d8a92'
CUTS = {'roccobot-me-logo.svg': (86, 50), 'roccobot-me-mobile.svg': (138, 44)}  # size of the words, distance from the name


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
    r = (152 - t / 2) / 2
    o, i, cy = r + t / 2, r - t / 2, 10 - r
    cx, wide = 202 - o, t * math.sqrt(1 + slope * slope)

    def edge(y):
        return t + slope * (y - 10 - t / 2) + wide
    a, b = cy, float(OUT)
    for _ in range(80):  # where the right side of the leg leaves the bowl
        m = (a + b) / 2
        a, b = (m, b) if (edge(m) - cx) ** 2 + (m - cy) ** 2 < o * o else (a, m)
    foot = edge(OUT) - wide
    return (f'M0 -142H{num(cx)}A{num(o)} {num(o)} 0 0 1 {at(edge(a), a)}L{at(foot + wide, OUT)}H{num(foot)}'
            f'L{at(t, 10 + t / 2)}V142H0ZM{num(t)} {num(t - OUT)}V{num(10 - t / 2)}H{num(cx)}'
            f'A{num(i)} {num(i)} 0 0 0 {at(cx, t - OUT)}Z')


def letter_b(x, t):
    r = (OUT - t / 2) / 2
    o, i = r + t / 2, r - t / 2
    up, low = x + 197 - o, x + 205 - o
    dx, dy = low - up, 2 * r
    d = math.hypot(dx, dy)
    h = math.sqrt(o * o - d * d / 4)
    big, small = f'A{num(o)} {num(o)} 0 0 1', f'A{num(i)} {num(i)} 0 0 0'
    return (f'M{num(x)} -142H{num(up)}{big} {at((up + low) / 2 + h * dy / d, -h * dx / d)}{big} {at(low, OUT)}H{num(x)}Z'
            f'M{num(x + t)} {num(t - OUT)}V{num(-t / 2)}H{num(up)}{small} {at(up, t - OUT)}Z'
            f'M{num(x + t)} {num(t / 2)}V{num(OUT - t)}H{num(low)}{small} {at(low, t / 2)}Z')


def letter_t(x, t):
    return f'M{num(x)} -142H{num(x + 230)}V{num(t - OUT)}H{num(x + 115 + t / 2)}V142H{num(x + 115 - t / 2)}V{num(t - OUT)}H{num(x)}Z'


def letters(t, slope):
    """The eight letters of ROCCOBOT at thickness t, in order."""
    o1, c1, c2, o2, b, o3, last = PLACES
    return [letter_r(t, slope), ring(o1, t), letter_c(c1, t), letter_c(c2, t), ring(o2, t), letter_b(b, t), ring(o3, t), letter_t(last, t)]


def word(name, size, right=None, base=0.0):
    """A word on its baseline, with its first letter at 0 or its last one at right."""
    k = size / 1000
    x = -WORDS[name]['left'] * k if right is None else right - WORDS[name]['right'] * k
    out = ''
    for c, args in re.findall(r'([A-Z])([^A-Z]*)', WORDS[name]['d']):
        n = [float(v) for v in re.findall(r'-?\d*\.?\d+', args)]
        axis = {'H': (x,), 'V': (base,)}.get(c, (x, base))
        out += c + at(*(v * k + axis[j % len(axis)] for j, v in enumerate(n)))
    return out


def files():
    """The text of the two cuts, by name."""
    width, write = bold.bold_sign(STEP)
    left = -bold.GAP - width
    paints = (INK, CORAL, INK, INK, TURQUOISE, INK, PETROL, INK)
    name = ''.join(f'\n  <path fill="{p}" d="{d}"/>' for p, d in zip(paints, letters(THICKNESS, SLOPE)))
    out = {}
    for file, (size, air) in CUTS.items():
        cap = CAP * size
        half = OUT + air + cap + OVERSHOOT * size  # the same above and below, so the name stays in the middle
        out[file] = (
            f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" viewBox="{left:.2f} {-half:.2f} {RIGHT - left:.2f} {2 * half:.2f}">\n'
            "  <title>Rocco 'Roccobot' Casadei</title>\n"
            '  <!-- The logo in the header of roccobot.me, for a dark background. Written by build/melogo.py.\n'
            '       Author: Rocco Casadei, a.k.a. Roccobot -->\n'
            f'  <path fill="{TURQUOISE}" fill-rule="evenodd" d="{write(left)}"/>{name}\n'
            f'  <path fill="{INK}" d="{word("rocco", size, base=-OUT - air)}"/>\n'
            f'  <path fill="{INK}" d="{word("casadei", size, right=RIGHT, base=OUT + air + cap)}"/>\n</svg>\n')
    return out


if __name__ == '__main__':
    for file, text in files().items():
        (bold.LETTERS / file).write_text(text, encoding='utf-8')
        print('scritto', file, len(text), 'caratteri')
