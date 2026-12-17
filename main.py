"""A sleepy owl barista pours a latte and lands a very crooked heart.

The whole picture is generated with the standard library. A tiny canvas class
rasterises filled shapes into a flat RGB buffer, then the buffer is packed into
a PNG by hand using zlib and struct. No third party image library is involved.
"""

import math
import os
import struct
import zlib

SIZE = 1024
TARGETS = ("/output/entry.png", "output/entry.png")

WALL_TOP = (252, 239, 218)
WALL_LOW = (235, 193, 152)
COUNTER = (172, 116, 78)
COUNTER_RIM = (208, 152, 110)
COUNTER_LINE = (138, 88, 58)
FEATHER = (188, 140, 98)
FEATHER_DARK = (148, 104, 70)
FEATHER_MID = (210, 168, 124)
BELLY = (233, 205, 170)
FACE = (248, 235, 211)
EYE = (48, 44, 40)
BEAK = (228, 160, 76)
APRON = (72, 114, 110)
APRON_DARK = (50, 86, 84)
CERAMIC = (245, 238, 226)
CERAMIC_DARK = (214, 202, 184)
COFFEE = (98, 62, 36)
COFFEE_LIGHT = (150, 100, 62)
FOAM = (253, 247, 235)
MILK = (253, 250, 242)
STEEL = (208, 216, 218)
STEEL_DARK = (74, 84, 88)
OUTLINE = (74, 58, 46)


