"""Renders the four looping project scenes.

    python projects.py OUT_DIR --font FONT.ttf [--only offside] [--at 0.5]     (--at renders one still, 0..1 through the loop)
"""
import argparse, math, pathlib, random
import bpy, numpy as np
from mathutils import Vector
from PIL import Image
import scene as S, heart
from scene import text, mat, box, rounded, rod, ball, wire, mesh

TAU = 2*math.pi

def group(parent=None):
    o = bpy.data.objects.new("g", None); bpy.context.collection.objects.link(o); o.parent = parent; return o

def revolve(prof, m, parent=None, n=64, **k):
    v = [(r*math.cos(TAU*i/n), r*math.sin(TAU*i/n), z) for r, z in prof for i in range(n)]
    return mesh(v, [(j*n+i, j*n+(i+1) % n, (j+1)*n+(i+1) % n, (j+1)*n+i) for j in range(len(prof)-1) for i in range(n)], m, parent, **k)

def glow(m, strength): m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = strength

def clear(name, colour, ior=1.45, alpha=1, emit=0):
    m = mat(name, colour, .02, emit=emit); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Transmission Weight"].default_value = 1 if alpha == 1 else 0; b.inputs["IOR"].default_value = ior; b.inputs["Alpha"].default_value = alpha
    return m

# ---------------------------------------------------------------- Chakravyuh: a cyclone, watched from orbit

def storm_clouds():
    """A satellite-style storm: noise dragged round a log spiral. Half a turn maps it on to itself, so it loops."""
    from scipy import ndimage as nd
    n, R = 560, 2.36; a = np.linspace(-R, R, n); X, Y = np.meshgrid(a, a, indexing="ij"); r = np.hypot(X, Y)+1e-6; th = np.arctan2(Y, X)
    rng = np.random.default_rng(11); f = []
    for sig, amp in ((26, 1), (11, .62), (5, .42), (2.2, .26)):
        g = nd.gaussian_filter(rng.standard_normal((900, 900)), sig, mode="wrap"); f.append(amp*g/g.std())
    field = sum(f); tw = th + 1.75*np.log(r/.3)
    def samp(rot): return nd.map_coordinates(field, [450+(r*np.cos(tw+rot))*150, 450+(r*np.sin(tw+rot))*150], order=1, mode="wrap")
    q = (samp(0)+samp(math.pi))/1.9
    arms = .5+.5*np.cos(2*tw); fine = sum(f[2:]); fine = nd.map_coordinates(fine, [450+(r*np.cos(tw))*260, 450+(r*np.sin(tw))*260], order=1, mode="wrap"); fine = (fine+fine[::-1, ::-1])/1.4
    core = np.exp(-(r/.78)**4); d = arms*1.15*np.exp(-(r/2.05)**6)+core*1.15+q*.3+fine*.3-.46-.5*np.clip(r/2.3, 0, 1)**4
    eye = np.clip((r-.15)/.08, 0, 1); d = np.clip(d, 0, 1.3)*eye*np.clip((2.34-r)/.2, 0, 1)
    d = nd.gaussian_filter(d, .7); z = nd.gaussian_filter(.5+.26*np.exp(-((r-.34)/.24)**2)*eye+.2*d+.035*fine*np.clip(d, 0, 1)-.05*r, 2.1)
    V = np.stack([X, Y, z], -1).reshape(-1, 3); idx = np.arange(n*n).reshape(n, n)
    F = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4); F = F[d.reshape(-1)[F].max(1) > .01]
    me = bpy.data.meshes.new("storm"); me.from_pydata(V.tolist(), [], F.tolist()); me.update(); me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    c = me.color_attributes.new("d", "FLOAT_COLOR", "POINT"); dd = np.clip(d, 0, 1).reshape(-1); c.data.foreach_set("color", np.stack([dd, dd, dd, np.ones_like(dd)], 1).astype(np.float32).ravel())
    m = mat("clouds", "#FBFCFD", 1); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Subsurface Weight"].default_value = .2; b.inputs["Specular IOR Level"].default_value = 0
    vc, mr = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeMapRange"); vc.layer_name = "d"; mr.inputs[1].default_value, mr.inputs[2].default_value = .02, .55
    nt.links.new(vc.outputs["Color"], mr.inputs[0]); nt.links.new(mr.outputs[0], b.inputs["Alpha"])
    o = bpy.data.objects.new("storm", me); bpy.context.collection.objects.link(o); me.materials.append(m); return o

