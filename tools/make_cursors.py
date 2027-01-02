"""Draw the high-resolution pointers in art/cursors. The pictures are drawn here from scratch, on a grid of
16 units to match the size of a Mac pointer; nothing comes from the original game.

    python tools/make_cursors.py
"""
import math
import os
import struct
import zlib

UNITS, SIDE = 16, 96
PX = SIDE / UNITS
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "art", "cursors")

INK = (24, 20, 16)
PAPER = (250, 246, 236)
GOLD, GOLD_LIGHT, GOLD_DARK = (214, 168, 74), (255, 226, 150), (140, 96, 34)


def circle(cx, cy, r):
    return lambda x, y: math.hypot(x - cx, y - cy) - r


def line(points, width):
    def distance(x, y):
        best = 1e9
        for (ax, ay), (bx, by) in zip(points, points[1:], strict=False):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)))
            best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
        return best - width / 2
    return distance


def polygon(points, radius=0.0):
    edges = list(zip(points, points[1:] + points[:1], strict=True))

    def distance(x, y):
        best, inside = 1e9, False
        for (ax, ay), (bx, by) in edges:
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)))
            best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                inside = not inside
        return (-best if inside else best) - radius
    return distance


def ring(shape, width):
    return lambda x, y: abs(shape(x, y)) - width / 2


def union(*shapes):
    return lambda x, y: min(s(x, y) for s in shapes)


def common(*shapes):
    return lambda x, y: max(s(x, y) for s in shapes)


def minus(shape, hole):
    return lambda x, y: max(shape(x, y), -hole(x, y))


def curve(*points, steps=14):
    """A closed outline through cubic Bezier pieces: start, then (control, control, end) again and again."""
    out = [points[0]]
    for i in range(1, len(points), 3):
        p0, p1, p2, p3 = out[-1], *points[i:i + 3]
        for k in range(1, steps + 1):
            t = k / steps
            a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
            out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def fade(top, bottom, y0, y1):
    def colour(x, y):
        t = max(0.0, min(1.0, (y - y0) / (y1 - y0)))
        return tuple(a + (b - a) * t for a, b in zip(top, bottom, strict=True))
    return colour


class Picture:
    def __init__(self):
        self.pixels = [[0.0, 0.0, 0.0, 0.0] for _ in range(SIDE * SIDE)]

    def paint(self, shape, colour, grow=0.0, alpha=1.0, blur=0.0):
        soft = max(blur, 1 / PX)
        for row in range(SIDE):
            for col in range(SIDE):
                x, y = (col + 0.5) / PX, (row + 0.5) / PX
                cover = max(0.0, min(1.0, 0.5 - (shape(x, y) - grow) / soft)) * alpha
                if cover <= 0:
                    continue
                px = self.pixels[row * SIDE + col]
                rgb = colour(x, y) if callable(colour) else colour
                under = px[3] * (1 - cover)
                total = cover + under
                for k in range(3):
                    px[k] = (rgb[k] * cover + px[k] * under) / total
                px[3] = total
        return self

    def outlined(self, shape, colour, outline=INK, width=0.55):
        self.paint(shape, outline, grow=width)
        return self.paint(shape, colour)

    def shaded(self, shape):
        return self.paint(lambda x, y: shape(x - 0.35, y - 0.45), (0, 0, 0), grow=0.5, alpha=0.38, blur=1.0)

    def save(self, name):
        raw = bytearray()
        for row in range(SIDE):
            raw.append(0)
            for r, g, b, a in self.pixels[row * SIDE:(row + 1) * SIDE]:
                raw += bytes(round(v) for v in (r, g, b, a * 255))
        with open(os.path.join(OUT, name + ".png"), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n")
            header = struct.pack(">IIBBBBB", SIDE, SIDE, 8, 6, 0, 0, 0)
            for tag, data in ((b"IHDR", header), (b"IDAT", zlib.compress(bytes(raw), 9)), (b"IEND", b"")):
                f.write(struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data)))