class Canvas:
    """Flat RGB buffer with a handful of anti aliased filled shapes."""

    def __init__(self, top, bottom):
        self.px = bytearray(SIZE * SIZE * 3)
        stride = SIZE * 3
        for y in range(SIZE):
            t = y / (SIZE - 1)
            row = bytes((int(top[0] + (bottom[0] - top[0]) * t),
                         int(top[1] + (bottom[1] - top[1]) * t),
                         int(top[2] + (bottom[2] - top[2]) * t)))
            self.px[y * stride:(y + 1) * stride] = row * SIZE

    def _put(self, x, y, color, alpha):
        if alpha <= 0.0:
            return
        if alpha > 1.0:
            alpha = 1.0
        i = (y * SIZE + x) * 3
        px = self.px
        px[i] = int(px[i] + (color[0] - px[i]) * alpha)
        px[i + 1] = int(px[i + 1] + (color[1] - px[i + 1]) * alpha)
        px[i + 2] = int(px[i + 2] + (color[2] - px[i + 2]) * alpha)

    def band(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= SIZE:
            return
        x0 = max(0, int(x0))
        x1 = min(SIZE, int(x1))
        if x1 <= x0:
            return
        base = y * SIZE * 3
        if alpha >= 1.0:
            self.px[base + x0 * 3:base + x1 * 3] = bytes(color) * (x1 - x0)
        else:
            for x in range(x0, x1):
                self._put(x, y, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, angle=0.0):
        if rx <= 0 or ry <= 0:
            return
        ca, sa = math.cos(angle), math.sin(angle)
        reach = int(math.hypot(rx, ry)) + 2
        soft = min(rx, ry)
        for y in range(max(0, int(cy - reach)), min(SIZE, int(cy + reach) + 1)):
            dy = y + 0.5 - cy
            for x in range(max(0, int(cx - reach)), min(SIZE, int(cx + reach) + 1)):
                dx = x + 0.5 - cx
                ux = dx * ca + dy * sa
                uy = -dx * sa + dy * ca
                d = math.hypot(ux / rx, uy / ry)
                cov = (1.0 - d) * soft + 0.5
                if cov > 0.0:
                    self._put(x, y, color, cov * alpha)

    def rrect(self, x0, y0, x1, y1, radius, color, alpha=1.0):
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        hw, hh = (x1 - x0) * 0.5, (y1 - y0) * 0.5
        radius = min(radius, hw, hh)
        ix, iy = hw - radius, hh - radius
        for y in range(max(0, int(y0) - 1), min(SIZE, int(y1) + 2)):
            dy = abs(y + 0.5 - cy) - iy
            for x in range(max(0, int(x0) - 1), min(SIZE, int(x1) + 2)):
                dx = abs(x + 0.5 - cx) - ix
                qx = dx if dx > 0.0 else 0.0
                qy = dy if dy > 0.0 else 0.0
                d = math.hypot(qx, qy) + min(max(dx, dy), 0.0) - radius
                cov = 0.5 - d
                if cov > 0.0:
                    self._put(x, y, color, cov * alpha)

    def capsule(self, x0, y0, x1, y1, radius, color, alpha=1.0):
        dx, dy = x1 - x0, y1 - y0
        span = dx * dx + dy * dy
        lo_x = int(min(x0, x1) - radius) - 1
        hi_x = int(max(x0, x1) + radius) + 2
        lo_y = int(min(y0, y1) - radius) - 1
        hi_y = int(max(y0, y1) + radius) + 2
        for y in range(max(0, lo_y), min(SIZE, hi_y)):
            for x in range(max(0, lo_x), min(SIZE, hi_x)):
                px, py = x + 0.5 - x0, y + 0.5 - y0
                t = 0.0 if span == 0.0 else (px * dx + py * dy) / span
                if t < 0.0:
                    t = 0.0
                elif t > 1.0:
                    t = 1.0
                d = math.hypot(px - dx * t, py - dy * t)
                cov = radius - d + 0.5
                if cov > 0.0:
                    self._put(x, y, color, cov * alpha)

    def stroke(self, points, radius, color, alpha=1.0):
        for i in range(len(points) - 1):
            self.capsule(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1],
                         radius, color, alpha)

    def polygon(self, points, color, alpha=1.0):
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x_lo = max(0, int(min(xs)) - 1)
        x_hi = min(SIZE, int(max(xs)) + 2)
        y_lo = max(0, int(min(ys)) - 1)
        y_hi = min(SIZE, int(max(ys)) + 2)
        total = len(points)
        offsets = (0.18, 0.5, 0.82)
        for y in range(y_lo, y_hi):
            for x in range(x_lo, x_hi):
                hits = 0
                for oy in offsets:
                    sy = y + oy
                    for ox in offsets:
                        sx = x + ox
                        inside = False
                        j = total - 1
                        for k in range(total):
                            ax, ay = points[k]
                            bx, by = points[j]
                            if (ay > sy) != (by > sy):
                                if sx < (bx - ax) * (sy - ay) / (by - ay) + ax:
                                    inside = not inside
                            j = k
                        if inside:
                            hits += 1
                if hits:
                    self._put(x, y, color, alpha * hits / 9.0)

    def glow(self, cx, cy, radius, color, strength=1.0):
        for y in range(max(0, int(cy - radius)), min(SIZE, int(cy + radius) + 1)):
            dy = (y + 0.5 - cy) / radius
            dy2 = dy * dy
            if dy2 >= 1.0:
                continue
            half = radius * math.sqrt(1.0 - dy2)
            for x in range(max(0, int(cx - half)), min(SIZE, int(cx + half) + 1)):
                dx = (x + 0.5 - cx) / radius
                d2 = dx * dx + dy2
                if d2 >= 1.0:
                    continue
                a = strength * (1.0 - d2) ** 2
                if a > 0.003:
                    self._put(x, y, color, a)


def arc_points(cx, cy, rx, ry, start, end, steps=20):
    pts = []
    for i in range(steps + 1):
        a = start + (end - start) * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return pts


def curve_points(p0, p1, p2, steps=22):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