def cyclone():
    sea = mat("sea", "#0B3F7A", .16, coat=.8, bump=.5, scale=5)
    rod(2.55, .34, (0, 0, .17), sea, bevel=.05, n=128)
    coast = lambda y: 1.35 + .16*math.sin(3.1*y+.6) + .07*math.sin(8*y)
    pts = [(coast(y), y) for y in [-2.02 + 4.04*i/60 for i in range(61)]]
    pts = [p for p in pts if math.hypot(*p) < 2.5]
    a1, a0 = math.atan2(pts[-1][1], pts[-1][0]), math.atan2(pts[0][1], pts[0][0])
    pts += [(2.5*math.cos(a1+(a0-a1)*i/30), 2.5*math.sin(a1+(a0-a1)*i/30)) for i in range(31)]
    n = len(pts)
    def land(z0, z1, k, m):
        q = [(1.95+(x-1.95)*k, y*k) for x, y in pts]
        mesh([(x, y, z0) for x, y in q] + [(x, y, z1) for x, y in q], [tuple(reversed(range(n))), tuple(range(n, 2*n))] + [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)], m, smooth=False)
    land(.3, .372, 1, mat("sand", "#E3CFA0", .9)); land(.3, .43, .93, mat("grass", "#4F9A52", .9, bump=.4, scale=30))
    G = storm_clouds()
    hot = mat("track", "#FFB000", .4, emit=1.6)
    end = Vector((1.85, -.75, .46)); start = Vector((0, 0, .62))
    arc = lambda t: start.lerp(end, t) + Vector((0, -.25*math.sin(math.pi*t), .95*math.sin(math.pi*t)))
    dots = [ball(.032, arc(i/14), hot) for i in range(15)]
    pin = revolve([(0, 0), (.04, .1), (.12, .26), (.17, .4), (.15, .52), (.08, .6), (0, .62)], mat("pin", "#E3190F", .3, coat=.5)); pin.location = end
    ball(.065, end+Vector((0, -.15, .42)), S.WHITE)
    sat = group()
    box((.3, .3, .36), (0, 0, 0), S.GOLD, sat, .02); rod(.03, 1.5, (0, 0, 0), S.STEEL, sat, "x")
    cell = mat("cell", "#12276B", .2, .3, coat=.8)
    for s in (-1, 1):
        box((.72, .38, .02), (s*.62, 0, 0), cell, sat, .004)
        for i in range(5): box((.008, .385, .026), (s*(.27+i*.175), 0, 0), S.STEEL, sat, 0)
        box((.72, .008, .026), (s*.62, 0, 0), S.STEEL, sat, 0)
    revolve([(.03, -.2), (.1, -.22), (.17, -.28), (.2, -.33), (.19, -.33), (.1, -.24), (0, -.215)], S.WHITE, sat); ball(.02, (0, 0, -.33), S.LED, sat)
    beam = mesh([(-1.9, .5, 2.55)] + [(math.cos(TAU*i/48)*.8-.55, math.sin(TAU*i/48)*.8, .66) for i in range(48)], [(0, i+1, (i+1) % 48+1) for i in range(48)], clear("beam", "#FFC94A", 1.0, .06, .3))
    bolt = bpy.data.lights.new("bolt", "POINT"); bolt.color, bolt.shadow_soft_size = (.75, .85, 1), .12
    lo = bpy.data.objects.new("bolt", bolt); bpy.context.collection.objects.link(lo)
    def at(t):
        G.rotation_euler.z = t*math.pi
        sat.location = (-1.9, .5, 2.72+.05*math.sin(TAU*t)); sat.rotation_euler = (math.radians(14), math.radians(-20), math.radians(24)+.05*math.sin(TAU*t))
        for i, d in enumerate(dots): d.scale = (1+1.1*math.exp(-(((i/15-2*t) % 1-.5)/.09)**2),)*3
        bolt.energy, where = 0, (.5, -.5, .5)
        for t0, w, e in ((.22, (.55, -.55, .55), 90), (.29, (.6, -.5, .5), 45), (.68, (-.8, -.5, .5), 80)):
            if 0 <= t-t0 < .035: bolt.energy, where = e, w
        lo.location = where
    return at

# ---------------------------------------------------------------- GoldenHour: an ambulance racing the hourglass