def torch():
    flame = polygon(curve((0.5, 0.5), (2.6, 0.8), (6.2, 1.6), (6.9, 4.4), (7.3, 6.2), (6.6, 7.3), (5.3, 7.6),
                          (3.5, 7.8), (1.9, 6.4), (1.5, 4.6), (1.2, 3.2), (1.3, 1.8), (0.5, 0.5)))
    heart = polygon(curve((2.4, 2.6), (4.0, 3.0), (5.9, 4.0), (5.9, 5.6), (5.9, 6.6), (5.1, 7.0), (4.5, 6.8),
                          (3.3, 6.5), (2.8, 5.0), (2.4, 2.6)))
    handle = polygon([(6.4, 7.6), (7.7, 6.3), (14.6, 14.0), (14.0, 14.7)], 0.3)
    bowl = polygon([(4.4, 8.3), (8.3, 4.4), (9.3, 7.0), (7.0, 9.3)], 0.25)
    whole = union(flame, handle, bowl)
    p = Picture().shaded(whole).paint(whole, INK, grow=0.45)
    p.paint(handle, fade((176, 116, 56), (104, 62, 26), 6, 15))
    p.paint(flame, fade((255, 196, 60), (232, 78, 24), 0.5, 7.5))
    p.paint(heart, fade((255, 250, 200), (255, 214, 70), 2.5, 7))
    return p.paint(bowl, fade(GOLD_LIGHT, GOLD_DARK, 4.4, 9.6))


def hand():
    fingers = [line([(4.9, 8.6), (4.0, 3.6)], 1.75), line([(7.2, 8.0), (7.0, 2.0)], 1.8),
               line([(9.4, 8.0), (9.9, 2.7)], 1.75), line([(11.4, 8.8), (12.7, 4.9)], 1.6)]
    thumb = line([(5.3, 11.6), (3.4, 10.0), (2.0, 8.6)], 1.9)
    palm = polygon([(4.6, 8.0), (11.9, 8.0), (11.6, 12.0), (10.4, 14.4), (6.6, 14.4), (5.0, 12.2)], 0.5)
    whole = union(palm, thumb, *fingers)
    skin = fade((255, 226, 190), (232, 180, 132), 2, 15)
    p = Picture().shaded(whole).outlined(whole, skin)
    for x0, x1 in ((6.05, 5.85), (8.3, 8.4), (10.5, 10.9)):
        p.paint(line([(x0, 8.6), (x1, 6.2)], 0.28), INK, alpha=0.55)
    return p


def crosshair():
    hub = (7.5, 7.5)
    marks = [ring(circle(*hub, 5.6), 0.95), ring(circle(*hub, 2.3), 0.75)]
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        marks.append(line([(7.5 + dx * 1.7, 7.5 + dy * 1.7), (7.5 + dx * 7.0, 7.5 + dy * 7.0)], 0.9))
    whole = union(*marks)
    p = Picture().paint(whole, INK, grow=0.42, alpha=0.9).paint(whole, fade(GOLD_LIGHT, (240, 150, 30), 0.5, 14.5))
    return p.paint(circle(*hub, 0.5), PAPER)


def globe():
    ball = circle(8, 7.6, 6.6)
    land = union(polygon(curve((4.3, 2.5), (6.2, 1.2), (9.0, 1.2), (9.9, 2.6), (10.4, 3.8), (8.8, 4.2), (8.5, 5.2),
                               (8.2, 6.4), (6.6, 6.0), (6.4, 7.0), (5.6, 6.6), (3.6, 5.0), (4.3, 2.5))),
                 polygon(curve((7.0, 7.8), (8.8, 7.0), (11.0, 8.4), (10.7, 9.7), (10.3, 11.2), (9.0, 12.0), (8.7, 13.5),
                               (7.5, 13.2), (7.2, 11.2), (7.0, 10.4), (6.2, 9.4), (6.2, 8.4), (7.0, 7.8))),
                 polygon(curve((12.0, 4.2), (13.6, 4.4), (15.2, 6.4), (14.9, 8.6), (13.6, 9.4), (12.2, 8.0), (12.3, 6.6),
                               (11.6, 6.0), (11.4, 4.8), (12.0, 4.2))))
    p = Picture().shaded(ball).outlined(ball, fade((92, 178, 240), (22, 66, 150), 1, 14))
    p.paint(common(land, ball), fade((136, 196, 96), (52, 112, 52), 1, 14))
    return p.paint(common(circle(5.4, 4.6, 2.4), ball), (255, 255, 255), alpha=0.30, blur=3.2)