def draw_room(cv):
    # Morning light through a round window, plus a warm pendant lamp.
    cv.glow(180, 230, 240, (255, 250, 234), 0.5)
    cv.ellipse(170, 212, 140, 140, (255, 252, 240), 0.95)
    cv.ellipse(170, 212, 140, 140, (255, 255, 250), 0.5)
    cv.stroke(arc_points(170, 212, 140, 140, 0.0, math.pi * 2.0, 60), 9, (222, 186, 146), 0.9)
    cv.capsule(170, 76, 170, 348, 6, (228, 198, 160), 0.75)
    cv.capsule(34, 212, 306, 212, 6, (228, 198, 160), 0.75)
    cv.glow(170, 212, 190, (255, 252, 238), 0.45)

    cv.capsule(806, 0, 806, 116, 5, (104, 78, 58))
    cv.polygon(((764, 112), (848, 112), (874, 194), (738, 194)), (118, 86, 62))
    cv.ellipse(806, 190, 62, 14, (255, 226, 176))
    cv.glow(806, 236, 170, (255, 228, 182), 0.4)
    cv.ellipse(806, 128, 20, 8, (146, 108, 78), 0.8)

    # Counter along the bottom, seen edge on.
    cv.band(878, 0, SIZE, COUNTER_LINE)
    for y in range(880, 896):
        cv.band(y, 0, SIZE, COUNTER_RIM, 1.0 - (y - 880) / 16.0 * 0.55)
    for y in range(896, SIZE):
        cv.band(y, 0, SIZE, COUNTER)
    for gy in (930, 972):
        cv.capsule(30, gy, 994, gy - 5, 3, (128, 78, 52), 0.12)


def draw_owl(cv):
    # Body and head as ink silhouettes so the outline stays even.
    cv.ellipse(378, 668, 160, 176, OUTLINE)
    cv.ellipse(378, 668, 152, 168, FEATHER)
    cv.ellipse(386, 408, 142, 132, OUTLINE)
    cv.ellipse(386, 408, 134, 124, FEATHER)
    cv.glow(330, 348, 108, (255, 248, 232), 0.18)

    # Ear tufts, one perky and one drooping, because it is early.
    cv.polygon(((306, 330), (262, 236), (352, 300)), OUTLINE)
    cv.polygon(((312, 326), (274, 256), (344, 304)), FEATHER)
    cv.polygon(((458, 320), (508, 240), (516, 332)), OUTLINE)
    cv.polygon(((464, 316), (502, 260), (508, 326)), FEATHER)

    # Ruffled feathers breaking the silhouette.
    for x0, y0, x1, y1 in ((330, 292, 314, 254), (438, 288, 458, 250),
                           (268, 528, 236, 512), (492, 566, 524, 552)):
        cv.capsule(x0, y0, x1, y1, 9, OUTLINE)
        cv.capsule(x0, y0, x1, y1, 5, FEATHER_MID)

    # Belly feathers above the apron line.
    cv.ellipse(378, 690, 92, 116, BELLY)
    for cy in (628, 650):
        cv.stroke(curve_points((340, cy), (378, cy + 16), (416, cy)), 4, (212, 180, 144), 0.45)

    # Apron: bib, skirt, pocket, stitching and a milk drip.
    cv.polygon(((338, 534), (426, 534), (434, 632), (330, 632)), OUTLINE)
    cv.polygon(((344, 540), (420, 540), (428, 626), (336, 626)), APRON)
    cv.polygon(((328, 610), (436, 610), (472, 812), (284, 812)), OUTLINE)
    cv.polygon(((334, 616), (430, 616), (464, 806), (292, 806)), APRON)
    cv.ellipse(378, 800, 88, 26, APRON)
    cv.ellipse(378, 806, 86, 20, APRON_DARK, 0.3)
    cv.stroke(((340, 620), (424, 620)), 3, (126, 166, 158), 0.45)
    cv.rrect(338, 700, 418, 754, 12, APRON_DARK, 0.7)
    cv.stroke(((342, 708), (414, 708)), 3, (126, 166, 158), 0.55)
    cv.ellipse(408, 658, 12, 16, MILK, 0.85)
    cv.ellipse(408, 674, 8, 10, MILK, 0.7)

    # Face discs, eyes, and the heavy lid over the right eye.
    cv.ellipse(340, 424, 62, 59, FACE)
    cv.ellipse(430, 418, 62, 59, FACE)
    cv.ellipse(338, 428, 34, 36, EYE)
    cv.ellipse(434, 422, 34, 36, EYE)
    cv.ellipse(350, 416, 12, 13, (255, 255, 255), 0.95)
    cv.ellipse(446, 410, 10, 11, (255, 255, 255), 0.9)
    cv.ellipse(324, 444, 6, 6, (255, 255, 255), 0.4)
    cv.ellipse(422, 438, 5, 5, (255, 255, 255), 0.35)
    cv.ellipse(434, 404, 39, 23, FACE)
    cv.capsule(396, 420, 470, 416, 4, (200, 172, 138), 0.9)
    cv.stroke(curve_points((398, 384), (436, 370), (476, 388)), 7, FEATHER_DARK)

    # Beak and blush.
    cv.polygon(((364, 458), (408, 456), (386, 496)), OUTLINE)
    cv.polygon(((370, 460), (402, 459), (386, 488)), BEAK)
    cv.ellipse(310, 466, 22, 12, (232, 156, 128), 0.35)
    cv.ellipse(462, 458, 20, 11, (232, 156, 128), 0.3)

    # Folded left wing.
    cv.ellipse(238, 664, 46, 88, OUTLINE, angle=0.2)
    cv.ellipse(238, 664, 38, 80, FEATHER_DARK, angle=0.2)
    cv.stroke(((262, 638), (288, 688), (272, 738)), 4, (176, 128, 88), 0.75)
    cv.stroke(((258, 614), (288, 660), (278, 704)), 4, (176, 128, 88), 0.75)

    # Right wing raised to the pitcher handle.
    cv.capsule(488, 620, 546, 504, 30, OUTLINE)
    cv.capsule(488, 620, 546, 504, 22, FEATHER)
    cv.capsule(508, 578, 538, 522, 9, FEATHER_DARK, 0.5)
    cv.ellipse(534, 490, 31, 25, OUTLINE, angle=-0.7)
    cv.ellipse(534, 490, 24, 19, FEATHER, angle=-0.7)


