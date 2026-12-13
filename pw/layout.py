"""World layout on the 6 x 4 sheet: crease relief, river, regions, path."""
import math

import numpy as np
from mathutils import Vector

SHEET_W, SHEET_H = 6.0, 4.0
X0, X1, Y0, Y1 = -3.0, 3.0, -2.0, 2.0

# ---------------------------------------------------------------- crease relief
CREASE_EPS, CREASE_W = 0.022, 0.55


def relief(x, y):
    """Residual shape of the sheet after being folded in quarters and opened:
    both valley creases stay low, the panels lift slightly toward the edges."""
    ax, ay = np.abs(x), np.abs(y)
    return CREASE_EPS * CREASE_W * ((1 - np.exp(-ax / CREASE_W)) + 0.8 * (1 - np.exp(-ay / CREASE_W)))


def relief1(x, y):
    return float(relief(np.array(x), np.array(y)))


# ---------------------------------------------------------------- river
RIVER_PTS = [(0.62, 1.92), (0.48, 1.45), (0.72, 0.95), (0.62, 0.45), (0.2, 0.02),
             (-0.38, -0.32), (-0.55, -0.85), (-0.28, -1.38), (-0.42, -2.12)]


def catmull(points, samples_per_seg=24):
    P = [Vector((*p, 0)) for p in points]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for j in range(samples_per_seg):
            t = j / samples_per_seg
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    return out


class Polyline:
    def __init__(self, pts):
        self.p = [Vector((p[0], p[1], 0)) for p in pts]
        self.s = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.s.append(self.s[-1] + (b - a).length)
        self.length = self.s[-1]

    def at(self, s):
        s = min(max(s, 0), self.length)
        i = max(0, min(len(self.s) - 2, int(np.searchsorted(self.s, s) - 1)))
        a, b = self.p[i], self.p[i + 1]
        seg = self.s[i + 1] - self.s[i]
        u = (s - self.s[i]) / seg if seg else 0
        return a.lerp(b, u), (b - a).normalized()

    def closest(self, x, y):
        q = Vector((x, y, 0))
        best = (1e9, 0.0)
        for i, (a, b) in enumerate(zip(self.p, self.p[1:])):
            ab = b - a
            u = max(0, min(1, (q - a).dot(ab) / ab.length_squared))
            d = (a + ab * u - q).length
            if d < best[0]:
                best = (d, self.s[i] + u * ab.length)
        return best


RIVER = Polyline(catmull(RIVER_PTS))


def river_half_width(s):
    u = s / RIVER.length
    return 0.075 + 0.085 * u + 0.012 * math.sin(u * 17.0)


# ---------------------------------------------------------------- regions
VILLAGE = (1.0, 2.75, -1.88, -0.62)          # xmin, xmax, ymin, ymax  (roll-back flap)
BRIDGE_S = 0.66                               # fraction along river where the bridge arches

# walking path: village -> bridge -> forest edge (z is added later)
PATH_PTS = [(1.55, -1.15), (1.0, -1.05), (0.45, -0.98), (-0.05, -0.93)]


def in_village(x, y, m=0.0):
    a, b, c, d = VILLAGE
    return a - m < x < b + m and c - m < y < d + m