def hourglass():
    gold = mat("brass", "#F2A81D", .22, 1); sandm = mat("goldsand", "#FFB21A", .8, emit=.25, bump=.5, scale=60)
    rod(2.45, .12, (0, 0, .06), S.PLASTER, bevel=.03, n=128); before = None
    ring = rod(2.32, .02, (0, 0, .125), mat("asphalt", "#16181C", .85, bump=.35, scale=60), n=128, inner=1.5, bevel=0)
    for i in range(24):
        a = TAU*i/24; box((.26, .035, .01), (1.91*math.cos(a), 1.91*math.sin(a), .142), S.HUB, None, 0, a+math.pi/2)
    before = set(bpy.data.objects); B, top = .14, 3.3
    for z in (B+.07, top): rod(1.02, .14, (0, 0, z), gold, bevel=.035, n=96); rod(.88, .06, (0, 0, z+(.1 if z < 1 else -.1)), gold, bevel=.02, n=96)
    for i in range(3):
        a = TAU*i/3+.5; x, y = .9*math.cos(a), .9*math.sin(a)
        rod(.045, top-B, (x, y, (top+B)/2), gold)
        for z in (.75, 1.75, 2.75): ball(.075, (x, y, z), gold)
    mid, half = 1.76, 1.36
    R = lambda q: .06 + .68*math.sin(math.pi/2*min(1, abs(q)/.62))**1.7 if abs(q) < .62 else .74*(1-max(0, (abs(q)-.72)/.28)**3*.35)
    outer = [(R(q), mid+q*half) for q in [-1+2*i/80 for i in range(81)]]
    revolve(outer + [(r-.025, z) for r, z in reversed(outer)] + outer[:1], clear("glass", "#FFFFFF", 1.3))
    fill = lambda q0, q1, cap: revolve([(0, mid+q0*half)] + [(max(.001, R(q0+(q1-q0)*i/30)-.04), mid+(q0+(q1-q0)*i/30)*half) for i in range(31)] + cap, sandm)
    fill(.03, .56, [(.35, mid+.5*half), (0, mid+.42*half)]); fill(-.98, -.62, [(.4, mid-.5*half), (.12, mid-.4*half), (0, mid-.38*half)])
    rod(.016, .55*half, (0, 0, mid-.2*half), sandm, bevel=0, n=12)
    rnd, grains = random.Random(5), []
    for i in range(46): grains.append((rnd.random(), rnd.gauss(0, .018), rnd.gauss(0, .018), ball(rnd.uniform(.016, .03), (0, 0, 0), sandm)))
    HG = group(); HG.scale = (.8,)*3; HG.location.z = .025
    for o in set(bpy.data.objects)-before-{HG}: o.parent = HG
    A = group(); red = mat("stripe", "#E3190F", .35, coat=.5); dark = mat("window", "#0B1016", .08, coat=1)
    rounded(.78, .5, .52, .05, (-.16, 0, .46), S.WHITE, A, .03); rounded(.42, .48, .2, .05, (.4, 0, .3), S.WHITE, A, .03)
    cab = mesh([(.16, y, .38) for y in (-.23, .23)] + [(.56, y, .38) for y in (-.23, .23)] + [(.2, y, .66) for y in (-.21, .21)] + [(.4, y, .66) for y in (-.21, .21)],
               [(0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6)], S.WHITE, A, bevel=.02)
    w = mesh([(.558, -.19, .41), (.558, .19, .41), (.428, .18, .635), (.428, -.18, .635)], [(0, 1, 2, 3)], dark, A)
    for s in (-1, 1):
        mesh([(.24, s*.236, .41), (.5, s*.236, .41), (.4, s*.224, .62), (.25, s*.224, .62)], [(0, 1, 2, 3)], dark, A)
        box((.79, .012, .09), (-.16, s*.252, .4), red, A, .003); box((.42, .012, .06), (.4, s*.243, .31), red, A, .003)
        box((.3, .012, .13), (-.22, s*.252, .575), mat("blue", "#1C4FD0", .35, coat=.5), A, .003)
        ball(.035, (.6, s*.17, .3), mat("lamp", "#FFF6D8", .2, emit=5), A)
    wheels = []
    for x in (-.36, .38):
        for s in (-1, 1):
            q = group(A); q.location = (x, s*.22, .13); wheels.append(q); rod(.13, .1, (0, 0, 0), S.RUBBER, q, "y", .02)
            rod(.07, .105, (0, 0, 0), S.STEEL, q, "y", .008)
            for j in range(5): rod(.014, .115, (.045*math.cos(TAU*j/5), 0, .045*math.sin(TAU*j/5)), S.BLACK, q, "y", 0, 10)
    rl, bl = mat("beaconR", "#FF2412", .3, emit=8), mat("beaconB", "#1E5BFF", .3, emit=8)
    box((.1, .2, .07), (.1, -.12, .755), rl, A, .02); box((.1, .2, .07), (.1, .12, .755), bl, A, .02)
    lamps = []
    for c, y in (((1, .1, .05), -.12), ((.1, .3, 1), .12)):
        l = bpy.data.lights.new("b", "POINT"); l.color, l.shadow_soft_size = c, .08
        o = bpy.data.objects.new("b", l); bpy.context.collection.objects.link(o); o.parent = A; o.location = (.1, y, .95); lamps.append(l)
    A.scale = (1.2,)*3
    def at(t):
        a = -math.radians(62) + TAU*t
        A.location = (1.91*math.cos(a), 1.91*math.sin(a), .135); A.rotation_euler.z = a+math.pi/2+.1
        for q in wheels: q.rotation_euler.y = TAU*t*12
        on = int(t*16) % 2
        glow(rl, 14 if on else .4); glow(bl, .4 if on else 14); lamps[0].energy, lamps[1].energy = (16, 0) if on else (0, 16)
        for p, x, y, g in grains:
            f = (p+3*t) % 1; g.location = (x*(1+f*2), y*(1+f*2), mid-.02-.4*half*f*f-.1*half*f)
    return at