def draw_pitcher(cv):
    # Small steel pitcher, tipped toward the mug with the spout on the low side.
    body = ((536, 378), (618, 400), (644, 428), (634, 500), (546, 510))
    cv.polygon(((530, 372), (614, 394), (648, 426), (640, 508), (540, 518)), OUTLINE)
    cv.polygon(body, STEEL)
    cv.polygon(((544, 386), (598, 404), (610, 478), (552, 486)), (238, 244, 246), 0.8)
    cv.ellipse(578, 389, 42, 13, (250, 252, 252), 0.9, 0.28)
    cv.ellipse(578, 389, 33, 8, (204, 212, 216), 0.8, 0.28)
    cv.stroke(arc_points(552, 448, 38, 38, 1.8, 4.4, 16), 11, OUTLINE)
    cv.stroke(arc_points(552, 448, 38, 38, 1.8, 4.4, 16), 5, STEEL_DARK)
    cv.ellipse(634, 424, 12, 9, MILK, 0.9)


def draw_mug(cv):
    cv.ellipse(700, 888, 168, 22, (110, 66, 44), 0.28)
    cv.stroke(arc_points(850, 774, 64, 64, -1.15, 1.15, 16), 26, OUTLINE)
    cv.stroke(arc_points(850, 774, 64, 64, -1.15, 1.15, 16), 17, CERAMIC)

    cv.rrect(540, 672, 860, 886, 46, OUTLINE)
    cv.rrect(550, 682, 850, 880, 38, CERAMIC)
    cv.ellipse(700, 682, 160, 56, OUTLINE)
    cv.ellipse(700, 682, 150, 48, CERAMIC_DARK)
    cv.ellipse(700, 684, 142, 44, COFFEE)

    cv.ellipse(606, 762, 18, 60, (255, 255, 255), 0.2, angle=0.05)
    cv.ellipse(734, 856, 120, 24, (208, 192, 170), 0.35)
    cv.capsule(582, 812, 820, 812, 7, (226, 140, 108), 0.8)

    # Foam ring, then the crooked heart poured into it.
    cv.ellipse(700, 684, 126, 36, COFFEE_LIGHT, 0.5)
    cv.ellipse(812, 696, 24, 8, FOAM, 0.16)
    draw_heart(cv, 690, 684, 0.95, -0.28)


