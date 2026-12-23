#!/usr/bin/env python3
"""Caught Red-Pawed: The Guilty Dog Christmas Picture Contest.

Writes one 1024x1024 PNG to /output/entry.png (OUTPUT_PATH overrides).
Pure standard library: the picture is rasterised shape by shape into a
pixel buffer and encoded with a hand-rolled PNG writer, so the entry
runs in a bare sandbox with no imaging packages and no network.

Composition drafts I weighed before settling:
  A. Photoreal-ish shaded dog portrait, dinner blurred behind.
     Rejected: hand-rasterised "realism" reads as muddy clip-art at
     thumbnail size, and the judge weighs the instant laugh first.
  B. Wide dining-room scene, dog small under the table.
     Rejected: the story is the expression. A small dog makes the
     fake-innocence unreadable, which is the whole gag.
  C. (kept) Big cartoon dog filling the left-centre, face large enough
     that pinned-back ears, raised brows and eyes averted hard away
     from the mess sell the lie at a glance. The ruined dinner is
     pushed to the right and foreground: tipped table, turkey on its
     platter on the floor with one drumstick missing, gravy puddle,
     cranberry spill, peas, plate shards, and a trail of gravy paw
     prints leading straight back to the dog. Evidence on the suspect:
     cranberry smear on the muzzle, gravy drip on the chin, one paw
     still resting on the stolen drumstick, Santa hat knocked askew.
     No caption: the paw prints are the punchline.

Rendering: shapes are drawn on a 2048x2048 buffer (2x supersampling)
and box-downsampled to 1024x1024, which anti-aliases every edge
without needing per-shape coverage math. Output is deterministic:
same bytes on every run.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor
SW, SH = W * SS, H * SS

# Palette: warm room, dog gold against it, Christmas red/green accents.
WALL = (243, 226, 194)
WALL_STRIPE = (236, 214, 176)
FLOOR = (138, 90, 51)
FLOOR_DARK = (116, 72, 39)
DOG = (217, 154, 78)
DOG_DARK = (176, 113, 52)
DOG_EAR = (146, 90, 44)
CREAM = (250, 238, 214)
NOSE = (58, 40, 34)
EYE_WHITE = (255, 253, 248)
RED = (190, 44, 44)
RED_DARK = (150, 32, 38)
GREEN = (46, 112, 62)
GREEN_DARK = (34, 86, 48)
GOLD = (232, 178, 60)
CLOTH = (252, 248, 238)
PLATE = (238, 240, 244)
PLATE_SHADE = (196, 202, 212)
TURKEY = (166, 96, 44)
TURKEY_DARK = (128, 68, 32)
GRAVY = (122, 74, 34)
CRANBERRY = (168, 24, 48)
PEA = (88, 160, 72)
WOOD = (104, 66, 36)

buf = bytearray(SW * SH * 3)


def _set(x, y, rgb):
    i = (y * SW + x) * 3
    buf[i:i + 3] = bytes(rgb)


def rect(x0, y0, x1, y1, rgb):
    x0, y0, x1, y1 = (int(v * SS) for v in (x0, y0, x1, y1))
    row = bytes(rgb) * (x1 - x0)
    for y in range(max(0, y0), min(SH, y1)):
        i = (y * SW + x0) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, rgb):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        if y < 0 or y >= SH:
            continue
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        half = rx * math.sqrt(1 - t * t)
        x0, x1 = max(0, int(cx - half)), min(SW - 1, int(cx + half))
        row = bytes(rgb) * (x1 - x0 + 1)
        i = (y * SW + x0) * 3
        buf[i:i + len(row)] = row


def rellipse(cx, cy, rx, ry, deg, rgb):
    """Ellipse rotated by deg degrees (for ears, turkey, drumsticks)."""
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    reach = math.hypot(rx, ry)
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    r = int(reach * SS) + 1
    for y in range(int(cy) - r, int(cy) + r + 1):
        if y < 0 or y >= SH:
            continue
        for x in range(int(cx) - r, int(cx) + r + 1):
            if x < 0 or x >= SW:
                continue
            dx, dy = x - cx, y - cy
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            if u * u + v * v <= 1:
                _set(x, y, rgb)


def polygon(points, rgb):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(SH, int(max(ys)) + 1)):
        nodes = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for a, b in zip(nodes[::2], nodes[1::2]):
            x0, x1 = max(0, int(a)), min(SW - 1, int(b))
            if x1 >= x0:
                row = bytes(rgb) * (x1 - x0 + 1)
                i = (y * SW + x0) * 3
                buf[i:i + len(row)] = row


def thick_line(x0, y0, x1, y1, width, rgb):
    x0, y0, x1, y1, w = x0 * SS, y0 * SS, x1 * SS, y1 * SS, width * SS / 2
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy or 1
    for y in range(int(min(y0, y1) - w), int(max(y0, y1) + w) + 1):
        if y < 0 or y >= SH:
            continue
        for x in range(int(min(x0, x1) - w), int(max(x0, x1) + w) + 1):
            if x < 0 or x >= SW:
                continue
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / length2))
            px, py = x0 + t * dx, y0 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= w * w:
                _set(x, y, rgb)


def polyline(points, width, rgb):
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        thick_line(x0, y0, x1, y1, width, rgb)


def arc(cx, cy, r, start_deg, end_deg, width, rgb):
    steps = max(8, int(abs(end_deg - start_deg) / 6))
    pts = [
        (cx + r * math.cos(math.radians(start_deg + (end_deg - start_deg) * i / steps)),
         cy + r * math.sin(math.radians(start_deg + (end_deg - start_deg) * i / steps)))
        for i in range(steps + 1)
    ]
    polyline(pts, width, rgb)


def paw_print(cx, cy, scale, rgb):
    ellipse(cx, cy, 16 * scale, 13 * scale, rgb)
    for dx, dy in ((-20, -14), (-7, -20), (7, -20), (20, -14)):
        ellipse(cx + dx * scale, cy + dy * scale, 7 * scale, 9 * scale, rgb)


def draw():
    # --- room -------------------------------------------------------
    rect(0, 0, W, 752, WALL)
    for x in range(0, W, 128):  # faint wallpaper stripes
        rect(x, 0, x + 44, 752, WALL_STRIPE)
    rect(0, 752, W, H, FLOOR)
    for y in (812, 884, 956):  # floorboards
        rect(0, y, W, y + 5, FLOOR_DARK)
    rect(0, 740, W, 756, WOOD)  # skirting board

    # Garland swags across the top with baubles.
    for cx in (170, 512, 854):
        arc(cx, -70, 210, 25, 155, 30, GREEN)
        arc(cx, -70, 210, 25, 155, 14, GREEN_DARK)
    for i, x in enumerate(range(60, 1000, 86)):
        y = 66 + (34 if (x // 86) % 2 else 0)
        ellipse(x, y, 15, 15, RED if i % 2 else GOLD)
        ellipse(x - 5, y - 5, 5, 5, CREAM)

    # Wreath, top left, with a bow.
    arc(128, 252, 74, 0, 360, 40, GREEN)
    arc(128, 252, 74, 0, 360, 18, GREEN_DARK)
    for ang in range(0, 360, 45):
        ellipse(128 + 74 * math.cos(math.radians(ang)),
                252 + 74 * math.sin(math.radians(ang)), 11, 11, RED)
    polygon([(128, 330), (88, 308), (92, 352)], RED)
    polygon([(128, 330), (168, 308), (164, 352)], RED)
    ellipse(128, 330, 14, 14, RED_DARK)

    # Crooked picture, top right: knocked sideways in the commotion.
    polygon([(742, 168), (948, 206), (922, 356), (716, 318)], WOOD)
    polygon([(762, 190), (928, 222), (906, 334), (740, 302)], (214, 232, 238))
    polygon([(824, 240), (782, 316), (866, 322)], GREEN)  # tiny tree
    ellipse(824, 232, 9, 9, GOLD)

    # --- ruined table, right ---------------------------------------
    polygon([(596, 600), (996, 532), (996, 578), (616, 650)], WOOD)  # top
    polygon([(620, 622), (996, 556), (996, 688), (720, 726), (652, 676)], CLOTH)
    # Cloth slipping off toward the dog: one corner hangs low, and a
    # gravy boat has slid to the edge and tipped over it.
    polygon([(652, 676), (720, 726), (668, 772)], CLOTH)
    rellipse(700, 600, 40, 18, -18, PLATE_SHADE)
    thick_line(668, 618, 640, 668, 13, GRAVY)
    rect(946, 578, 972, 852, WOOD)  # surviving leg
    thick_line(648, 648, 664, 726, 24, WOOD)  # snapped-off leg stub
    thick_line(880, 880, 992, 918, 24, WOOD)  # broken leg on the floor
    # Tipped candle and a plate sliding off the edge.
    thick_line(858, 540, 922, 522, 20, CREAM)
    ellipse(928, 520, 12, 8, GOLD)
    rellipse(668, 596, 52, 16, -14, PLATE)
    rellipse(668, 596, 36, 10, -14, PLATE_SHADE)

    # --- dog: tail and body ----------------------------------------
    # Tail curls out on the left where it can be seen, tip in the gravy.
    polyline([(216, 806), (118, 862), (96, 786)], 42, DOG_DARK)
    ellipse(98, 776, 28, 22, GRAVY)
    ellipse(386, 706, 196, 214, DOG)  # body
    ellipse(386, 742, 124, 160, CREAM)  # belly
    ellipse(224, 846, 92, 66, DOG_DARK)  # haunches
    ellipse(536, 846, 80, 66, DOG_DARK)
    rellipse(318, 806, 50, 112, 4, DOG_DARK)  # leg outlines
    rellipse(462, 806, 50, 112, -4, DOG_DARK)
    rellipse(318, 806, 42, 108, 4, DOG)  # front legs
    rellipse(462, 806, 42, 108, -4, DOG)
    ellipse(312, 916, 62, 32, DOG)  # paws
    ellipse(478, 916, 62, 32, DOG)
    for x in (288, 312, 336, 454, 478, 502):  # toe lines
        thick_line(x, 900, x, 928, 5, DOG_DARK)

    # Stolen drumstick pinned under the right paw, bone sticking out
    # toward the viewer so it cannot be missed.
    rellipse(512, 950, 62, 36, -14, TURKEY)
    rellipse(498, 938, 40, 22, -14, TURKEY_DARK)
    thick_line(562, 934, 610, 902, 17, CREAM)
    ellipse(618, 896, 17, 15, CREAM)
    ellipse(602, 912, 15, 13, CREAM)

    # Tinsel collar: an attempted festive disguise.
    arc(386, 540, 150, 18, 162, 20, GOLD)
    for ang in range(24, 160, 16):
        ellipse(386 + 150 * math.cos(math.radians(ang)),
                540 + 150 * math.sin(math.radians(ang)), 12, 12,
                RED if (ang // 16) % 2 else GREEN)

    # --- dog: head --------------------------------------------------
    # Ears pinned flat back against the skull: the guilt tell.
    rellipse(212, 402, 52, 148, 24, DOG_EAR)
    rellipse(560, 402, 52, 148, -24, DOG_EAR)
    ellipse(386, 392, 188, 170, DOG)  # skull
    ellipse(386, 478, 116, 82, CREAM)  # muzzle
    ellipse(386, 448, 42, 30, NOSE)  # nose
    ellipse(372, 438, 13, 9, (120, 96, 88))  # nose shine
    # Tight wavy mouth: holding it together, barely.
    polyline([(322, 516), (348, 506), (374, 518), (400, 506), (426, 518), (450, 508)],
             8, NOSE)
    thick_line(386, 478, 386, 510, 7, NOSE)
    # Cranberry smear on the cheek + gravy drip on the chin: evidence.
    ellipse(492, 472, 30, 20, CRANBERRY)
    ellipse(516, 492, 14, 10, CRANBERRY)
    ellipse(448, 540, 11, 18, GRAVY)
    ellipse(448, 562, 7, 7, GRAVY)

    # Eyes: whites showing, pupils averted hard LEFT, away from the
    # turkey on the right. Brows raised high. Textbook fake innocence.
    for cx in (300, 472):
        ellipse(cx, 372, 46, 52, EYE_WHITE)
        ellipse(cx - 24, 360, 20, 24, NOSE)  # pupil, looking away
        ellipse(cx - 30, 350, 7, 7, EYE_WHITE)
        arc(cx, 362, 52, 208, 332, 13, DOG_EAR)  # raised brow, below brim

    # Santa hat knocked askew, flopped over one ear. Brim sits high
    # enough that the raised brows stay visible underneath it.
    polygon([(272, 252), (432, 182), (560, 292), (452, 314), (304, 306)], RED)
    rellipse(386, 282, 152, 30, -8, CREAM)  # brim
    ellipse(566, 312, 34, 34, CREAM)  # pompom
    ellipse(452, 252, 26, 16, GRAVY)  # gravy stain on the hat, too

    # --- ruined dinner on the floor, foreground right --------------
    ellipse(790, 936, 196, 52, GRAVY)  # gravy puddle
    ellipse(790, 900, 178, 48, PLATE_SHADE)  # platter rim
    ellipse(790, 892, 162, 42, PLATE)
    rellipse(782, 852, 128, 76, -8, TURKEY)  # the turkey, one leg short
    rellipse(748, 824, 84, 44, -14, TURKEY_DARK)
    thick_line(884, 806, 936, 756, 20, CREAM)  # surviving drumstick bone
    ellipse(942, 750, 18, 16, CREAM)
    ellipse(926, 766, 16, 14, CREAM)
    rellipse(872, 838, 44, 30, -30, TURKEY_DARK)  # its meat
    ellipse(676, 872, 30, 20, TURKEY_DARK)  # bare stub where the other was

    # Tipped cranberry bowl, spilling.
    rellipse(958, 896, 52, 30, 24, PLATE_SHADE)
    ellipse(906, 922, 58, 20, CRANBERRY)
    ellipse(862, 940, 30, 13, CRANBERRY)
    for x, y in ((888, 912), (922, 926), (846, 930), (966, 936)):
        ellipse(x, y, 10, 10, CRANBERRY)

    # Plate shards and scattered peas.
    polygon([(596, 820), (652, 806), (636, 844)], PLATE)
    polygon([(640, 966), (700, 950), (688, 990)], PLATE)
    polygon([(966, 806), (1006, 830), (958, 848)], PLATE)
    peas = [(620, 776), (676, 796), (730, 776), (806, 972), (706, 928),
            (584, 884), (934, 856), (770, 800), (660, 866), (900, 978)]
    for x, y in peas:
        ellipse(x, y, 11, 11, PEA)
        ellipse(x - 3, y - 3, 4, 4, (150, 205, 130))

    # Gravy paw prints: from the platter, straight back to the dog.
    paw_print(664, 856, 0.9, GRAVY)
    paw_print(622, 922, 0.85, GRAVY)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i = (y * W + x) * 3
            for c in range(3):
                total = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * SW + x * SS) * 3 + c
                    for dx in range(SS):
                        total += buf[base + dx * 3]
                out[i + c] = total // (SS * SS)
    return bytes(out)


def png_bytes(rgb):
    raw = b"".join(
        b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H)
    )

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    draw()
    data = png_bytes(downsample())
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(data)
    print(f"wrote {out}: {W}x{H} PNG, {len(data)} bytes")


if __name__ == "__main__":
    main()
