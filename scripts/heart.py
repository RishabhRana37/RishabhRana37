"""An anatomical heart, sculpted from scratch as a signed distance field, seen from the front.

The viewer's right is the patient's left, so the tip points down and to the right.
"""
import math
import bpy, numpy as np
from scipy import ndimage as nd
from skimage import measure
import scene as S
from scene import mat, box, rounded, rod, mesh, text

V3 = lambda *a: np.array(a, dtype=np.float32)

def cone(P, a, b, ra, rb, sq=(1, 1, 1)):
    """Distance to a capsule whose radius changes along its length."""
    sq = V3(*sq); P, a, b = P/sq, V3(*a)/sq, V3(*b)/sq
    d = b-a; t = np.clip(((P-a) @ d)/(d @ d), 0, 1)
    return np.linalg.norm(P-a-t[..., None]*d, axis=-1) - (ra+(rb-ra)*t)

def smooth_path(pts, n=40):
    p = np.array(pts, float); p = np.vstack([2*p[0]-p[1], p, 2*p[-1]-p[-2]]); out = []
    for i in range(1, len(p)-2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = p[i-1:i+3]; out.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return np.array(out+[p[-2]], np.float32)

def tube(P, pts, r, n=7):
    q = smooth_path(pts, n); rr = np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(r)), r) if np.ndim(r) else np.full(len(q), r)
    d = np.full(P.shape[:-1], 9, np.float32)
    for i in range(len(q)-1): d = np.minimum(d, cone(P, q[i], q[i+1], rr[i], rr[i+1]))
    return d

def blend(a, b, k):
    h = np.clip(.5+.5*(b-a)/k, 0, 1); return b+(a-b)*h - k*h*(1-h)

# great vessels: centre line, radius
AORTA = ([(-.08, .02, .55), (-.27, -.1, 1.0), (-.3, -.04, 1.42), (-.02, .12, 1.78), (.34, .34, 1.66), (.5, .5, 1.2), (.5, .55, .5)], .235)
ARCH = [([(-.19, .04, 1.6), (-.24, .03, 1.92), (-.3, .02, 2.2)], .105), ([(.02, .13, 1.75), (.03, .1, 2.05), (0, .08, 2.36)], .078), ([(.22, .26, 1.72), (.3, .24, 2.0), (.42, .22, 2.28)], .088)]
TRUNK = ([(.1, -.42, .45), (.13, -.42, .85), (.22, -.24, 1.2), (.36, .06, 1.34)], [.27, .245, .235, .21])
LPA = ([(.34, .04, 1.32), (.66, .16, 1.38), (1.06, .22, 1.24)], [.19, .16, .14]); RPA = ([(.3, .1, 1.3), (-.3, .3, 1.2), (-1.12, .26, 1.16)], [.18, .16, .14])
SVC = ([(-.74, .1, .5), (-.73, .08, 1.1), (-.68, .08, 1.86)], [.21, .185, .18]); IVC = ([(-.72, .22, -.1), (-.7, .26, -.5), (-.66, .28, -.86)], [.2, .19, .19])
PULV = [([(.5, .55, .75), (.85, .55, .82), (1.2, .5, .92)], .1), ([(.5, .6, .5), (.88, .6, .5), (1.2, .56, .5)], .095)]

