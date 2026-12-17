#!/usr/bin/env python3
"""A sleepy owl barista pours its first, hilariously crooked latte heart.

Pure-stdlib procedural illustration: a tiny supersampled rasteriser
(ellipses, polygons, capsules, bezier strokes) paints the scene, then
the result is box-downsampled and written as a PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor for antialiasing
CW, CH = W * SS, H * SS
canvas = bytearray(CW * CH * 3)


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def blend(px, py, col, alpha):
    if 0 <= px < CW and 0 <= py < CH:
        i = (py * CW + px) * 3
        if alpha >= 1.0:
            canvas[i], canvas[i + 1], canvas[i + 2] = col
        else:
            a = alpha
            canvas[i] = int(canvas[i] * (1 - a) + col[0] * a)
            canvas[i + 1] = int(canvas[i + 1] * (1 - a) + col[1] * a)
            canvas[i + 2] = int(canvas[i + 2] * (1 - a) + col[2] * a)


def bbox(x0, y0, x1, y1):
    return (max(0, int(x0 * SS)), max(0, int(y0 * SS)),
            min(CW - 1, int(x1 * SS) + 1), min(CH - 1, int(y1 * SS) + 1))


def ellipse(cx, cy, rx, ry, col, alpha=1.0, rot=0.0):
    r = max(rx, ry)
    x0, y0, x1, y1 = bbox(cx - r, cy - r, cx + r, cy + r)
    ca, sa = math.cos(rot), math.sin(rot)
    for py in range(y0, y1 + 1):
        dy = (py + 0.5) / SS - cy
        for px in range(x0, x1 + 1):
            dx = (px + 0.5) / SS - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            if u * u + v * v <= 1.0:
                blend(px, py, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def polygon(pts, col, alpha=1.0):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, y0, x1, y1 = bbox(min(xs), min(ys), max(xs), max(ys))
    n = len(pts)
    for py in range(y0, y1 + 1):
        y = (py + 0.5) / SS
        nodes = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if (ay <= y < by) or (by <= y < ay):
                nodes.append(ax + (y - ay) * (bx - ax) / (by - ay))
        nodes.sort()
        for k in range(0, len(nodes) - 1, 2):
            xa = max(x0, int(nodes[k] * SS))
            xb = min(x1, int(nodes[k + 1] * SS))
            for px in range(xa, xb + 1):
                blend(px, py, col, alpha)


def rrect(x, y, w, h, r, col, alpha=1.0):
    polygon([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
             (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col, alpha)


def capsule(x1, y1, x2, y2, r, col, alpha=1.0):
    x0, y0, xb, yb = bbox(min(x1, x2) - r, min(y1, y2) - r,
                          max(x1, x2) + r, max(y1, y2) + r)
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy or 1.0
    for py in range(y0, yb + 1):
        y = (py + 0.5) / SS
        for px in range(x0, xb + 1):
            x = (px + 0.5) / SS
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
            ex, ey = x - (x1 + t * dx), y - (y1 + t * dy)
            if ex * ex + ey * ey <= r * r:
                blend(px, py, col, alpha)


def stroke(pts, r, col, alpha=1.0):
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, col, alpha)


def bezier(p0, p1, p2, p3, r, col, alpha=1.0, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    stroke(pts, r, col, alpha)
    return pts


def arc(cx, cy, rx, ry, a0, a1, r, col, alpha=1.0, steps=48):
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    stroke(pts, r, col, alpha)


def heart_pts(cx, cy, size, rot=0.0, crooked=0.0):
    """Parametric heart; crooked>0 inflates the left lobe, shrinks the
    right one and bends the tip sideways -- the whole joke."""
    pts = []
    ca, sa = math.cos(rot), math.sin(rot)
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        if crooked:
            if x < 0:
                x *= 1.0 + 0.38 * crooked
                y *= 1.0 + 0.10 * crooked
            else:
                x *= 1.0 - 0.42 * crooked
                y -= 2.6 * crooked          # right lobe sags lower
            x += crooked * 7.0 * max(0.0, -y) / 17.0   # tip hooks right
        x *= size / 17.0
        y *= -size / 17.0
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return pts


def heart(cx, cy, size, col, alpha=1.0, rot=0.0, crooked=0.0, squash=1.0):
    pts = heart_pts(cx, cy, size, rot, crooked)
    if squash != 1.0:
        pts = [(x, cy + (y - cy) * squash) for x, y in pts]
    polygon(pts, col, alpha)


# ---- palette -------------------------------------------------------------
INK = C('#4a2c1a')
CREAM = C('#fff6e6')
WALL_T, WALL_B = C('#f7dfba'), C('#eebd8d')
WOOD, WOOD_D = C('#a06a3f'), C('#7d4f2a')
BROWN, BROWN_D, BROWN_L = C('#96603a'), C('#71431f'), C('#b57f4e')
FACE = C('#f6e3c2')
APRON, APRON_D = C('#4e8d7c'), C('#38705f')
CORAL, CORAL_D = C('#e2604d'), C('#c24836')
COFFEE, COFFEE_L = C('#5a3319'), C('#7a4a24')
MILK = C('#fffaf0')
STEEL, STEEL_D = C('#c9d2d8'), C('#93a3ad')
PINK = C('#f2a08c')
AMBER = C('#e8a13c')


def background():
    for py in range(CH):
        t = py / CH
        col = tuple(int(WALL_T[i] * (1 - t) + WALL_B[i] * t) for i in range(3))
        row = bytes(col) * CW
        canvas[py * CW * 3:(py + 1) * CW * 3] = row
    # morning window arch behind the owl, soft sun halo
    rrect(150, 70, 560, 640, 260, C('#fbeecb'))
    rrect(178, 98, 504, 612, 232, C('#fdf3d8'))
    circle(430, 330, 250, C('#fff8e2'), 0.75)
    for x in (300, 430, 560):                     # window mullions
        capsule(x, 110, x, 700, 7, C('#e5c491'), 0.8)
    capsule(185, 400, 675, 400, 7, C('#e5c491'), 0.8)
    # hanging lamps
    for lx in (105, 920):
        capsule(lx, 0, lx, 105, 4, INK)
        polygon([(lx - 52, 168), (lx + 52, 168), (lx + 26, 104), (lx - 26, 104)], CORAL)
        ellipse(lx, 172, 52, 10, CORAL_D)
        circle(lx, 182, 17, C('#ffe9a8'))
        circle(lx, 182, 44, C('#ffdf8e'), 0.22)
    # shelf with jars, top right -- kept small and quiet
    rrect(742, 252, 238, 16, 7, WOOD)
    for jx, jc in ((782, C('#d98e5f')), (852, C('#7fae9d')), (922, C('#c96f5a'))):
        rrect(jx - 27, 186, 54, 66, 12, jc)
        rrect(jx - 30, 176, 60, 16, 7, WOOD_D)
        ellipse(jx, 222, 16, 20, C('#ffffff'), 0.28)
    # bunting across the top
    bezier((-10, 18), (300, 92), (700, 92), (1034, 10), 3, INK, 0.55)
    cols = [CORAL, AMBER, APRON, C('#e58bb1'), C('#7fa8c9')]
    for i in range(9):
        t = 0.06 + i * 0.11
        x = 1024 * t
        y = 18 + 150 * t * (1 - t) * 1.55
        polygon([(x - 26, y), (x + 26, y + 4), (x, y + 52)], cols[i % 5], 0.92)


def owl():
    cx = 395
    # ruffled ear tufts and stray head feathers (behind everything)
    for s in (-1, 1):
        polygon([(cx + s * 122, 280), (cx + s * 182, 162), (cx + s * 206, 276),
                  (cx + s * 164, 224), (cx + s * 156, 306)], BROWN_D)
        polygon([(cx + s * 146, 262), (cx + s * 214, 212), (cx + s * 194, 306)], BROWN)
    for dx, dy, ln, lean in ((-48, 14, 34, -0.55), (-10, 2, 42, -0.15), (32, 10, 32, 0.45)):
        ellipse(cx + dx, 206 + dy - ln // 2, 13, ln, BROWN_D, 1.0, lean)
        ellipse(cx + dx, 206 + dy - ln // 2, 7, ln - 8, BROWN, 1.0, lean)
    # plump body
    ellipse(cx, 560, 222, 300, BROWN_D)
    ellipse(cx, 552, 212, 292, BROWN)
    # speckled feather scallops on the shoulders
    for row in range(3):
        for i in range(6):
            x = cx - 168 + i * 66 + (row % 2) * 30
            y = 452 + row * 52
            if abs(x - cx) > 92:
                arc(x, y, 26, 20, 0.15 * math.pi, 0.85 * math.pi, 5, BROWN_D, 0.5)
    # face disc: two cream lobes meeting in a heart-ish point
    circle(cx - 82, 356, 112, FACE)
    circle(cx + 82, 356, 112, FACE)
    polygon([(cx - 150, 400), (cx + 150, 400), (cx, 540)], FACE)
    ellipse(cx, 470, 128, 92, FACE)
    # rosy cheeks
    ellipse(cx - 152, 438, 40, 24, PINK, 0.8)
    ellipse(cx + 154, 438, 40, 24, PINK, 0.8)
    # LEFT eye: almost shut, heavy lid, lashes -- the sleepy one
    ex = cx - 84
    circle(ex, 372, 52, C('#ffffff'))
    circle(ex, 380, 40, AMBER)
    circle(ex, 386, 21, INK)
    circle(ex - 8, 376, 7, C('#ffffff'))
    ellipse(ex, 338, 56, 44, BROWN_L)                    # drooping lid
    arc(ex, 372, 54, 50, 0.08 * math.pi, 0.92 * math.pi, 8, INK)
    for a in (0.25, 0.5, 0.75):                          # lashes
        lx = ex + 54 * math.cos(a * math.pi)
        ly = 372 + 50 * math.sin(a * math.pi)
        capsule(lx, ly, lx + (lx - ex) * 0.22, ly + 15, 5, INK)
    capsule(ex - 52, 306, ex + 34, 292, 10, BROWN_D)     # sleepy brow
    # RIGHT eye: wide, earnest, pupil locked down-right on the mug
    ex = cx + 86
    circle(ex, 368, 56, C('#ffffff'))
    circle(ex + 13, 384, 42, AMBER)
    circle(ex + 20, 392, 22, INK)
    circle(ex + 11, 381, 8, C('#ffffff'))
    circle(ex + 30, 404, 4, C('#ffffff'))
    arc(ex, 368, 58, 56, 1.02 * math.pi, 1.98 * math.pi, 8, INK)
    capsule(ex - 36, 292, ex + 54, 302, 10, BROWN_D)
    # tiny beak, parted in concentration, tongue peeking
    polygon([(cx - 38, 436), (cx + 38, 436), (cx, 492)], C('#e8893a'))
    polygon([(cx - 25, 468), (cx + 25, 468), (cx, 504)], C('#c96a28'))
    ellipse(cx, 476, 14, 9, C('#e58bb1'))
    # apron: bib, straps with a bow, pocket, stitched heart patch
    capsule(cx - 96, 528, cx - 150, 442, 17, APRON_D)
    capsule(cx + 96, 528, cx + 150, 442, 17, APRON_D)
    polygon([(cx - 118, 516), (cx + 118, 516), (cx + 168, 880), (cx - 168, 880)], APRON)
    ellipse(cx, 516, 118, 26, APRON)
    polygon([(cx - 118, 516), (cx + 118, 516), (cx + 126, 600), (cx - 126, 600)], APRON_D, 0.35)
    capsule(cx - 150, 640, cx + 150, 640, 13, APRON_D)   # waist tie
    for s in (-1, 1):                                    # bow loops at the side
        ellipse(cx + s * 168, 632, 40, 22, APRON_D, 1.0, s * 0.5)
    circle(cx + 152, 640, 15, APRON_D)
    rrect(cx - 74, 706, 148, 108, 20, APRON_D)           # pocket
    rrect(cx - 74, 706, 148, 30, 14, C('#2f5f52'))
    for i in range(7):                                   # stitching
        capsule(cx - 58 + i * 20, 752, cx - 48 + i * 20, 752, 3, CREAM, 0.85)
    heart(cx, 786, 26, C('#f2c14e'))                     # hopeful patch
    capsule(cx + 30, 716, cx + 52, 676, 8, WOOD)         # spoon in pocket
    ellipse(cx + 56, 668, 14, 19, STEEL)
    # left wing rests on the counter, tip feathers splayed
    ellipse(cx - 208, 650, 62, 150, BROWN_D, 1.0, 0.35)
    ellipse(cx - 200, 642, 52, 138, BROWN, 1.0, 0.35)
    for i in range(4):
        arc(cx - 232 + i * 8, 560 + i * 58, 34, 26, 0.2 * math.pi, 0.9 * math.pi, 5, BROWN_D, 0.6)


def counter_and_mug():
    # counter top and front
    polygon([(0, 836), (1024, 836), (1024, 1024), (0, 1024)], WOOD_D)
    polygon([(0, 806), (1024, 806), (1024, 852), (0, 852)], WOOD)
    capsule(0, 808, 1024, 808, 5, C('#c98f57'))
    for x in range(70, 1024, 150):
        capsule(x, 876, x, 1006, 5, C('#6b4423'), 0.7)
    # saucer + big coral mug, front right
    mx, my = 716, 700
    ellipse(mx, 848, 196, 34, C('#000000'), 0.18)
    ellipse(mx, 838, 188, 32, CREAM)
    ellipse(mx, 834, 188, 32, C('#e8d9bd'))
    ellipse(mx, 832, 150, 24, CREAM)
    arc(mx + 158, 742, 62, 74, -0.48 * math.pi, 0.52 * math.pi, 30, CORAL_D)
    arc(mx + 158, 742, 62, 74, -0.48 * math.pi, 0.52 * math.pi, 20, CORAL)
    polygon([(mx - 158, my - 44), (mx + 158, my - 44), (mx + 136, 828), (mx - 136, 828)], CORAL)
    ellipse(mx, 828, 136, 26, CORAL)
    ellipse(mx - 96, 748, 30, 78, C('#ffffff'), 0.20)    # glaze highlight
    for i in range(5):                                   # polka dots
        circle(mx - 96 + i * 48, 782 - (i % 2) * 26, 11, CREAM, 0.85)
    # coffee surface
    ellipse(mx, my - 44, 158, 60, CORAL_D)
    ellipse(mx, my - 48, 148, 54, COFFEE)
    ellipse(mx - 46, my - 62, 88, 30, COFFEE_L, 0.8)
    # THE crooked heart, built from parts so it reads at a glance:
    # one huge proud lobe, one tiny sagging lobe, a carved notch and
    # a tip that hooks sideways -- earnest effort, comic result
    hy = my - 50
    # parametric heart kept fairly upright so the notch and point read,
    # but crooked: fat left lobe, shrivelled sagging right lobe, hooked tip
    heart(mx - 8, hy + 4, 76, C('#e9d9b8'), 1.0, rot=-0.14, crooked=0.8, squash=0.80)
    heart(mx - 12, hy, 72, MILK, 1.0, rot=-0.14, crooked=0.8, squash=0.80)
    ellipse(mx - 62, hy - 34, 15, 9, C('#ffffff'), 0.9)   # foam shine
    circle(mx + 96, my - 30, 13, MILK)                   # escaped blob
    circle(mx + 118, my - 52, 7, MILK)
    circle(mx - 112, my - 34, 8, MILK, 0.9)
    # milk splashes on the counter + a tiny accidental heart puddle
    ellipse(mx - 196, 836, 40, 10, MILK, 0.95)
    heart(mx - 238, 826, 20, MILK, 0.95, rot=0.5, crooked=0.6, squash=0.45)
    for dx, dy, r in ((-170, 820, 6), (-150, 842, 5), (196, 828, 6)):
        circle(mx + dx, dy, r, MILK, 0.9)
    # scattered coffee beans
    for bx, by, a in ((486, 842, 0.4), (530, 858, -0.3), (918, 856, 0.9), (872, 842, 0.1)):
        ellipse(bx, by, 17, 12, COFFEE, 1.0, a)
        capsule(bx - 12 * math.cos(a), by - 12 * math.sin(a),
                bx + 12 * math.cos(a), by + 12 * math.sin(a), 3, C('#3c2110'))


def wing_pitcher_stream():
    # right wing stretched out, feather "fingers" gripping the pitcher
    capsule(548, 612, 636, 548, 52, BROWN_D)
    capsule(548, 604, 636, 542, 44, BROWN)
    for i in range(3):
        arc(566 + i * 30, 596 - i * 20, 30, 22, 0.1 * math.pi, 0.8 * math.pi, 5, BROWN_D, 0.55)
    # steel pitcher, tipped hard toward the mug
    px, py = 668, 512
    polygon([(px - 74, py - 66), (px + 66, py - 96), (px + 92, py + 34),
             (px + 30, py + 96), (px - 58, py + 78), (px - 88, py - 6)], STEEL_D)
    polygon([(px - 66, py - 58), (px + 58, py - 86), (px + 82, py + 30),
             (px + 26, py + 86), (px - 50, py + 68), (px - 78, py - 4)], STEEL)
    polygon([(px + 58, py - 86), (px + 118, py - 44), (px + 82, py + 30)], STEEL)  # spout
    ellipse(px - 4, py - 72, 66, 20, STEEL_D, 1.0, -0.22)   # rim
    ellipse(px - 2, py - 74, 56, 15, MILK, 1.0, -0.22)      # milk inside
    arc(px - 82, py - 8, 34, 52, 0.55 * math.pi, 1.5 * math.pi, 13, STEEL_D)  # handle
    ellipse(px - 34, py + 6, 16, 52, C('#ffffff'), 0.45, 0.25)
    for i, (fx, fy) in enumerate(((612, 492), (600, 524), (606, 556))):
        capsule(fx - 34, fy + 16, fx + 16, fy - 6, 15, BROWN)   # gripping feathers
        capsule(fx - 34, fy + 16, fx + 16, fy - 6, 6, BROWN_D, 0.5)
    # the careful milk stream, wobbling as it falls to the heart
    bezier((px + 112, py - 40), (px + 96, py + 60), (742, 596), (724, 640), 7, MILK)
    bezier((px + 112, py - 40), (px + 96, py + 60), (742, 596), (724, 640), 3, C('#ffffff'))
    circle(724, 644, 10, MILK)
    for dx, dy, r in ((700, 618, 5), (752, 606, 4), (736, 574, 4)):
        circle(dx, dy, r, MILK, 0.9)


FONT = {
    'F': ["11110", "10000", "11110", "10000", "10000", "10000", "10000"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    '!': ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    ' ': ["00000"] * 7,
}


def text(s, x, y, scale, col):
    for ch in s:
        glyph = FONT[ch]
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == '1':
                    bx, by = x + c * scale, y + r * scale
                    polygon([(bx, by), (bx + scale - 1, by),
                             (bx + scale - 1, by + scale - 1), (bx, by + scale - 1)], col)
        x += 6 * scale


def finishing():
    # steam curls rising off the mug's far edge, clear of pitcher and heart
    for sx, ph in ((862, 0.0),):
        pts = [(sx + 16 * math.sin(ph + i * 0.42), 614 - i * 13) for i in range(10)]
        stroke(pts, 6, C('#ffffff'), 0.85)
    # floating Zzz by the sleepy eye
    for zx, zy, s in ((138, 352, 12), (104, 300, 16), (64, 238, 21)):
        stroke([(zx - s, zy - s), (zx + s, zy - s), (zx - s, zy + s), (zx + s, zy + s)],
               max(4, s // 3), C('#7a5aa0'), 0.9)
    # sparkles of pride around the crooked heart
    for sx, sy, s in ((540, 606, 16), (884, 612, 19), (908, 700, 13), (520, 700, 11)):
        polygon([(sx, sy - s), (sx + s * 0.28, sy - s * 0.28), (sx + s, sy),
                 (sx + s * 0.28, sy + s * 0.28), (sx, sy + s),
                 (sx - s * 0.28, sy + s * 0.28), (sx - s, sy),
                 (sx - s * 0.28, sy - s * 0.28)], C('#f2c14e'))
    # little chalk sign on the counter front
    rrect(56, 872, 330, 126, 14, C('#3f4a44'))
    stroke([(66, 882), (376, 882), (376, 988), (66, 988), (66, 882)], 4, WOOD)
    text("FIRST", 88, 890, 6, CREAM)
    text("LATTE!", 88, 938, 6, C('#f2c14e'))
    heart(338, 936, 30, C('#e58bb1'), 1.0, rot=-0.25, crooked=0.7)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += canvas[i]
                    g += canvas[i + 1]
                    b += canvas[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
           + chunk(b'IEND', b''))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(png)


def main():
    background()
    owl()
    counter_and_mug()
    wing_pitcher_stream()
    finishing()
    write_png('/output/entry.png')


if __name__ == '__main__':
    main()
