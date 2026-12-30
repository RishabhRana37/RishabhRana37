"""The top loop: dusk falls, the robot drives through and wakes each letter, then daylight returns.

    python hero.py FRAMES_DIR --font FONT.ttf [--only 0,60] [--part 0/2]
"""
import argparse, math, pathlib
import bpy
from mathutils import Vector
import scene as S

FRAMES, START, END = 190, -9.4, 7.8
DRIVE = (.24, .86)                       # the robot crosses during this part of the loop
ease = lambda a, b, t: (lambda q: q*q*(3-2*q))(min(1, max(0, (t-a)/(b-a))))

def main():
    a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("--font", required=True); a.add_argument("--only"); a.add_argument("--part", default="0/1")
    a.add_argument("--width", type=int, default=1280); a.add_argument("--samples", type=int, default=64); a.add_argument("--still", action="store_true")
    a = a.parse_args(); out = pathlib.Path(a.out).resolve(); out.mkdir(exist_ok=True); S.FONT = pathlib.Path(a.font).resolve()
    h, R, W = S.setup(a.width, a.samples); C = bpy.context; sc = C.scene
    # split the name into letters
    t = bpy.data.objects["name"]; bpy.ops.object.select_all(action="DESELECT"); t.select_set(True); C.view_layer.objects.active = t
    bpy.ops.object.convert(target="MESH"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=.0005); bpy.ops.mesh.separate(type="LOOSE"); bpy.ops.object.mode_set(mode="OBJECT")
    letters = []
    for o in C.selected_objects:
        xs = [v.co.x for v in o.data.vertices]; m = S.LETTER.copy(); o.data.materials.clear(); o.data.materials.append(m); letters.append(((min(xs)+max(xs))/2, o, m.node_tree.nodes["Principled BSDF"]))
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = S.lin("#FF9A00")
    letters.sort(key=lambda q: q[0]); assert len(letters) == 11, len(letters)
    key = [(o, o.data.energy) for o in bpy.data.objects if o.type == "LIGHT"]; sky = sc.world.node_tree.nodes["Background"].inputs[1]; sky0 = sky.default_value
    head = bpy.data.materials["head"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; beams = []
    for s in (-1, 1):
        l = bpy.data.lights.new("h", "SPOT"); l.spot_size, l.spot_blend, l.shadow_soft_size, l.color = math.radians(58), .7, .05, (1, .93, .8)
        o = bpy.data.objects.new("h", l); C.collection.objects.link(o); o.parent = R; o.location = (.79, s*.3, .4); o.rotation_euler = (0, math.radians(-72), 0); beams.append(l)
    crest = max((h(x/50), x/50) for x in range(-100, 60))[1]
    def pose(t):
        night = ease(.03, .2, t)*(1-ease(.85, .99, t))
        for o, e in key: o.data.energy = e*(1-.93*night)
        sky.default_value = sky0*(1-.8*night); head.default_value = 1.5+22*night
        q = (t-DRIVE[0])/(DRIVE[1]-DRIVE[0]); x = START+(END-START)*q if 0 <= q <= 1 else -40
        S.pose(R, W, h, x)
        j = (x-(crest-.9))/2.3                               # the jump, off the top of the June hill
        if 0 < j < 1: R.location.z += 1.5*j*(1-j); R.rotation_euler.y += .16*math.sin(math.tau*j)*(1-.3*j)
        for l in beams: l.energy = 420*night if x > -20 else 0
        front = x+1.6
        for lx, o, b in letters:
            down = ease(.05+.008*(lx+5.4), .15+.008*(lx+5.4), t); d = front-lx      # sink in turn, rise when the robot is overhead
            if x > -20 and d > 0: u = min(1, d/1.15); up = 1-math.exp(-6*u)*math.cos(9*u) if u < 1 else 1
            else: up = 1 if t > DRIVE[1] else 0
            o.location.y = .165*down*(1-up)
            hot = 0 if up == 0 else 1; b.inputs["Emission Strength"].default_value = night*(1.15*min(1, max(0, up)) + (1.5*math.exp(-max(0, d)/1.3) if hot and x > -20 else 0))
    if a.still:
        pose(0); S.pose(R, W, h, 1.2); sc.render.filepath = str(out/"still.png"); bpy.ops.render.render(write_still=True); return
    k, n = map(int, a.part.split("/"))
    for i in ([int(v) for v in a.only.split(",")] if a.only else range(k, FRAMES, n)):
        p = out/f"{i:03}.png"
        if p.exists(): continue
        pose(i/FRAMES); sc.render.filepath = str(p); bpy.ops.render.render(write_still=True); print("frame", i, flush=True)

main()