def draw_heart(cv, cx, cy, scale, angle):
    """A badly poured heart: one lobe squashed flat, the other ballooned, tip bent."""
    ca, sa = math.cos(angle), math.sin(angle)
    squash = 0.62

    def place(x, y):
        x = x + 0.10 * y
        px, py = x * scale, y * scale * squash
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)

    lobes = ((-32.0, -24.0, 44.0, 44.0), (32.0, -30.0, 36.0, 36.0))
    tip = (place(-62.0, -12.0), place(66.0, -22.0), place(0.0, 74.0))

    for grow, color, alpha in ((5.0, (96, 60, 36), 0.32), (0.0, FOAM, 1.0)):
        for lx, ly, rx, ry in lobes:
            px, py = place(lx, ly)
            cv.ellipse(px, py, (rx + grow) * scale, (ry + grow) * scale * squash, color, alpha, angle)
        cv.polygon(tip, color, alpha)

    hl = place(-36.0, -34.0)
    cv.ellipse(hl[0], hl[1], 10, 5, (255, 255, 255), 0.5, angle)


def draw_milk(cv):
    stream = curve_points((636, 424), (728, 540), (790, 702), 34)
    for i in range(len(stream) - 1):
        t = i / (len(stream) - 1)
        radius = 9.0 - 2.5 * t
        cv.capsule(stream[i][0], stream[i][1], stream[i + 1][0], stream[i + 1][1],
                   radius + 2.5, (224, 216, 202), 0.4)
    for i in range(len(stream) - 1):
        t = i / (len(stream) - 1)
        radius = 9.0 - 2.5 * t
        cv.capsule(stream[i][0], stream[i][1], stream[i + 1][0], stream[i + 1][1],
                   radius, MILK)

    cv.ellipse(790, 702, 18, 8, MILK)
    cv.ellipse(812, 688, 6, 4, MILK, 0.8)
    cv.ellipse(770, 682, 4, 3, MILK, 0.7)

    # Steam drifts at the edges so the heart stays clear.
    for pts, width, alpha in (
        (((566, 640), (546, 600), (566, 562), (548, 524)), 8, 0.18),
        (((824, 640), (844, 604), (826, 570), (840, 538)), 6, 0.14),
    ):
        cv.stroke(curve_points(pts[0], pts[1], pts[2], 14), width, (255, 253, 246), alpha)
        cv.stroke(curve_points(pts[2], pts[3], pts[3], 6), width * 0.65, (255, 253, 246), alpha)


def draw_sleep(cv):
    for cx, cy, size, alpha in ((560, 250, 26, 0.6), (602, 202, 19, 0.5)):
        cv.capsule(cx, cy, cx + size, cy, 5, (255, 252, 240), alpha)
        cv.capsule(cx + size, cy, cx, cy + size, 5, (255, 252, 240), alpha)
        cv.capsule(cx, cy + size, cx + size, cy + size, 5, (255, 252, 240), alpha)


def build():
    cv = Canvas(WALL_TOP, WALL_LOW)
    draw_room(cv)
    draw_owl(cv)
    draw_pitcher(cv)
    draw_mug(cv)
    draw_milk(cv)
    draw_sleep(cv)
    return cv


def to_png(cv):
    stride = SIZE * 3
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]

    def chunk(tag, payload):
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    data = to_png(build())
    for path in TARGETS:
        try:
            folder = os.path.dirname(path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(data)
        except OSError:
            continue
        print("wrote {} ({} bytes)".format(path, len(data)))
        return
    raise SystemExit("could not write entry.png")


if __name__ == "__main__":
    main()
