#!/usr/bin/env python3
"""Rough painter's-algorithm preview of a generated block model (checks geometry)."""
import json, sys, math
from PIL import Image, ImageDraw

MODEL = sys.argv[2] if len(sys.argv) > 2 else "日出伺服器專用材質包/assets/sunrisepigeon/models/entity/pigeon.json"
TEX = sys.argv[3] if len(sys.argv) > 3 else "日出伺服器專用材質包/assets/sunrisepigeon/textures/entity/pigeon.png"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/pigeon_preview.png"

model = json.load(open(MODEL))
tex = Image.open(TEX).convert("RGBA")

def avg(u0, v0, u1, v1):
    u0, v0, u1, v1 = int(u0), int(v0), int(u1), int(v1)
    n = 0
    r = g = b = 0
    for y in range(v0, v1):
        for x in range(u0, u1):
            if 0 <= x < tex.width and 0 <= y < tex.height:
                p = tex.getpixel((x, y))
                if p[3] > 0:
                    r += p[0]; g += p[1]; b += p[2]; n += 1
    if n == 0:
        return (255, 0, 255)
    return (r // n, g // n, b // n)

FACE_DEF = {  # name -> (corner indices, normal)
    "north": ((0, 1, 5, 4), (0, 0, -1)),
    "south": ((3, 2, 6, 7), (0, 0, 1)),
    "west":  ((0, 4, 6, 2), (-1, 0, 0)),
    "east":  ((1, 3, 7, 5), (1, 0, 0)),
    "up":    ((4, 5, 7, 6), (0, 1, 0)),
    "down":  ((0, 2, 3, 1), (0, -1, 0)),
}

def box_corners(f, t):
    x1, y1, z1 = f; x2, y2, z2 = t
    return [(x1, y1, z1), (x2, y1, z1), (x1, y1, z2), (x2, y1, z2),
            (x1, y2, z1), (x2, y2, z1), (x1, y2, z2), (x2, y2, z2)]

def rotate(p, yaw, pitch):
    x, y, z = p
    cx, sx = math.cos(yaw), math.sin(yaw)
    x, z = x * cx + z * sx, -x * sx + z * cx
    cy, sy = math.cos(pitch), math.sin(pitch)
    y, z = y * cy - z * sy, y * sy + z * cy
    return (x, y, z)

def render(yaw_deg, pitch_deg, size=420, scale=14.0):
    img = Image.new("RGBA", (size, size), (232, 236, 240, 255))
    d = ImageDraw.Draw(img)
    yaw, pitch = math.radians(yaw_deg), math.radians(pitch_deg)
    polys = []
    for el in model["elements"]:
        corners = box_corners(el["from"], el["to"])
        # centre of model is (8, 8, 8); feet plane y=8
        corners = [(x, y - 16, z) for x, y, z in corners]
        rc = [rotate(c, yaw, pitch) for c in corners]
        for name, (idx, normal) in FACE_DEF.items():
            face = el["faces"][name]
            u0, v0, u1, v1 = face["uv"]
            col = avg(u0, v0, u1, v1)
            rn = rotate(normal, yaw, pitch)
            shade = 0.62 + 0.38 * max(0.0, rn[1] * 0.65 + abs(rn[2]) * 0.35)
            col = tuple(min(255, int(c * shade)) for c in col)
            pts = [rc[i] for i in idx]
            depth = sum(p[2] for p in pts) / 4
            screen = [(size / 2 + p[0] * scale, size * 0.62 - p[1] * scale) for p in pts]
            polys.append((depth, screen, col))
    for depth, screen, col in sorted(polys, key=lambda t: -t[0]):
        d.polygon(screen, fill=col + (255,), outline=(40, 40, 40, 90))
    return img

imgs = [render(0, 8), render(90, 8), render(35, 22), render(180, 10)]
W, H = imgs[0].size
sheet = Image.new("RGBA", (W * len(imgs), H), (255, 255, 255, 255))
for i, im in enumerate(imgs):
    sheet.paste(im, (i * W, 0))
sheet.save(OUT)
print(OUT, sheet.size)
