#!/usr/bin/env python3
"""Extract the closed-source "Pigeon (Java)" mod assets into SunriseMC resource-pack assets.

Source data comes from the mod jar itself:
  * assets/lanvexpigeon/textures/entity/pigeon.png   (1024x1792: 8x10 sprite frames on top,
                                                     3D wireframe UV strip at v=1760)
  * assets/lanvexpigeon/sounds/*.ogg                 (coo1-3, call, hurt1-2, death, step, dance)
  * com/lanvex/pigeon/PigeonModel.class              (box geometry + texOffs, decompiled)

Entity-model space (y grows DOWN, feet at y=24, model faces -Z) is converted to block-model
space (y grows UP, feet at y=0, model faces -Z) with a +8 unit lift so the bird's feet land
exactly on the ItemDisplay position.

Outputs under <pack>/assets/sunrisepigeon/:
  textures/all/pigeon.png, sounds/*.ogg, sounds.json
  models/entity/pigeon.json               3D bird (wild pigeon, wings folded at 55 deg)
  models/frame/pigeon_00..79.json         billboard sprite frames (tamed pigeon)
  items/pigeon.json, items/pigeon_frame_00..79.json
"""
import json, os, shutil, sys, zipfile

MOD_JAR = sys.argv[1] if len(sys.argv) > 1 else "pigeon-mod.jar"
PACK = "日出伺服器專用材質包"
NS = "sunrisepigeon"
BASE = f"{PACK}/assets/{NS}"
LIFT = 8  # block-model units: render box centre sits at y=8 in a 16x16x16 item model
TEX_W, TEX_H = 1024, 1792        # mod texture size
UV_X, UV_Y = 16.0 / TEX_W, 16.0 / TEX_H   # model UV space is 0-16, scaled to the sprite at load

# ---------------------------------------------------------------- mod geometry
# part: name, pivot (entity space), rotation (deg about X), mirror, boxes [(u, v, x, y, z, w, h, d)]
PARTS = [
    dict(name="body", pivot=(0.0, 18.0, 0.0), rot=0.0, mirror=False,
         boxes=[(120, 1760, -3.0, -3.0, -3.0, 6.0, 5.0, 6.0)]),
    dict(name="head", pivot=(0.0, 15.0, -1.5), rot=0.0, mirror=False,
         boxes=[(150, 1760, -2.0, -5.0, -2.0, 4.0, 5.0, 4.0),
                (240, 1760, -0.5, -3.0, -4.0, 1.0, 1.0, 2.0),
                (250, 1760, -1.0, -4.0, -3.0, 2.0, 1.0, 1.0)]),
    # tail was authored at -25 deg, wings at +55 deg; block-model element rotations must be
    # multiples of 22.5 deg within +-45 deg, so they snap to -22.5 / +45.
    dict(name="tail", pivot=(0.0, 17.0, 2.5), rot=-22.5, mirror=False,
         boxes=[(200, 1760, -1.5, -0.5, 0.0, 3.0, 1.0, 5.0)]),
    dict(name="wing_r", pivot=(3.5, 15.5, -2.5), rot=45.0, mirror=False,
         boxes=[(180, 1760, -0.5, 0.0, 0.0, 1.0, 7.0, 3.0)]),
    dict(name="wing_l", pivot=(-3.5, 15.5, -2.5), rot=45.0, mirror=True,
         boxes=[(180, 1760, -0.5, 0.0, 0.0, 1.0, 7.0, 3.0)]),
    dict(name="leg_r", pivot=(1.5, 20.0, 0.0), rot=0.0, mirror=False,
         boxes=[(220, 1760, -0.5, 0.0, -0.5, 1.0, 3.0, 1.0),
                (226, 1760, -1.0, 3.0, -2.5, 2.0, 1.0, 3.0)]),
    dict(name="leg_l", pivot=(-1.5, 20.0, 0.0), rot=0.0, mirror=False,
         boxes=[(220, 1760, -0.5, 0.0, -0.5, 1.0, 3.0, 1.0),
                (226, 1760, -1.0, 3.0, -2.5, 2.0, 1.0, 3.0)]),
]

FACES = ("north", "east", "south", "west", "up", "down")


def face_rects(u, v, w, h, d):
    """Vanilla box-UV unwrap (identical for entity and block models)."""
    return {
        "east":  (u,             v + d,     d, h),   # -X
        "north": (u + d,         v + d,     w, h),   # -Z (model front)
        "west":  (u + d + w,     v + d,     d, h),   # +X
        "south": (u + d + w + d, v + d,     w, h),   # +Z (model back)
        "up":    (u + d,         v,         w, d),
        "down":  (u + d + w,     v,         w, d),
    }