# surface vessels: rough route (snapped to the surface), start and end radius
ART = [([(.02, -.5, .8), (-.12, -.62, .62), (-.42, -.7, .5), (-.62, -.7, .2), (-.66, -.6, -.15), (-.5, -.5, -.48)], .05, .03),
       ([(-.64, -.65, .02), (-.35, -.8, -.18), (-.02, -.85, -.45)], .026, .009), ([(-.62, -.6, -.2), (-.25, -.7, -.5), (.12, -.75, -.72), (.4, -.7, -.92)], .03, .01),
       ([(-.42, -.7, .5), (-.18, -.85, .28), (.02, -.9, .08)], .022, .008),
       ([(.42, -.2, .82), (.37, -.5, .6), (.42, -.75, .38), (.45, -.85, .05), (.5, -.85, -.35), (.56, -.75, -.72), (.62, -.55, -1.08)], .05, .016),
       ([(.43, -.8, .22), (.68, -.7, .02), (.92, -.5, -.22), (1.02, -.35, -.45)], .032, .01), ([(.46, -.85, -.08), (.7, -.75, -.3), (.95, -.55, -.62)], .028, .009),
       ([(.45, -.85, .02), (.25, -.85, -.12), (.1, -.85, -.32)], .018, .007), ([(.56, -.85, -.42), (.38, -.8, -.6), (.3, -.78, -.78)], .017, .007),
       ([(.7, -.7, .0), (.82, -.62, .14), (.96, -.45, .16)], .017, .007), ([(.74, -.72, -.33), (.8, -.65, -.52), (.88, -.55, -.78)], .016, .006),
       ([(.4, -.55, .58), (.74, -.42, .5), (1.0, -.2, .36), (1.1, 0, .1)], .04, .018)]
VEIN = [([(.5, -.7, .48), (.52, -.85, .2), (.55, -.85, -.1), (.58, -.82, -.4), (.64, -.7, -.76)], .034, .013), ([(.55, -.83, -.02), (.8, -.65, -.12), (1.0, -.42, -.28)], .021, .008),
        ([(-.3, -.75, .3), (-.2, -.85, -.02), (-.06, -.88, -.28)], .02, .008), ([(-.56, -.62, -.34), (-.2, -.7, -.62), (.2, -.72, -.86)], .022, .008)]