# ---------------------------------------------------------------- Offside: the shot the model saw coming

def football(r, parent):
    g = (1+5**.5)/2
    V = [Vector(v) for a in (-1, 1) for b in (-g, g) for v in ((0, a, b), (a, b, 0), (b, 0, a))]
    near = lambda i: [j for j in range(12) if j != i and (V[i]-V[j]).length < 2.1]
    def patch(corners, m):
        c = sum(corners, Vector())/len(corners); n = c.normalized(); ax = (corners[0]-c).normalized(); ay = n.cross(ax)
        cs = sorted(corners, key=lambda p: math.atan2((p-c).dot(ay), (p-c).dot(ax)))
        rim = [cs[i].lerp(cs[(i+1) % len(cs)], j/6) for i in range(len(cs)) for j in range(6)]; N = len(rim)
        v, f = [], []
        for ring in range(1, 9):
            s = ring/8; v += [tuple(c.lerp(p, s).normalized()*r*(1-.045*s**10)) for p in rim]
        v.append(tuple(n*r)); L = len(v)-1
        f = [(L, i, (i+1) % N) for i in range(N)] + [(k*N+i, (k+1)*N+i, (k+1)*N+(i+1) % N, k*N+(i+1) % N) for k in range(7) for i in range(N)]
        mesh(v, f, m, parent)
    lw, lb = mat("leather", "#F6F6F2", .35, coat=.4), mat("leatherb", "#101116", .35, coat=.4)
    for i in range(12): patch([V[i].lerp(V[j], 1/3) for j in near(i)], lb)
    for i in range(12):
        for j in near(i):
            for k in near(j):
                if i < j < k and k in near(i): patch([V[a].lerp(V[b], 1/3) for a in (i, j, k) for b in (i, j, k) if a != b], lw)

