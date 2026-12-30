"""Models and renders the profile's top scene in Blender (pip install bpy).

    python scene.py OUT.png --t 0.5 --width 880 --samples 48
"""
import argparse, json, math, pathlib, random
import bpy
from mathutils import Vector

HERE = pathlib.Path(__file__).parent
WEEK_SPAN = 6.0          # the year covers x = -6 .. 6
TOP, HILL, DEPTH = 1.95, .68, 2.3
C = bpy.context

# ---------------------------------------------------------------- materials

def lin(h):
    v = [int(h[i:i+2], 16)/255 for i in (1, 3, 5)]
    return [c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in v] + [1]

def mat(name, colour, rough=.5, metal=0, coat=0, emit=0, bump=0, scale=60):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(colour)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .12
    if emit:
        b.inputs["Emission Color"].default_value = lin(colour); b.inputs["Emission Strength"].default_value = emit
    if bump:
        n, bp, tc = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump"), nt.nodes.new("ShaderNodeTexCoord")
        n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 6
        bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .02
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"]); nt.links.new(n.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

def mats():
    g = globals()
    g["PLASTER"] = mat("plaster", "#D3D7DA", .8, bump=.18, scale=38)
    g["FLOOR"] = mat("floor", "#CDD2D6", .9)
    g["TAPE"] = mat("tape", "#050506", .7, bump=.12, scale=90)
    g["LETTER"] = mat("letter", "#FFB000", .38, coat=.25)
    g["PCB"] = mat("pcb", "#07633F", .34, coat=.6)
    g["TRACE"] = mat("trace", "#1C8A5B", .3, coat=.5)
    g["EDGE"] = mat("edge", "#A9A171", .7)
    g["SILK"] = mat("silk", "#EDEFEA", .6)
    g["BLACK"] = mat("black", "#0B0C0F", .38, coat=.3)
    g["CHIP"] = mat("chip", "#15161A", .55)
    g["REDPCB"] = mat("redpcb", "#B3170F", .34, coat=.6)
    g["STEEL"] = mat("steel", "#C9CCD1", .26, 1, bump=.04, scale=120)
    g["GOLD"] = mat("gold", "#E2B04A", .25, 1)
    g["RUBBER"] = mat("rubber", "#131417", .85, bump=.25, scale=70)
    g["HUB"] = mat("hub", "#FFB000", .4, coat=.2)
    g["LIPO"] = mat("lipo", "#1637C9", .28, coat=.7, bump=.1, scale=9)
    g["WIRER"], g["WIREK"] = mat("wirer", "#C71A12", .4), mat("wirek", "#101114", .4)
    g["LED"] = mat("led", "#FF2A12", .3, emit=4)
    g["POWER"] = mat("power", "#46FF8A", .3, emit=7)
    g["WHITE"] = mat("white", "#EEF0EE", .45)

# ---------------------------------------------------------------- building blocks

def finish(o, m, parent=None, bevel=0, seg=3, smooth=True):
    if m: o.data.materials.append(m)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width, b.segments, b.limit_method = bevel, seg, "ANGLE"
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
        w = o.modifiers.new("w", "WEIGHTED_NORMAL"); w.keep_sharp = True
    if parent: o.parent = parent
    return o

def mesh(verts, faces, m, parent=None, **k):
    me = bpy.data.meshes.new("m"); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new("o", me); C.collection.objects.link(o)
    return finish(o, m, parent, **k)

def box(size, at, m, parent=None, bevel=.008, rot=0):
    x, y, z = (s/2 for s in size)
    v = [(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)]
    o = mesh(v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, parent, bevel=bevel)
    o.location, o.rotation_euler = at, (0, 0, rot); return o

def rounded(w, d, h, r, at, m, parent=None, bevel=.006, n=10):
    pts = [(cx*(w/2-r) + r*math.cos(a0+math.pi/2*i/n), cy*(d/2-r) + r*math.sin(a0+math.pi/2*i/n))
           for cx, cy, a0 in ((1, 1, 0), (-1, 1, math.pi/2), (-1, -1, math.pi), (1, -1, 1.5*math.pi)) for i in range(n+1)]
    k = len(pts)
    v = [(x, y, -h/2) for x, y in pts] + [(x, y, h/2) for x, y in pts]
    o = mesh(v, [tuple(reversed(range(k))), tuple(range(k, 2*k))] + [(i, (i+1) % k, k+(i+1) % k, k+i) for i in range(k)], m, parent, bevel=bevel)
    o.location = at; return o