def build(quality=1.0):
    """Returns (mesh object, vessel objects, deform function)."""
    step = .0145/quality; lo, hi = V3(-1.3, -1.12, -1.55), V3(1.36, 1.02, 2.34)
    axes = [np.arange(lo[i], hi[i], step, dtype=np.float32) for i in range(3)]
    P = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    lv = blend(cone(P, (.36, .06, .14), (.6, -.2, -1.0), .68, .25, (1, .94, 1)), cone(P, (.45, .05, -.1), (.5, -.05, -.45), .62, .5), .1)
    rv = blend(cone(P, (-.3, -.2, .08), (.44, -.36, -.84), .58, .24, (1, .86, 1)), cone(P, (-.1, -.3, .2), (.1, -.42, .55), .42, .3), .22)
    vent = blend(lv, rv, .1)
    ra = blend(cone(P, (-.78, .06, .62), (-.76, .1, .08), .4, .42), cone(P, (-.62, -.3, .66), (-.36, -.52, .84), .27, .13), .16)
    la = blend(cone(P, (.0, .55, .62), (.5, .52, .6), .42, .42), cone(P, (.66, .1, .72), (.6, -.3, .74), .23, .12), .16)
    rnd = np.random.default_rng(4)
    noise = lambda s: (lambda f: f/f.std())(nd.gaussian_filter(rnd.standard_normal([a.size for a in axes]).astype(np.float32), s/step))
    n1, n2, n3 = noise(.16), noise(.055), noise(.022)
    atria = np.minimum(ra, la) + n2*.012                    # the auricles are wrinkled
    art = np.minimum(tube(P, *AORTA), np.minimum.reduce([tube(P, *b) for b in ARCH]))
    pul = blend(tube(P, *TRUNK), np.minimum(tube(P, *LPA), tube(P, *RPA)), .08); cava = np.minimum(tube(P, *SVC), tube(P, *IVC)); pv = np.minimum.reduce([tube(P, *b) for b in PULV])
    body = blend(vent, atria, .07)
    # fat sits in the grooves, along the surface vessels
    keep = np.full(vent.shape, 9, np.float32)
    for r, w in ((ART[0][0], .1), (ART[4][0], .085), (ART[11][0], .1), ([(-.5, -.62, .6), (-.1, -.72, .62), (.3, -.62, .66)], .15)): keep = np.minimum(keep, tube(P, r, w, 5))
    fat = np.clip(1 - (keep + n2*.035 + n1*.035)/.075, 0, 1) * np.clip(1-np.abs(body)/.2, 0, 1)
    fat = np.maximum(fat, np.clip(.5+1.6*(n1*.5+n2*.45-1.35), 0, 1)*(P[..., 2] > -.9))
    body = body - .035*nd.gaussian_filter(fat, 1.2) - n3*.0022
    great = np.minimum(np.minimum(art, pul), np.minimum(cava, pv))
    solid = blend(body, great, .055)
    # cut the vessel ends clean and hollow them
    cuts = [(b[0][-1], np.subtract(b[0][-1], b[0][-2]), r) for b, r in [(ARCH[0], .105), (ARCH[1], .078), (ARCH[2], .088), (LPA, .14), (RPA, .14), (SVC, .18), (IVC, .19), (PULV[0], .1), (PULV[1], .095)]]
    for end, d, r in cuts:
        d = V3(*d); d /= np.linalg.norm(d); e = V3(*end)-d*.07; Q = P-e; along = Q @ d; off = np.linalg.norm(Q-along[..., None]*d, axis=-1)
        near = off < r*2.2
        solid = np.where(near, np.maximum(solid, along-.0), solid)
        solid = np.maximum(solid, -np.maximum(off-r*.72, -(along+.34)))
    v, f, _, _ = measure.marching_cubes(solid, 0, spacing=(step,)*3); f = f[:, ::-1]
    pick = lambda field: nd.map_coordinates(field, (v/step).T, order=1)
    w = np.stack([pick(q) for q in (vent, atria, art, pul, np.minimum(cava, pv))], 1); w = np.exp(-np.clip(w, -.05, 1)*34); w /= w.sum(1, keepdims=True)
    lin = lambda h: np.array(S.lin(h)[:3])
    n_, n2_ = pick(n1)[:, None], pick(n2)[:, None]
    tones = np.stack([lin("#8E1E1A"), lin("#8A2A26"), lin("#D8917C"), lin("#B4737A"), lin("#7C5468")])
    c = w @ tones; c *= 1+.13*n_+.1*n2_
    fv = np.clip(pick(fat), 0, 1)[:, None]*(w[:, :1]+w[:, 1:2]); fv = np.clip(fv*1.25-.1, 0, 1)
    c = c*(1-fv*.88) + lin("#E8B872")*(1+.08*n2_)*fv*.88
    v = v+lo
    me = bpy.data.meshes.new("heart"); me.from_pydata(v.tolist(), [], f.tolist()); me.update()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    at = me.color_attributes.new("tone", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.hstack([np.clip(c, 0, 1), fv]).astype(np.float32).ravel())
    o = bpy.data.objects.new("heart", me); bpy.context.collection.objects.link(o); me.materials.append(flesh())

    # snap the surface vessels on to the muscle
    G = np.stack(np.gradient(body, step), -1)
    def snap(q, lift):
        q = q.copy()
        for _ in range(14):
            i = ((q-lo)/step).T; d = nd.map_coordinates(body, i, order=1, mode="nearest"); g = np.stack([nd.map_coordinates(G[..., k], i, order=1, mode="nearest") for k in range(3)], 1)
            q -= (np.clip(d-lift, -.12, .12)[:, None])*g/np.maximum(np.linalg.norm(g, axis=1, keepdims=True), .3)
        return q
    am = mat("artery", "#8F2119", .3, coat=.6, bump=.1, scale=25); vm = mat("vein", "#3E3048", .3, coat=.9, bump=.1, scale=25); vessels = []
    for group, m in ((ART, am), (VEIN, vm)):
        for pts, r0, r1 in group:
            q = smooth_path(pts, 12); k = np.linspace(0, 1, len(q)); jig = nd.gaussian_filter1d(rnd.standard_normal((len(q), 3)), 2.6, axis=0)*.055*np.sin(np.pi*k)[:, None]
            q = snap(q+jig, .004); q = nd.gaussian_filter1d(q, .8, axis=0, mode="nearest"); r = r0+(r1-r0)*k**.8
            cu = bpy.data.curves.new("v", "CURVE"); cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 1, 5
            s = cu.splines.new("POLY"); s.points.add(len(q)-1)
            for p, a, rad in zip(s.points, q, r): p.co, p.radius = (*a, 1), rad
            c_ = bpy.data.objects.new("v", cu); bpy.context.collection.objects.link(c_); cu.materials.append(m); vessels.append((c_, q))
    # how it moves: the ventricles squeeze and twist, the atria fill as they do
    A, B = V3(.1, 0, .5), V3(.8, -.2, -1.2); ax = (B-A)/np.linalg.norm(B-A)
    def deform(q, squeeze, fill):
        w = np.clip((.62-q[:, 2])/.75, 0, 1); w = (w*w*(3-2*w))[:, None]
        r = q-A; al = (r @ ax)[:, None]*ax; rad = r-al; a = .13*squeeze*w*np.clip((r @ ax)[:, None]/1.6, 0, 1)
        rad = rad*np.cos(a)+np.cross(ax, rad)*np.sin(a)
        out = A+al*(1-.05*squeeze*w)+rad*(1-.105*squeeze*w)
        up = np.exp(-((q-V3(-.75, 0, .4))**2).sum(1)/.2)[:, None]
        return (out + up*fill*.05*(q-V3(-.6, .1, .4)) + (q[:, 2:3] > .6)*np.clip(q[:, 2:3]-.6, 0, .5)*.03*squeeze*V3(-.4, 0, 1)).astype(np.float32)
    return o, v.astype(np.float32), vessels, deform