def to_block(pivot, box, rot, mirror):
    """Entity-space part box -> block-model element (y up, "+LIFT" so feet sit on 0).

    Entity model space: y grows DOWN and the feet plane is y=24, so a pivot at entity y=py
    becomes block y=(24-py). Flipping the y axis inverts handedness, hence X/Z rotation
    angles are negated.
    """
    u, v, x, y, z, w, h, d = box
    px, py, pz = pivot
    base_y = 24 - py
    el = {
        "from": [px + x, base_y - (y + h) + LIFT, pz + z],
        "to":   [px + x + w, base_y - y + LIFT, pz + z + d],
        "faces": {},
    }
    rects = face_rects(u, v, w, h, d)
    for f in FACES:
        x0, y0, fw, fh = rects[f]
        uv = [round(x0 * UV_X, 4), round(y0 * UV_Y, 4),
              round((x0 + fw) * UV_X, 4), round((y0 + fh) * UV_Y, 4)]
        el["faces"][f] = {"uv": uv, "texture": "#0"}
    if rot:
        el["rotation"] = {"origin": [px, base_y + LIFT, pz], "axis": "x", "angle": -rot,
                          "rescale": False}
    return el


def build_bird_model():
    elements = []
    for p in PARTS:
        for box in p["boxes"]:
            elements.append(to_block(p["pivot"], box, p["rot"], p["mirror"]))
    identity = {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]}
    return {
        "textures": {"0": f"{NS}:all/pigeon", "particle": f"{NS}:all/pigeon"},
        "elements": elements,
        "display": {k: identity for k in [
            "thirdperson_righthand", "thirdperson_lefthand", "firstperson_righthand",
            "firstperson_lefthand", "gui", "head", "ground", "fixed", "none"]},
    }


def build_frame_model(idx):
    """One 128x176 sprite frame as a flat quad; 0.75 wide x 1.03 tall like the mod renderer."""
    u0 = (idx % 8) * 128
    v0 = (idx // 8) * 176
    identity = {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]}
    return {
        "textures": {"0": f"{NS}:all/pigeon", "particle": f"{NS}:all/pigeon"},
        "elements": [{
            "from": [-6, 0, 0],
            "to": [6, 16.5, 0],
            "faces": {"south": {"uv": [round((u0 + 128) * UV_X, 4), round(v0 * UV_Y, 4),
                                        round(u0 * UV_X, 4), round((v0 + 176) * UV_Y, 4)],
                                "texture": "#0"}},
        }],
        "display": {k: identity for k in [
            "thirdperson_righthand", "thirdperson_lefthand", "firstperson_righthand",
            "firstperson_lefthand", "gui", "head", "ground", "fixed", "none"]},
    }


def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def main():
    zf = zipfile.ZipFile(MOD_JAR)
    # --- texture
    os.makedirs(f"{BASE}/textures/all", exist_ok=True)
    with zf.open("assets/lanvexpigeon/textures/entity/pigeon.png") as src, \
            open(f"{BASE}/textures/all/pigeon.png", "wb") as dst:
        shutil.copyfileobj(src, dst)

    # --- sounds
    os.makedirs(f"{BASE}/sounds", exist_ok=True)
    sound_files = {}
    for n in zf.namelist():
        if n.startswith("assets/lanvexpigeon/sounds/") and n.endswith(".ogg"):
            name = os.path.basename(n)[:-4]
            sound_files[name] = True
            with zf.open(n) as src, open(f"{BASE}/sounds/{name}.ogg", "wb") as dst:
                shutil.copyfileobj(src, dst)
    sounds = {
        "pigeon.ambient": {"sounds": [{"name": f"{NS}:coo1"}, {"name": f"{NS}:coo2"},
                                      {"name": f"{NS}:coo3"}]},
        "pigeon.hurt":    {"sounds": [{"name": f"{NS}:hurt1"}, {"name": f"{NS}:hurt2"}]},
        "pigeon.death":   {"sounds": [{"name": f"{NS}:death"}]},
        "pigeon.step":    {"sounds": [{"name": f"{NS}:step"}]},
        "pigeon.dance":   {"sounds": [{"name": f"{NS}:dance"}]},
    }
    wjson(f"{BASE}/sounds.json", sounds)

    # --- 3D model + its item definition
    wjson(f"{BASE}/models/entity/pigeon.json", build_bird_model())
    wjson(f"{BASE}/items/pigeon.json",
          {"model": {"type": "minecraft:model", "model": f"{NS}:entity/pigeon"}})

    # --- 80 sprite frames + item definitions
    for i in range(80):
        wjson(f"{BASE}/models/frame/pigeon_{i:02d}.json", build_frame_model(i))
        wjson(f"{BASE}/items/pigeon_frame_{i:02d}.json",
              {"model": {"type": "minecraft:model", "model": f"{NS}:frame/pigeon_{i:02d}"}})

    print(f"texture -> {BASE}/textures/all/pigeon.png")
    print("sounds  ->", ", ".join(sorted(sound_files)))
    print(f"models  -> 1 bird + 80 frames; items -> 81")


if __name__ == "__main__":
    main()