def rod(r, length, at, m, parent=None, axis="z", bevel=.004, n=40, inner=0):
    v, f = [], []
    rings = [(r, -length/2), (r, length/2)] + ([(inner, length/2), (inner, -length/2)] if inner else [])
    for rr, z in rings: v += [(rr*math.cos(2*math.pi*i/n), rr*math.sin(2*math.pi*i/n), z) for i in range(n)]
    k = len(rings)
    for j in range(k if inner else 1):
        a, b = j*n, ((j+1) % k)*n
        f += [(a+i, a+(i+1) % n, b+(i+1) % n, b+i) for i in range(n)]
    if not inner: f += [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    o = mesh(v, f, m, parent, bevel=bevel)
    o.location = at; o.rotation_euler = {"z": (0, 0, 0), "y": (math.pi/2, 0, 0), "x": (0, math.pi/2, 0)}[axis]; return o

def ball(r, at, m, parent=None, sz=1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=24, ring_count=14, location=at)
    o = C.object; o.scale.z = sz; o.data.materials.append(m); bpy.ops.object.shade_smooth()
    if parent: o.parent = parent
    return o

def wire(pts, r, m, parent=None, smooth=True):
    c = bpy.data.curves.new("w", "CURVE"); c.dimensions, c.bevel_depth, c.bevel_resolution = "3D", r, 4
    s = c.splines.new("BEZIER" if smooth else "POLY")
    ps = s.bezier_points if smooth else s.points
    ps.add(len(pts)-1)
    for p, q in zip(ps, pts):
        if smooth: p.co = q; p.handle_left_type = p.handle_right_type = "AUTO"
        else: p.co = (*q, 1)
    o = bpy.data.objects.new("w", c); C.collection.objects.link(o); c.materials.append(m)
    if parent: o.parent = parent
    return o

def text(s, size, at, m, font, parent=None, extrude=.0015, bevel=0, rot=(0, 0, 0)):
    c = bpy.data.curves.new("t", "FONT"); c.body, c.size, c.extrude, c.bevel_depth, c.bevel_resolution = s, size, extrude, bevel, 4
    c.font = font; c.align_x, c.align_y = "CENTER", "CENTER"
    o = bpy.data.objects.new("t", c); C.collection.objects.link(o); c.materials.append(m)
    o.location, o.rotation_euler = at, rot
    if parent: o.parent = parent
    return o

# ---------------------------------------------------------------- the year

def year():
    data = json.loads((HERE / "contributions.json").read_text())
    w = [sum(n for _, n in week) for week in data["weeks"]]
    s = 3.3
    def raw(x):
        i = (x + WEEK_SPAN) / (2*WEEK_SPAN) * (len(w)-1)
        return sum(v*math.exp(-((k-i)/s)**2/2) for k, v in enumerate(w))
    top = max(raw(-7 + .05*i) for i in range(281))
    return lambda x: TOP + HILL * (raw(x)/top)**.8

# ---------------------------------------------------------------- the robot (drives along +x, wheels touch z = 0)

WHEEL, AXLE, CASTER = .235, -.42, .5
BIG = 1.42                                              # robot scale on the block

def robot(font):
    R = bpy.data.objects.new("robot", None); C.collection.objects.link(R)
    z = .34                                             # top of the main board
    rounded(1.42, .92, .045, .13, (0, 0, z-.0225), PCB, R)
    rounded(1.425, .925, .02, .13, (0, 0, z-.0225), EDGE, R, bevel=0)
    rnd = random.Random(4)
    for i in range(9):                                  # traces, routed at right angles and 45 degrees
        y0, x0 = -.36 + i*.09, -.6 + rnd.random()*.15
        y1 = max(-.4, min(.4, y0 + rnd.choice((-.09, .09, .045))))
        a, b = rnd.uniform(-.3, .1), rnd.uniform(.35, .6)
        wire([(x0, y0, z), (a, y0, z), (a+abs(y1-y0), y1, z), (b, y1, z)], .0045, TRACE, R, smooth=False)
        rod(.012, .004, (b, y1, z+.001), GOLD, R, bevel=0, n=16)
    for x, y in ((.61, .37), (.61, -.37), (-.61, .37), (-.61, -.37)):   # screws
        rod(.05, .006, (x, y, z+.002), GOLD, R, bevel=0); rod(.036, .03, (x, y, z+.015), STEEL, R, bevel=.008)
        box((.05, .009, .006), (x, y, z+.0305), CHIP, R, 0, rot=x*3+y)

    # ESP32 dev board on its headers
    ex, ez = .24, z+.115
    for y in (-.2, .2):
        box((.56, .045, .085), (ex, y, z+.045), BLACK, R, .004)
        for i in range(15): box((.013, .013, .05), (ex-.245+i*.035, y, ez+.03), GOLD, R, .002)
    rounded(.6, .47, .025, .02, (ex, 0, ez), BLACK, R, .003)
    rounded(.27, .27, .05, .012, (ex+.05, 0, ez+.04), STEEL, R, .007)
    text("ESP32", .068, (ex+.05, 0, ez+.0655), CHIP, font, R, rot=(0, 0, math.pi/2))
    ax = ex+.205                                        # antenna
    zig = [(ax, -.12, ez+.015)]
    for i in range(6):
        y = -.12 + i*.04; far = ax+.06 if i % 2 == 0 else ax
        zig += [(far, y, ez+.015), (far, y+.04, ez+.015)]
    wire(zig, .005, GOLD, R, smooth=False)
    box((.1, .12, .045), (ex-.27, 0, ez+.034), STEEL, R, .012)       # USB
    for y in (-.13, .13):
        box((.045, .045, .022), (ex-.2, y, ez+.022), STEEL, R, .004); rod(.013, .014, (ex-.2, y, ez+.038), BLACK, R, bevel=.002)
    ball(.012, (ex-.13, .16, ez+.018), POWER, R)

    # TB6612FNG motor driver
    tx = -.2
    rounded(.24, .38, .025, .012, (tx, 0, z+.075), REDPCB, R, .003)
    box((.1, .13, .035), (tx, 0, z+.103), CHIP, R, .005)
    for s in (-1, 1):
        for i in range(8): box((.008, .012, .008), (tx+(-.0405+i*.0116), s*.071, z+.093), STEEL, R, 0)
        box((.035, .36, .05), (tx+s*.1, 0, z+.036), BLACK, R, .003)
        for i in range(8): box((.012, .012, .035), (tx+s*.1, -.155+i*.0443, z+.098), GOLD, R, .002)
    for y in (-.13, .13): box((.03, .02, .016), (tx, y, z+.095), EDGE, R, .003)

    # battery, strap and leads
    rounded(.27, .7, .15, .05, (-.5, 0, z+.08), LIPO, R, .028)
    box((.1, .715, .158), (-.5, .02, z+.08), BLACK, R, .02)
    text("7.4V", .075, (-.5, -.27, z+.157), SILK, font, R, rot=(0, 0, math.pi/2))
    for d, m in ((0, WIRER), (.035, WIREK)):
        wire([(-.42, .34, z+.1+d*.3), (-.33, .43+d, z+.13), (-.17, .4+d, z+.12), (-.06, .33+d*.6, z+.05)], .014, m, R)
        for s in (-1, 1): wire([(tx-.1, s*(.12-d), z+.12), (tx-.13, s*(.27-d), z+.17), (-.33, s*(.44+d*.3), z+.08), (AXLE, s*(.47+d*.2), z-.09)], .010, m, R)
    box((.09, .11, .07), (-.02, .335, z+.035), WHITE, R, .008)

    # small parts
    for x, y in ((.02, -.33), (.09, -.33), (.45, .33), (.38, .33), (.31, .33)):
        box((.035, .02, .016), (x, y, z+.008), CHIP, R, .002)
        for s in (-1, 1): box((.008, .021, .017), (x+s*.0165, y, z+.008), STEEL, R, 0)
    for x, y in ((.2, -.35), (.3, -.35)):
        rod(.036, .1, (x, y, z+.05), CHIP, R, bevel=.007); rod(.032, .003, (x, y, z+.101), STEEL, R, bevel=0)

    # N20 gear motors and wheels
    wheels = []
    for s in (-1, 1):
        box((.13, .11, .105), (AXLE, s*.36, WHEEL), STEEL, R, .006)
        for q in (.31, .37, .41): box((.136, .006, .11), (AXLE, s*q, WHEEL), GOLD, R, .001)
        rod(.055, .2, (AXLE, s*.2, WHEEL), STEEL, R, "y", .006)
        box((.2, .1, .035), (AXLE, s*.34, z-.06), WHITE, R, .008)
        rod(.014, .2, (AXLE, s*.5, WHEEL), STEEL, R, "y")
        W = bpy.data.objects.new("wheel", None); C.collection.objects.link(W); W.parent = R
        W.location = (AXLE, s*.575, WHEEL); wheels.append(W)
        rod(WHEEL, .15, (0, 0, 0), RUBBER, W, "y", .022, 72, inner=.17)
        for i in range(36):                              # tread
            a = 2*math.pi*i/36
            o = box((.012, .145, .02), (math.cos(a)*(WHEEL-.003), 0, math.sin(a)*(WHEEL-.003)), RUBBER, W, .003); o.rotation_euler = (0, -a, 0)
        rod(.176, .125, (0, 0, 0), HUB, W, "y", .008, 64, inner=.142)
        rod(.045, .14, (0, 0, 0), HUB, W, "y", .008); rod(.016, .15, (0, 0, 0), STEEL, W, "y", .002)
        for i in range(5):
            a = 2*math.pi*i/5
            o = box((.13, .07, .04), (math.cos(a)*.092, 0, math.sin(a)*.092), HUB, W, .01); o.rotation_euler = (0, -a, 0)

    # ball caster, arm and the 16-sensor bar
    for s in (-1, 1):                                   # headlights
        rod(.05, .05, (.72, s*.3, z+.035), BLACK, R, "x", .01); rod(.038, .012, (.748, s*.3, z+.035), mat("head", "#FFF3D0", .2, emit=6), R, "x", .002)
    ball(.062, (CASTER, 0, .062), STEEL, R); rod(.082, .1, (CASTER, 0, .115), BLACK, R, bevel=.012)
    rod(.045, .16, (CASTER, 0, .24), BLACK, R)
    for y in (-.2, .2):
        box((.36, .07, .022), (.8, y, z-.034), WHITE, R, .006); rod(.022, .03, (.93, y, z-.04), GOLD, R, n=6)
    bar = z-.06
    rounded(.17, 1.3, .03, .025, (.93, 0, bar), BLACK, R, .004)
    for i in range(16):
        y = -.585 + i*.078
        box((.05, .042, .03), (.965, y, bar-.03), CHIP, R, .003)
        box((.022, .012, .009), (.9, y, bar+.019), SILK, R, .001)
        ball(.0155, (.985, y, bar+.018), LED, R)
    wire([(.86, .07, bar+.03), (.76, .08, bar+.09), (.62, .06, z+.06), (.56, .05, z+.02)], .012, WIREK, R)
    wire([(.86, .1, bar+.03), (.77, .11, bar+.08), (.64, .1, z+.05), (.56, .09, z+.02)], .012, WIRER, R)
    return R, wheels

def pose(R, wheels, h, x):
    """Put the rear wheels and the caster on the surface, wheels turned by the distance driven."""
    base, axle = (CASTER - AXLE)*BIG, AXLE*BIG
    a = math.atan2(h(x+base) - h(x), base)
    for _ in range(4): a = math.atan2(h(x+base*math.cos(a)) - h(x), base*math.cos(a))
    lift = max(0, *(h(x+u*math.cos(a)) - (h(x)+u*math.sin(a)) - .16*BIG for u in (.2*BIG, .45*BIG, .7*BIG)))
    R.rotation_euler = (0, -a, 0)
    R.location = (x - axle*math.cos(a), 0, h(x) - axle*math.sin(a) + lift + .012)
    R.scale = (BIG,)*3
    step, dist, q = .02, 0, -9.0
    while q < x: dist += math.hypot(step, h(q+step)-h(q)); q += step
    for w in wheels: w.rotation_euler = (0, dist/(WHEEL*BIG), 0)

# ---------------------------------------------------------------- set, light, camera

def stage(h, font):
    n, x0, x1 = 560, -11, 11
    xs = [x0+(x1-x0)*i/n for i in range(n+1)]
    prof = [(h(x), x) for x in xs]
    r, half = .05, DEPTH/2
    ring = [(-half, 0), (-half, -r)] + [(-half + r - r*math.cos(a), -r + r*math.sin(a)) for a in (math.pi/8, math.pi/4, 3*math.pi/8, math.pi/2)]
    ring += [(-y, z) for y, z in reversed(ring)]
    ring = ring[1:-1]
    v, f, k = [], [], len(ring)+2
    for z, x in prof: v += [(x, -half, 0)] + [(x, y, z+dz) for y, dz in ring] + [(x, half, 0)]
    for i in range(n):
        for j in range(k-1): a = i*k+j; f.append((a, a+1, a+k+1, a+k))
    mesh(v, f, PLASTER)
    w, v, f = .16, [], []                               # the line, laid on the surface
    for z, x in prof: v += [(x, -w, z+.004), (x, w, z+.004)]
    f = [(2*i, 2*i+2, 2*i+3, 2*i+1) for i in range(n)]
    mesh(v, f, TAPE)
    t = text("RISHABH RANA", 1.42, (0, -half-.05, .96), LETTER, font, extrude=.09, bevel=.014, rot=(math.pi/2, 0, 0))
    C.view_layer.update(); t.scale = (1, 1.08, 1); s = 10.7 / t.dimensions.x; t.scale = (s, s*1.08, 1); t.name = "name"
    # seamless backdrop
    p = [(-14, 0), (5, 0)] + [(5+4*math.sin(a), 4-4*math.cos(a)) for a in (math.pi/2*i/16 for i in range(1, 17))] + [(9, 16)]
    mesh([(x, y, z) for x in (-40, 40) for y, z in p], [(i, i+len(p), i+len(p)+1, i+1) for i in range(len(p)-1)], FLOOR)

def lights():
    def area(at, to, size, power, colour):
        l = bpy.data.lights.new("a", "AREA"); l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", *size, power, colour
        o = bpy.data.objects.new("a", l); C.collection.objects.link(o); o.location = at
        o.rotation_euler = (Vector(to)-Vector(at)).to_track_quat("-Z", "Y").to_euler()
    area((-6.5, -5, 9), (0, 0, 1.5), (2.6, 2.6), 1500, (1, .955, .9))
    area((8, -7, 5), (1, 0, 1.5), (6, 5), 150, (.88, .94, 1))
    area((3, 6, 8), (0, 0, 2), (9, 2), 380, (1, 1, 1))
    w = bpy.data.worlds.new("w"); C.scene.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.82, .88, .95, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .26

def camera(aspect):
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); C.collection.objects.link(o); C.scene.camera = o
    c.lens, c.sensor_width = 85, 36
    o.location = (1.5, -26.2, 11.2)
    o.rotation_euler = (Vector((0, 0, 2.02))-o.location).to_track_quat("-Z", "Y").to_euler()
    c.dof.use_dof, c.dof.focus_distance, c.dof.aperture_fstop = True, (Vector((0, -.6, 2))-o.location).length, .55