def flesh():
    m = bpy.data.materials.new("flesh"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    t = N.new("ShaderNodeVertexColor"); t.layer_name = "tone"
    co = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, math.radians(-38), 0); mp.inputs["Scale"].default_value = (5, 5, 46)
    fib = N.new("ShaderNodeTexNoise"); fib.inputs["Scale"].default_value = 1; fib.inputs["Detail"].default_value = 5; fib.inputs["Distortion"].default_value = .9
    fine = N.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 26; fine.inputs["Detail"].default_value = 6
    L.new(co.outputs["Generated"], mp.inputs[0]); L.new(mp.outputs[0], fib.inputs["Vector"]); L.new(co.outputs["Generated"], fine.inputs["Vector"])
    ramp = N.new("ShaderNodeMapRange"); ramp.inputs[1].default_value, ramp.inputs[2].default_value, ramp.inputs[3].default_value, ramp.inputs[4].default_value = .3, .7, .62, 1.25
    mul = N.new("ShaderNodeVectorMath"); mul.operation = "SCALE"
    L.new(fib.outputs["Fac"], ramp.inputs[0]); L.new(t.outputs["Color"], mul.inputs[0]); L.new(ramp.outputs[0], mul.inputs["Scale"]); L.new(mul.outputs[0], b.inputs["Base Color"])
    b1, b2 = N.new("ShaderNodeBump"), N.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value, b1.inputs["Distance"].default_value = .55, .025; b2.inputs["Strength"].default_value, b2.inputs["Distance"].default_value = .4, .018
    L.new(fib.outputs["Fac"], b1.inputs["Height"]); L.new(fine.outputs["Fac"], b2.inputs["Height"]); L.new(b1.outputs[0], b2.inputs["Normal"]); L.new(b2.outputs[0], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = .42; b.inputs["Coat Weight"].default_value = .55; b.inputs["Coat Roughness"].default_value = .14
    b.inputs["Subsurface Weight"].default_value = .22; b.inputs["Subsurface Radius"].default_value = (.12, .03, .015); b.inputs["Subsurface Scale"].default_value = .5
    return m

# ---------------------------------------------------------------- the scene: heart on a stand, monitor in time with it

def ecg(x):
    """One beat, x in 0..1."""
    g = lambda c, w, h: h*math.exp(-((x-c)/w)**2)
    return g(.14, .03, .13) + g(.262, .011, -.13) + g(.29, .013, 1) + g(.322, .012, -.28) + g(.52, .05, .24)

def scene():
    root = bpy.data.objects.new("root", None); bpy.context.collection.objects.link(root)
    o, v0, vessels, deform = build()
    for c in [o]+[c for c, _ in vessels]: c.parent = root
    root.location, root.scale, root.rotation_euler = (-1.25, -.35, 1.88), (.92,)*3, (0, 0, math.radians(-8))
    rod(.7, .09, (-1.02, -.2, .045), S.BLACK, bevel=.03, n=96); rod(.03, .95, (-1.0, .02, .5), S.STEEL)
    M = bpy.data.objects.new("mon", None); bpy.context.collection.objects.link(M); M.location, M.rotation_euler = (1.75, .6, 0), (0, 0, math.radians(-9))
    up = (math.pi/2, 0, 0); shell = mat("shell", "#E9ECEE", .38, coat=.3); scr = mat("screen", "#04080A", .1, coat=1); g = mat("trace_on", "#35FF7A", .3, emit=3.2); dimg = mat("grid", "#0C3A22", .6, emit=.25)
    W, H, z = 2.5, 1.75, 1.72
    rounded(W+.24, H+.34, .26, .13, (0, .14, z-.03), shell, M, .04).rotation_euler = up
    rounded(W, H, .02, .05, (0, 0, z+.04), scr, M, .004).rotation_euler = up
    rod(.07, .7, (0, .2, .45), S.STEEL, M); rounded(1.1, .75, .08, .12, (0, .2, .04), shell, M, .025)
    for i, c in enumerate(("#35B56A", "#D9A21B", "#9AA3AB")): rod(.035, .03, (.75+.14*i, 0, z-H/2-.055), mat("btn%d" % i, c, .4), M, "y", .008)
    for i in range(1, 10): box((.004, .002, H-.12), (-W/2+W*i/10, -.0115, z+.04), dimg, M, 0)
    for i in range(1, 7): box((W-.12, .002, .004), (0, -.0115, z+.04-H/2+H*i/7), dimg, M, 0)
    font = next(f for f in bpy.data.fonts if f.filepath.endswith("dela-gothic-one.ttf"))
    text("67", .42, (.88, -.02, z+.62), g, font, M, extrude=.001, rot=up)
    hz = .62; hp = [(.0, -.13), (-.13, .01), (-.13, .075), (-.075, .115), (0, .06), (.075, .115), (.13, .075), (.13, .01)]
    icon = mesh([(x, 0, y) for x, y in hp], [tuple(range(8))], g, M, smooth=False); icon.location = (.42, -.02, z+hz)
    line = []
    for _ in range(2):
        cu = bpy.data.curves.new("e", "CURVE"); cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", .017, 3; cu.materials.append(g)
        ob = bpy.data.objects.new("e", cu); bpy.context.collection.objects.link(ob); ob.parent = M; line.append(cu)
    dot = S.ball(.035, (0, 0, 0), mat("dot", "#D8FFE6", .3, emit=9), M)
    lamp = bpy.data.lights.new("l", "POINT"); lamp.color, lamp.shadow_soft_size = (.2, 1, .5), .4
    lo = bpy.data.objects.new("l", lamp); bpy.context.collection.objects.link(lo); lo.parent = M; lo.location = (-.3, -.7, z)
    pt = lambda x: (-W/2+.1+(W-.2)*x, -.022, z-.32+.72*ecg((2*x) % 1))
    def at(t):
        beat = (2*t) % 1; sq = math.exp(-((beat-.4)/.1)**2) if beat < .4 else math.exp(-((beat-.4)/.13)**2); fl = math.exp(-((beat-.2)/.07)**2)
        o.data.vertices.foreach_set("co", deform(v0, sq, 1-fl+sq*.4).ravel()); o.data.update()
        for c, q in vessels:
            d = deform(q, sq, 1-fl+sq*.4); s = c.data.splines[0]
            for p, a in zip(s.points, d): p.co = (*a, 1)
        for cu, (a, b) in zip(line, ((0, t), (t+.07, 1))):
            cu.splines.clear()
            if b-a > .004:
                n = max(2, int((b-a)*420)); s = cu.splines.new("POLY"); s.points.add(n-1)
                for i, p in enumerate(s.points): p.co = (*pt(a+(b-a)*i/(n-1)), 1)
        dot.location = pt(t); R = math.exp(-((beat-.3)/.045)**2); lamp.energy = 0; icon.scale = (1+.35*R,)*3
    return at