def shot():
    W = group(); W.rotation_euler.z = math.radians(27); W.location = (-.1, .25, 0)
    g1, g2 = mat("turf1", "#3E9B48", .95, bump=1, scale=70), mat("turf2", "#338640", .95, bump=1, scale=70)
    rounded(5.3, 3.5, .26, .06, (0, 0, .13), S.PLASTER, W, .03)
    for i in range(8): box((.6375, 3.36, .06), (-2.231+i*.6375, 0, .27), g1 if i % 2 else g2, W, 0)
    top = .302
    line = lambda w, d, x, y: box((w, d, .006), (x, y, top), S.WHITE, W, 0)
    line(.05, 3.2, 1.75, 0); line(1.5, .05, 1.0, 1.3); line(1.5, .05, 1.0, -1.3); line(.05, 2.65, .27, 0); rod(.05, .008, (-.05, 0, top), S.WHITE, W, bevel=0)
    arc = [(-.05+.62*math.cos(a), .62*math.sin(a), top+.002) for a in [math.radians(121)+math.radians(118)*i/30 for i in range(31)]]
    mesh([(x*(1 if j else 1), y, z) for x, y, z in arc for j in (0, 1)], [], S.WHITE, W) if False else wire(arc, .02, S.WHITE, W)
    gx, gw, gh, gd = 1.75, 1.0, 1.25, .72
    for y in (-gw, gw): rod(.045, gh, (gx, y, top+gh/2), S.WHITE, W)
    rod(.045, 2*gw+.09, (gx, 0, top+gh), S.WHITE, W, "y")
    netm = mat("net", "#F4F5F6", .6)
    nu, nv, V, E = 26, 20, [], []                          # the back and roof of the net, as one sheet
    def rest(i, j):
        y = -gw + 2*gw*i/nu; s = j/nv
        if s < .3: q = s/.3; return Vector((gx+gd*.55*q, y, top+gh-.05*math.sin(math.pi*q)))
        q = (s-.3)/.7; return Vector((gx+gd*(.55+.45*q)+.05*math.sin(math.pi*q), y, top+gh*(1-q)))
    R = [rest(i, j) for i in range(nu+1) for j in range(nv+1)]
    for i in range(nu+1):
        for j in range(nv+1):
            a = i*(nv+1)+j
            if i < nu: E.append((a, a+nv+1))
            if j < nv: E.append((a, a+1))
    n0 = len(R)
    for y in (-gw, gw):                                    # sides
        for i in range(7):
            for j in range(13):
                z = top+gh*j/12; d = gd*(1-.45*j/12)*i/6; R.append(Vector((gx+d, y, z))); a = len(R)-1
                if i: E.append((a, a-13))
                if j: E.append((a, a-1))
    me = bpy.data.meshes.new("net"); me.from_pydata(R, E, []); net = bpy.data.objects.new("net", me); bpy.context.collection.objects.link(net); net.parent = W
    def strands():                                         # give every string thickness
        ng = net.modifiers.new("t", "NODES"); tree = bpy.data.node_groups.new("t", "GeometryNodeTree"); ng.node_group = tree
        tree.interface.new_socket("g", in_out="INPUT", socket_type="NodeSocketGeometry"); tree.interface.new_socket("g", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        N, L = tree.nodes, tree.links; i, o = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
        a, b, c, d = N.new("GeometryNodeMeshToCurve"), N.new("GeometryNodeCurvePrimitiveCircle"), N.new("GeometryNodeCurveToMesh"), N.new("GeometryNodeSetMaterial")
        b.inputs["Resolution"].default_value = 6; b.inputs["Radius"].default_value = .0075; d.inputs["Material"].default_value = netm
        L.new(i.outputs[0], a.inputs[0]); L.new(a.outputs[0], c.inputs["Curve"]); L.new(b.outputs[0], c.inputs["Profile Curve"]); L.new(c.outputs[0], d.inputs[0]); L.new(d.outputs[0], o.inputs[0])
    strands()
    r = .21; B = group(W); football(r, B)
    s0, hit = Vector((-1.75, -.62, top+r)), Vector((gx+gd*.72, .55, top+.92))
    def fly(q, end=hit, bend=-.75): return s0.lerp(end, q) + Vector((0, bend*math.sin(math.pi*q)*(1-.2*q), .62*math.sin(math.pi*q)*(1-.1*q)))
    hot, dim = mat("best", "#FFB000", .4, emit=1.3), clear("other", "#FFFFFF", 1, .42)
    for y, z, b in ((-.6, .3, .1), (0, .95, -.25), (-.75, 1.0, .35), (.1, .25, -.4)):
        wire([fly(i/12, Vector((gx, y, top+z)), b) for i in range(1, 13)], .011, dim, W)
    trail = [ball(.034, fly(i/22*.93), hot, W) for i in range(1, 23)]
    line(.03, 3.2, .95, 0).data.materials[0] = mat("offline", "#FFB000", .6, emit=.4)
    T0, T1, T2 = .24, .5, .92                              # kick, hits the net, gone
    def at(t):
        wob, spin, size = 0, 0, 1
        if t < T0:
            q = t/T0; h = 3.2*max(0, 1-(q/.42)**2) if q < .42 else .42*max(0, 1-((q-.61)/.19)**2) if q < .8 else .1*max(0, 1-((q-.9)/.1)**2)
            p = s0+Vector((0, 0, h))
        elif t < T1: q = (t-T0)/(T1-T0); p = fly(q); spin = q*9
        else:
            q = min(1, (t-T1)/(T2-T1)); wob = .3*math.exp(-5*q)*math.cos(q*15)
            fall = min(1, q/.4); z = hit.z-(hit.z-top-r)*fall**2
            if q > .4: z = top+r+.16*max(0, 1-((q-.53)/.13)**2)
            p = Vector((hit.x+max(-.02, wob*.6)-.42*q, hit.y-.25*q, z)); spin = 9-q*3
            if t > T2: size = max(.001, 1-(t-T2)/(1-T2)*1.4)
        B.location, B.rotation_euler, B.scale = p, (spin*.4, spin, 0), (size,)*3
        for i, v in enumerate(R):
            c = v
            if i < n0 and wob: c = v+Vector((wob*math.exp(-((v.y-hit.y)**2+(v.z-hit.z)**2)/.13), 0, 0))
            me.vertices[i].co = c
        me.update()
        for i, d in enumerate(trail):
            f = (i+1)/22*.93; on = 1 if t < T0 or t > .97 else 0
            if T0 <= t < T1: on = 1 if (t-T0)/(T1-T0) < f else 0
            d.scale = (max(.001, on*(1+.5*math.sin(TAU*(f*2-t*6)))),)*3
    return at

# ---------------------------------------------------------------- Pukar: an SOS carried by strangers' phones, after dark

def phone_screen(kind, p, out):
    """Draws one phone's display. p is that phone's own progress, 0..1."""
    from PIL import ImageDraw, ImageFont, ImageFilter
    W, H = 420, 900; F = lambda n: ImageFont.truetype(str(S.FONT.parent/"sans.ttf"), n)
    im = Image.new("RGB", (W, H), "#07090D"); d = ImageDraw.Draw(im); mid = lambda y, s, n, c: d.text((W/2, y), s, font=F(n), fill=c, anchor="mm")
    grey, white, red, green, amber = "#8C95A1", "#F3F5F7", "#F0332B", "#22C46B", "#FFB52E"
    d.text((34, 40), "02:14", font=F(27), fill=white, anchor="lm"); d.rounded_rectangle((338, 28, 382, 50), 6, outline=grey, width=3); d.rectangle((343, 33, 354 if kind == 0 else 366, 45), fill=red if kind == 0 else white)
    if kind == 2:
        for i in range(4): d.rectangle((286+i*10, 50-(i+1)*6, 292+i*10, 50), fill=white)
    else: d.text((326, 40), "No service", font=F(21), fill=grey, anchor="rm")
    on = p > 0; done = p >= 1; c = {0: red, 1: amber, 2: green}[kind]
    if not on and kind:
        mid(300, "02:14", 112, white); mid(385, "Mesh ready", 29, grey); im.save(out); return
    halo = Image.new("RGB", (W, H), "#07090D"); hd = ImageDraw.Draw(halo); q = min(1, p)
    for i in range(3):
        f = (q*2+i/3) % 1; r = 104+92*f; k = (1-f)*.55 if not done else 0
        hd.ellipse((W/2-r, 335-r, W/2+r, 335+r), outline=tuple(int(int(c[j:j+2], 16)*k) for j in (1, 3, 5)), width=7)
    im.paste(Image.composite(halo, im, halo.convert("L").point(lambda v: 255 if v > 14 else 0)))
    d = ImageDraw.Draw(im); d.ellipse((W/2-104, 231, W/2+104, 439), fill=c)
    if kind == 0: mid(334, "SOS", 78, "#FFFFFF")
    elif kind == 1:
        d.rounded_rectangle((168, 326, 252, 388), 11, fill="#07090D"); d.arc((180, 280, 240, 340), 180, 360, fill="#07090D", width=12); d.rectangle((180, 308, 191, 330), fill="#07090D"); d.rectangle((229, 308, 240, 330), fill="#07090D")
    else: d.line((162, 338, 198, 374, 262, 300), fill="#FFFFFF", width=19, joint="curve")
    head = {0: ("Sending SOS", "SOS sent"), 1: ("Relaying SOS", "Passed on"), 2: ("SOS received", "SOS received")}[kind][done]
    mid(530, head, 47, white)
    for i, l in enumerate({0: ("No network. Using", "phones nearby."), 1: ("Encrypted. This phone", "can't read it."), 2: ("Online. Forwarded to", "the command centre.")}[kind]): mid(592+i*39, l, 29, grey)
    d.rounded_rectangle((52, 712, 368, 726), 7, fill="#20252D"); d.rounded_rectangle((52, 712, 52+max(14, 316*q), 726), 7, fill=c)
    mid(768, {0: "Hop 0", 1: "Hop 1", 2: "Hop 2"}[kind], 26, grey); im.save(out)

def phones():
    import tempfile
    tmp = pathlib.Path(tempfile.mkdtemp()); sc = bpy.context.scene
    for l in [o for o in bpy.data.objects if o.type == "LIGHT"]: l.data.energy *= .2; l.data.color = (.55, .72, 1)
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.2, .32, .6, 1); sc.world.node_tree.nodes["Background"].inputs[1].default_value = .3
    f = S.FLOOR.node_tree.nodes["Principled BSDF"]; f.inputs["Base Color"].default_value = S.lin("#3A434F"); f.inputs["Roughness"].default_value = .23
    tc, no, bp, mr = (S.FLOOR.node_tree.nodes.new("ShaderNode"+k) for k in ("TexCoord", "TexNoise", "Bump", "MapRange")); L = S.FLOOR.node_tree.links
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 1.6, 9; mr.inputs[1].default_value, mr.inputs[2].default_value, mr.inputs[3].default_value, mr.inputs[4].default_value = .42, .6, .06, .5     # wet patches
    L.new(tc.outputs["Object"], no.inputs["Vector"]); L.new(no.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], f.inputs["Roughness"]); L.new(no.outputs[0], bp.inputs["Height"]); bp.inputs["Strength"].default_value = .12; L.new(bp.outputs[0], f.inputs["Normal"])
    frame, glass, lensm = mat("frame", "#3A3D44", .24, 1), mat("pglass", "#020304", .05, coat=1), mat("plens", "#0A1230", .05, coat=1)
    up, where, screens = (math.pi/2, 0, 0), [(-3.3, .1, .3), (0, .55, .02), (3.3, .1, -.28)], []
    for x, y, rz in where:
        P = group(); P.location, P.rotation_euler = (x, y, .06), (math.radians(-9), 0, rz)
        for w, h, d, r, yy, m, b in ((1.3, 2.7, .13, .2, 0, frame, .035), (1.255, 2.655, .02, .18, -.064, glass, .008)): rounded(w, h, d, r, (0, yy, 1.35), m, P, b, n=16).rotation_euler = up
        for z, l in ((1.95, .17), (1.7, .17)): box((.02, .035, l), (-.655, 0, z), frame, P, .008)
        box((.02, .035, .26), (.655, 0, 1.85), frame, P, .008)
        me = bpy.data.meshes.new("s"); hw, z0, z1, r = .595, .08, 2.62, .13
        pts = [(cx*(hw-r)+r*math.cos(a0+math.pi/2*i/10), (z0+z1)/2+cz*((z1-z0)/2-r)+r*math.sin(a0+math.pi/2*i/10)) for cx, cz, a0 in ((1, 1, 0), (-1, 1, math.pi/2), (-1, -1, math.pi), (1, -1, 1.5*math.pi)) for i in range(11)]
        me.from_pydata([(a, 0, b) for a, b in pts], [], [tuple(range(len(pts)))]); uv = me.uv_layers.new()
        for lp in me.loops: a, b = pts[lp.vertex_index]; uv.data[lp.index].uv = ((a+hw)/(2*hw), (b-z0)/(z1-z0))
        o = bpy.data.objects.new("s", me); bpy.context.collection.objects.link(o); o.parent = P; o.location.y = -.0755
        m = bpy.data.materials.new("scr"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; t = m.node_tree.nodes.new("ShaderNodeTexImage"); b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Roughness"].default_value = .08
        m.node_tree.links.new(t.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.7; me.materials.append(m); screens.append(t)
        rod(.028, .012, (0, -.075, 2.55), lensm, P, "y", .003); box((.8, .5, .07), (0, .16, .0), mat("stand", "#23272E", .5), P, .02)
        l = bpy.data.lights.new("s", "AREA"); l.shape, l.size, l.size_y = "RECTANGLE", 1.1, 2.4; lo = bpy.data.objects.new("s", l); bpy.context.collection.objects.link(lo); lo.parent = P; lo.location, lo.rotation_euler = (0, -.12, 1.35), (math.pi/2, 0, 0); screens[-1] = (t, l)
    hot = mat("packet", "#FF2A14", .3, emit=3.4)
    for x in (-4.6, 0, 4.6):                              # cool light from behind picks out the metal edges
        l = bpy.data.lights.new("rim", "AREA"); l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", 3.2, .7, 170, (.6, .76, 1)
        o = bpy.data.objects.new("rim", l); bpy.context.collection.objects.link(o); o.location = (x, 2.6, 4.7); o.rotation_euler = (Vector((x, .2, 1.6))-o.location).to_track_quat("-Z", "Y").to_euler()
    cu = bpy.data.curves.new("comet", "CURVE"); cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1, 6, True; cu.materials.append(hot)
    bpy.context.collection.objects.link(bpy.data.objects.new("comet", cu)); head = ball(.072, (0, 0, -5), hot)
    pl = bpy.data.lights.new("p", "POINT"); pl.color, pl.shadow_soft_size = (1, .3, .18), .1; po = bpy.data.objects.new("p", pl); bpy.context.collection.objects.link(po)
    waves = [rod(1, .012, (0, 0, -5), mat("wave%d" % i, "#FF5A40", .4, emit=5), None, n=96, inner=.975, bevel=0) for i in range(6)]
    def path(a, b, q): A, B = Vector(where[a]), Vector(where[b]); A.z = B.z = 2.72; return A.lerp(B, q)+Vector((0, -.1, .62*math.sin(math.pi*q)))
    legs = ((.2, .42, 0, 1), (.56, .78, 1, 2)); span = ((.05, .2), (.42, .56), (.78, .86)); cols = ((1, .2, .15), (1, .7, .25), (.2, 1, .5))
    def at(t):
        for i, (tx, l) in enumerate(screens):
            a, b = span[i]; p = 0 if t < a or t > .985 else min(1, (t-a)/(b-a))
            file = tmp/f"{i}-{p:.3f}.png"; phone_screen(i, p, file)
            if tx.image: bpy.data.images.remove(tx.image)
            tx.image = bpy.data.images.load(str(file)); l.color = cols[i] if p or i == 0 else (.6, .7, 1); l.energy = 9 if p else 2.2
        leg = next((g for g in legs if g[0] <= t <= g[1]+.05), None); pl.energy = 0
        cu.splines.clear(); head.location = (0, 0, -5)
        if leg:
            pts = []
            for i in range(40):
                q = (t-i*.0024-leg[0])/(leg[1]-leg[0])
                if 0 <= q <= 1: pts.append((path(leg[2], leg[3], q*q*(3-2*q)), .062*(1-i/40)**1.3+.002))
            if len(pts) > 1:
                sp = cu.splines.new("POLY"); sp.points.add(len(pts)-1)
                for p, (v, rad) in zip(sp.points, pts): p.co, p.radius = (*v, 1), rad
            q = (t-leg[0])/(leg[1]-leg[0])
            if q <= 1: head.location = path(leg[2], leg[3], q*q*(3-2*q)); pl.energy, po.location = 45, head.location
        for i, w in enumerate(waves):                      # ripples on the wet ground under whichever phone is sending
            n = i//3; age = (t-legs[min(n, 1)][0]+.02-(i % 3)*.035)/.17; x, y, _ = where[n]
            ok = 0 < age < 1; w.location = (x, y-.1, .012); w.scale = (.5+1.5*age,)*2+(1,) if ok else (.0001,)*3
            w.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 5*(1-age)**2 if ok else 0
    return at

# ---------------------------------------------------------------- skills: a row of chunky keys, pressed one after another

SKILLS = ("Python", "PyTorch", "CatBoost", "FastAPI", "React", "Three.js", "ESP32")

def skills():
    yellow, white, black = mat("k_y", "#F5A300", .42, coat=.25), mat("k_w", "#ECEEF0", .45, coat=.2), mat("k_b", "#1B1D21", .42, coat=.25)
    font = next(f for f in bpy.data.fonts if f.filepath.endswith("dela-gothic-one.ttf")); keys, x = [], 0
    for i, name in enumerate(SKILLS):
        w = .62+.24*len(name); G = group(); cap, ink = ((yellow, black), (white, black), (black, yellow))[i % 3]
        rounded(w, 1.12, .34, .16, (0, 0, .36), cap, G, .06); rounded(w-.16, .94, .03, .12, (0, 0, .54), cap, G, .012)
        text(name, .37, (0, 0, .556), ink, font, G, extrude=.004); keys.append((G, x+w/2)); x += w+.13
    x -= .13; rounded(x+.5, 1.62, .2, .22, (0, 0, .1), S.PLASTER, None, .04)
    for G, k in keys: G.location = (k-x/2, 0, 0)
    def at(t):
        for i, (G, _) in enumerate(keys):
            d = ((t*(len(keys)+2)-i-1)); G.location.z = -.17*math.exp(-(d/.42)**2)
    return at

#            build, aim height, view width, camera height, best still, frames
SHOTS = dict(chakravyuh=(cyclone, 1.15, 7.5, 13, .1, 72), cardiolens=(heart.scene, 2.02, 7.0, 6.5, .2, 40), goldenhour=(hourglass, 1.08, 6.9, 10, 0, 88), offside=(shot, .8, 6.6, 10.5, .4, 80), pukar=(phones, 1.72, 10.2, 5.2, .31, 100), skills=(skills, .3, 18, 17, 0, 54))
WIDE = dict(pukar=.4, skills=.17)                          # full-width scenes and their height to width

def main():
    a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("--font", required=True)
    a.add_argument("--only"); a.add_argument("--at", type=float); a.add_argument("--width", type=int, default=760); a.add_argument("--samples", type=int, default=56)
    a = a.parse_args(); out = pathlib.Path(a.out).resolve(); out.mkdir(exist_ok=True); S.FONT = pathlib.Path(a.font).resolve()
    for name in (a.only.split(",") if a.only else SHOTS):
        build, z, wide, up, best, frames = SHOTS[name]
        S.setup(a.width, a.samples); sc = bpy.context.scene
        for o in list(bpy.data.objects):                   # keep the lights, camera and backdrop
            if o.type in ("MESH", "CURVE", "FONT", "EMPTY") and not (o.type == "MESH" and o.data.materials and o.data.materials[0] == S.FLOOR): bpy.data.objects.remove(o)
        sc.render.resolution_x, sc.render.resolution_y = (a.width*2, round(a.width*WIDE[name])*2) if name in WIDE else (a.width, round(a.width*.62/2)*2); sc.cycles.max_bounces = 12; sc.cycles.transmission_bounces = 12; sc.cycles.transparent_max_bounces = 16
        pose, c, aim = build(), sc.camera, Vector((0, 0, z)); c.location = (1.2, -19, up); d = (aim-c.location).length
        c.rotation_euler = (aim-c.location).to_track_quat("-Z", "Y").to_euler()
        c.data.lens, c.data.dof.focus_distance, c.data.dof.aperture_fstop = 36*d/wide, d-.6, 2.4 if name in WIDE else 1.4
        def shoot(t, path):
            pose(t); sc.render.filepath = str(path); bpy.ops.render.render(write_still=True)
        if a.at is not None: shoot(a.at, out/f"{name}-{a.at}.png"); print("done", name, flush=True); continue
        folder, first = out/name, None; folder.mkdir(exist_ok=True)
        for i in range(frames):
            p = folder/f"{i:03}.png"
            if not p.exists():
                shoot((best+i/frames) % 1, p)
                if i:                                      # pin background that has not changed, so the file stays small
                    base = np.asarray(Image.open(folder/"000.png").convert("RGB"), np.int16); img = np.asarray(Image.open(p).convert("RGB"), np.int16)
                    Image.fromarray(np.where(np.abs(img-base).max(2, keepdims=True) <= 3, base, img).astype(np.uint8)).save(p)
        print("done", name, frames, flush=True)

if __name__ == "__main__": main()