def hourglass():
    glass = polygon(curve((4.2, 2.6), (4.2, 5.6), (6.6, 6.6), (7.2, 8.0), (6.6, 9.4), (4.2, 10.4), (4.2, 13.4),
                          (4.2, 13.4), (11.8, 13.4), (11.8, 13.4), (11.8, 10.4), (9.4, 9.4), (8.8, 8.0),
                          (9.4, 6.6), (11.8, 5.6), (11.8, 2.6), (11.8, 2.6), (4.2, 2.6), (4.2, 2.6)))
    caps = union(line([(3.6, 1.7), (12.4, 1.7)], 1.7), line([(3.6, 14.3), (12.4, 14.3)], 1.7))
    whole = union(glass, caps)
    p = Picture().shaded(whole).outlined(whole, (222, 236, 244))
    sand = fade((250, 214, 120), (206, 148, 52), 4, 14)
    p.paint(common(lambda x, y: glass(x, y) + 0.5, lambda x, y: 4.6 - y, lambda x, y: y - 8.2), sand)
    p.paint(common(lambda x, y: glass(x, y) + 0.5, polygon([(8, 10.2), (12.5, 13.6), (3.5, 13.6)])), sand)
    p.paint(line([(8, 7.6), (8, 12)], 0.4), sand)
    p.paint(line([(5.4, 3.6), (5.8, 5.2)], 0.5), (255, 255, 255), alpha=0.9)
    return p.paint(caps, fade(GOLD_LIGHT, GOLD_DARK, 0.8, 15.2))


def go_to():
    path = [line([(1.6 + 2.6 * i, 13.9 - 1.3 * i), (2.9 + 2.6 * i, 13.25 - 1.3 * i)], 1.25) for i in range(4)]
    arrow = polygon([(8.0, 2.4), (14.9, 0.9), (13.4, 7.8), (11.5, 5.9), (8.9, 8.5), (7.3, 6.9), (9.9, 4.3)], 0.2)
    whole = union(arrow, *path)
    return Picture().shaded(whole).outlined(whole, fade(GOLD_LIGHT, GOLD, 1, 14))


def question():
    hook = curve((4.6, 5.0), (4.6, 0.4), (11.9, 0.4), (11.7, 5.0), (11.6, 7.6), (8.0, 7.4), (8.0, 10.2))
    whole = union(line(hook, 2.3), circle(8.0, 13.6, 1.35))
    return Picture().shaded(whole).outlined(whole, fade(PAPER, (206, 196, 176), 1, 15))


def zoom():
    arrow = polygon([(1.0, 1.0), (6.9, 2.1), (5.3, 3.7), (7.0, 5.4), (5.4, 7.0), (3.7, 5.3), (2.1, 6.9)], 0.15)
    pane = polygon([(6.4, 7.0), (14.6, 7.0), (14.6, 14.4), (6.4, 14.4)], 0.4)
    p = Picture().shaded(union(arrow, pane)).outlined(pane, fade((236, 240, 244), (176, 190, 204), 7, 14.5))
    p.paint(polygon([(6.2, 6.8), (14.8, 6.8), (14.8, 8.4), (6.2, 8.4)], 0.1), (72, 96, 128))
    return p.outlined(arrow, fade(GOLD_LIGHT, GOLD, 1, 7))


def direction(tip, heading):
    """A broad arrow with its point at tip, turned heading degrees clockwise from north."""
    turn = math.radians(heading)
    corners = [(0, 0.7), (5.2, 6.1), (2.6, 6.1), (2.6, 12.6), (-2.6, 12.6), (-2.6, 6.1), (-5.2, 6.1)]
    points = [(tip[0] + x * math.cos(turn) - y * math.sin(turn), tip[1] + x * math.sin(turn) + y * math.cos(turn)) for x, y in corners]
    shape = polygon(points, 0.25)
    p = Picture().shaded(shape).outlined(shape, fade((226, 232, 238), (122, 136, 152), 1, 14))
    return p.paint(ring(lambda x, y: shape(x, y) + 0.5, 0.3), (255, 255, 255), alpha=0.55)


TIPS = {"north": (7.5, 1.0), "northeast": (14.0, 2.0), "east": (15.0, 7.5), "southeast": (14.0, 14.0),
        "south": (7.5, 15.0), "southwest": (2.0, 14.0), "west": (1.0, 7.5), "northwest": (2.0, 2.0)}


def main():
    os.makedirs(OUT, exist_ok=True)
    for draw in (torch, hand, crosshair, globe, hourglass, go_to, question, zoom):
        draw().save(draw.__name__)
    for i, (name, tip) in enumerate(TIPS.items()):
        direction(tip, 45 * i).save(name)


if __name__ == "__main__":
    main()