def setup(width, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = C.scene; s.render.engine = "CYCLES"
    p = C.preferences.addons["cycles"].preferences; p.compute_device_type = "METAL"; p.get_devices()
    for d in p.devices: d.use = d.type == "METAL"
    s.cycles.device, s.cycles.samples, s.cycles.use_denoising, s.cycles.denoiser = "GPU", samples, True, "OPENIMAGEDENOISE"
    s.cycles.use_adaptive_sampling, s.cycles.max_bounces, s.cycles.seed = True, 6, 1
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, round(width*.46/2)*2, 100
    s.render.use_persistent_data, s.cycles.denoising_use_gpu = True, True
    s.view_settings.view_transform = "Khronos PBR Neutral"; s.view_settings.exposure = -.1
    mats(); font = bpy.data.fonts.load(str(FONT))
    h = year(); stage(h, font); lights(); camera(.46)
    return h, *robot(font)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("--font", required=True)
    a.add_argument("--x", type=float, default=1.2); a.add_argument("--width", type=int, default=880); a.add_argument("--samples", type=int, default=48)
    a.add_argument("--close", action="store_true"); a = a.parse_args(); FONT = pathlib.Path(a.font).resolve()
    h, R, W = setup(a.width, a.samples)
    pose(R, W, h, a.x)
    if a.close:
        c = C.scene.camera; c.data.lens = 330; c.data.dof.aperture_fstop = 2.2
        c.rotation_euler = (Vector((a.x+.8, 0, h(a.x)+.45))-c.location).to_track_quat("-Z", "Y").to_euler()
    C.scene.render.filepath = str(pathlib.Path(a.out).resolve()); bpy.ops.render.render(write_still=True)
