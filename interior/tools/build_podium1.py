"""Block A (podium), floor 1: the ground floor as an empty hall to let, for its 360° tour and rendered top view.

The owner asked for floor 1 to be shown as empty space for sale or rent, like floors 2 and 3, so this is the
supermarket scene's architecture (tools/build_a1_arch.py: the entrance hall's glass front, the shop's walls and
west glazing, the columns, ceilings and lights) and its escalators (the first part of tools/build_a1_fit.py),
without the shelving, tills, chillers, produce stands, signs or plants. The glass is the thin single pane of the
floors above (build_podium2.py), and the real street and city go in at render time (tools/add_city.py).

    python3 -I interior/tools/build_podium1.py interior/F.blend none interior
Writes interior/A1.blend and interior/A1_cams.json (render: render_a2.bat 1; publish: publish_blockd.py . A1).
The supermarket tour this replaces (make_tour_a1.py, public/tour/A1) is no longer linked from the site.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blockd_common import *  # noqa: F401,F403  (opens F.blend; OUT = sys.argv[3])

HERE = os.path.dirname(os.path.abspath(__file__))
ns = {'__name__': 'build_a1'}

# The architecture, run in its own namespace (its helpers share names with blockd_common's). Its world, an HDRI
# that is not in git, is left out: F's sky stays, and add_city.py puts the real city round the building.
src = open(os.path.join(HERE, 'build_a1_arch.py')).read()
src = src.replace("ROOT = os.path.expanduser('~/Desktop/tenger-residence 2/interior')", f'ROOT = {os.path.abspath(OUT)!r}')
a = src.index('# ---------------------------------------------------------------- world')
b = src.index('# ---------------------------------------------------------------- helpers')
exec(compile(src[:a] + src[b:], 'build_a1_arch.py', 'exec'), ns)

# The escalators up to floor 2 (and the fit-out's materials they use); nothing after them, which is the shop.
src = open(os.path.join(HERE, 'build_a1_fit.py')).read()
src = src[:src.index('# ---------------------------------------------------------------- stock generator')]
exec(compile(src, 'build_a1_fit.py', 'exec'), ns)


def thin_glass(name):
    """The floors above's glass: one see-through pane with a quarter of its Fresnel reflection, so the long
    curtain wall shows the street rather than a mirror image of the lit hall."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    mix = nt.nodes.new('ShaderNodeMixShader')
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value = (0.88, 0.93, 0.92, 1.0)
    gl = nt.nodes.new('ShaderNodeBsdfAnisotropic')  # the Glossy BSDF
    gl.inputs['Roughness'].default_value = 0.03
    fr = nt.nodes.new('ShaderNodeFresnel')
    fr.inputs['IOR'].default_value = 1.45
    k = nt.nodes.new('ShaderNodeMath')
    k.operation = 'MULTIPLY'
    k.inputs[1].default_value = 0.25
    nt.links.new(fr.outputs['Fac'], k.inputs[0])
    nt.links.new(k.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


# The shop's exposed black soffit suited a supermarket; an empty hall to let reads better with the white ceiling
# of the halls above, so the soffit takes the entrance hall's ceiling finish (ducts and light lines stay).
bpy.data.objects['Ceiling_Shop'].data.materials[0] = ns['M']['ceiling']
# Floor 2's slab round the escalator void (Upper_Floor*) has its underside at 4.5 m, in the shop ceiling's plane:
# two coplanar faces render black. The shop ceiling drops 2 cm below it.
bpy.data.objects['Ceiling_Shop'].location.z -= 0.02
# The black cable trays went with the shop's fit-out too: under a white ceiling they read as black bands, and the
# middle one runs right over the 'hall' stop.
for o in [o for o in bpy.data.objects if o.name.startswith('Tray_')]:
    bpy.data.objects.remove(o, do_unlink=True)

# Over the glass between the entrance hall and the shop (as high as the hall's ceiling, 4.2 m) there was nothing up
# to the shop's 4.5 m ceiling: from the shop you saw the unlit top of the hall's ceiling, a black band. A white
# bulkhead closes it, as the fascia over the tills did.
FRONT = [(-11.22, 3.11), (-2.0, 3.11), (3.28, 3.11), (3.28, 13.41), (-5.12, 13.41), (-5.12, 24.22)]
for i, (p, q) in enumerate(zip(FRONT, FRONT[1:])):
    ns['seg_box'](f'Bulkhead_{i}', p, q, ns['H_HALL'] - 0.02, ns['H_SHOP'] + 0.52, 0.2, ns['M']['column'])

# Over the escalators the void rises to floor 2's ceiling (Upper_Ceiling, 8.1 m), but floor 2 itself is not in the
# scene: looking up you saw the city through the storey between the slab (4.5 m) and that ceiling. White walls round
# the void's upper storey close it, as floor 2's own walls would.
u0, v0, u1, v1, z0, z1 = -3.62, -0.29, 5.58, 12.61, 4.5, 8.1
for i, (p, q) in enumerate([((u0, v0), (u1, v0)), ((u1, v0), (u1, v1)), ((u1, v1), (u0, v1)), ((u0, v1), (u0, v0))]):
    ns['seg_box'](f'Void_Upper_Wall_{i}', p, q, z0 - 0.02, z1 + 0.02, 0.2, ns['M']['column'])

# The shop's walls and west glazing stop at 4.0 m, under a ceiling at 4.5 m: the supermarket's black soffit hid the
# gap, the white ceiling shows the city through it. A band of wall closes it all round the shop, over the glazing a
# white head as the floors above have, and the same over the stair core's walls (4.2 m).
SHOP_WALL = [(-11.12, 3.11), (-11.12, -15.59), (-4.02, -15.59), (-4.02, -8.89), (17.68, -8.89), (17.68, 31.31),
             (10.48, 31.31), (10.48, 24.11), (3.28, 24.11), (3.28, 26.91), (-3.92, 26.91), (-3.92, 24.11), (-5.12, 24.11)]
for i, (p, q) in enumerate(zip(SHOP_WALL, SHOP_WALL[1:])):
    ns['seg_box'](f'Shop_Head_{i}', p, q, ns['H_SHOP'] - 0.02, ns['H_SHOP'] + 0.52, 0.25, ns['M']['column'])
sx0, sy0, sx1, sy1 = ns['sx0'], ns['sy0'], ns['sx1'], ns['sy1']
for i, (p, q) in enumerate([((sx0, sy0), (sx0, sy1)), ((sx0, sy1), (sx1, sy1)), ((sx1, sy1), (sx1, sy0)), ((sx1, sy0), (sx0, sy0))]):
    ns['seg_box'](f'Stair_Head_{i}', p, q, ns['H_HALL'] - 0.02, ns['H_SHOP'] + 0.52, 0.2, ns['M']['wall'])

# ------------------------------------------------------------------ the escalators, built again in full
# The supermarket's escalators were a sketch: thin floating blades for steps, a bare steel slab for the truss and a
# square black bar in straight pieces for the handrail. An empty hall shows them off, so they are rebuilt as the real
# thing: stepped treads with risers and yellow edges that flatten out at the landings, stainless skirts and decks,
# a continuous glass balustrade, a rounded rubber handrail that turns over at each end, comb plates at both
# landings and white cladding underneath.
for o in [o for o in bpy.data.objects if o.name.startswith(('EscUp', 'EscDown'))]:
    bpy.data.objects.remove(o, do_unlink=True)

import bmesh
from mathutils import Vector


def _mat(name, color, rough, metal=0.0, grooves=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (*color, 1)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    if grooves:
        # the treads' fine grooves, running up the slope (local x is across, so bands along x)
        nt = m.node_tree
        wv = nt.nodes.new('ShaderNodeTexWave')
        wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
        wv.inputs['Scale'].default_value = 60.0
        tc = nt.nodes.new('ShaderNodeTexCoord')
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.6
        nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
        nt.links.new(wv.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], bs.inputs['Normal'])
    return m


EM = {
    'tread': _mat('Esc_Tread', (0.55, 0.56, 0.57), 0.35, 1.0, grooves=True),
    'riser': _mat('Esc_Riser', (0.32, 0.33, 0.34), 0.4, 1.0, grooves=True),
    'edge': _mat('Esc_SafetyEdge', (0.85, 0.62, 0.05), 0.45),
    'steel': _mat('Esc_BrushedSteel', (0.72, 0.72, 0.72), 0.22, 1.0),
    'clad': _mat('Esc_Cladding', (0.86, 0.86, 0.85), 0.35),
    'rubber': _mat('Esc_Handrail', (0.015, 0.015, 0.015), 0.32),
    'comb': _mat('Esc_Comb', (0.62, 0.6, 0.55), 0.3, 1.0),
    'glass': bpy.data.materials.get('Window_Glass') or _mat('Esc_Glass', (0.9, 0.95, 0.94), 0.02),
}
ESC = bpy.data.collections.new('A1_Escalators'); sc.collection.children.link(ESC)


def _obj(name, bm, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me); ESC.objects.link(o)
    for p in me.polygons:
        p.use_smooth = False
    return o


def _box(bm, x0, y0, z0, x1, y1, z1, mi=0):
    vs = [bm.verts.new(v) for v in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                    (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        bm.faces.new([vs[i] for i in f]).material_index = mi


VB, VT, RISE = 8.7, 2.5, 4.5  # the incline's foot and top (v) and the storey (build_a1_fit.py)
FOOT, HEAD = 10.0, 1.2        # the ends of the landings


def path_z(v, lift=0.0):
    """Height of the step line at v, with the incline's two bends eased over 1 m as a real escalator's are."""
    k = RISE / (VB - VT)
    def raw(v):
        return 0.0 if v >= VB else RISE if v <= VT else k * (VB - v)
    e = 0.5
    if VB - e < v < VB + e:  # lower bend: a parabola joining the flat to the slope
        t = (VB + e - v) / (2 * e); return lift + k * e * t * t
    if VT - e < v < VT + e:
        t = (v - (VT - e)) / (2 * e); return lift + RISE - k * e * t * t
    return lift + raw(v)


def build_escalator(u0, u1, name):
    w0, w1 = u0 + 0.22, u1 - 0.22  # the steps between the skirts
    # steps: treads with risers on the incline, flat plates on the landings, a yellow edge on three sides
    bm = bmesh.new()
    v = FOOT - 0.55
    while v > HEAD + 0.55:
        nv = v - 0.40
        t = path_z(nv)                      # each tread is level, at the height of its upper (southern) end
        _box(bm, w0, nv, t - 0.03, w1, v, t, 0)
        if t - path_z(v) > 0.01:            # the riser down to the tread below
            _box(bm, w0, v - 0.015, path_z(v) - 0.03, w1, v, t, 1)
        for x0, x1 in ((w0, w0 + 0.05), (w1 - 0.05, w1)):
            _box(bm, x0, nv, t, x1, v - 0.015, t + 0.003, 2)
        _box(bm, w0, nv, t, w1, nv + 0.05, t + 0.003, 2)
        v = nv
    _obj(name + '_Steps', bm, [EM['tread'], EM['riser'], EM['edge']])
    # truss: the side profile across the full width, clad white
    prof = [(FOOT, -0.02)]
    vs = [FOOT - k * 0.25 for k in range(int((FOOT - HEAD) / 0.25) + 1)]
    top = [(v, path_z(v) - 0.03) for v in vs]
    bot = [(v, path_z(v) - 1.0) for v in reversed(vs)]
    pts = top + [(HEAD, RISE - 0.03), (HEAD, RISE - 1.0)] + bot[1:] + [(FOOT, -0.03)]
    pts = [(v, max(z, -0.03)) for v, z in pts]
    bm = bmesh.new()
    L = [bm.verts.new((u0, v, z)) for v, z in pts]; R = [bm.verts.new((u1, v, z)) for v, z in pts]
    bm.faces.new(L[::-1]); bm.faces.new(R)
    for k in range(len(pts)):
        bm.faces.new([L[k], L[(k + 1) % len(pts)], R[(k + 1) % len(pts)], R[k]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _obj(name + '_Truss', bm, [EM['clad']])
    # skirts and decks: stainless along both sides, from the step line up to the glass
    for side, xi, xo in (('L', w0, u0 + 0.02), ('R', w1, u1 - 0.02)):
        bm = bmesh.new()
        s = [(v, path_z(v)) for v in vs]
        a = [bm.verts.new((xi, v, z - 0.05)) for v, z in s]
        b = [bm.verts.new((xi, v, z + 0.25)) for v, z in s]   # skirt
        c = [bm.verts.new((xo, v, z + 0.32)) for v, z in s]   # deck's outer edge, under the glass
        d = [bm.verts.new((xo, v, z - 0.05)) for v, z in s]
        for k in range(len(s) - 1):
            for p, q in ((a, b), (b, c), (c, d)):
                f = bm.faces.new([p[k], p[k + 1], q[k + 1], q[k]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _obj(f'{name}_Deck{side}', bm, [EM['steel']])
        # glass balustrade, one pane following the path
        xg = (xi + xo) / 2 + (0.03 if side == 'L' else -0.03)
        bm = bmesh.new()
        gv = [v for v in vs if HEAD + 0.25 <= v <= FOOT - 0.25]
        lo = [bm.verts.new((xg, v, path_z(v) + 0.32)) for v in gv]
        hi = [bm.verts.new((xg, v, path_z(v) + 0.95)) for v in gv]
        for k in range(len(gv) - 1):
            bm.faces.new([lo[k], lo[k + 1], hi[k + 1], hi[k]])
        _obj(f'{name}_Glass{side}', bm, [EM['glass']])
        # handrail: a curve along the top of the glass that turns down and back at each end (the newels)
        cu = bpy.data.curves.new(f'{name}_Rail{side}', 'CURVE'); cu.dimensions = '3D'
        cu.bevel_depth = 0.04; cu.bevel_resolution = 3
        sp = cu.splines.new('POLY')
        line = [(xg, v, path_z(v) + 0.99) for v in gv]
        r = 0.3
        def newel(v0, z0, sign):
            # the rail turns over the balustrade's rounded end and runs back under itself into the deck, as on a
            # real escalator: half a turn down, then straight back 0.35 m and down to the deck
            arc = [(xg, v0 + sign * r * math.sin(t), z0 - r + r * math.cos(t)) for t in [math.pi * i / 16 for i in range(1, 17)]]
            back = [(xg, v0 - sign * 0.35, z0 - 2 * r), (xg, v0 - sign * 0.45, z0 - 2 * r - 0.25)]
            return arc + back
        start = list(reversed(newel(gv[0], path_z(gv[0]) + 0.99, +1)))
        end = newel(gv[-1], path_z(gv[-1]) + 0.99, -1)
        pts3 = start + line + end
        sp.points.add(len(pts3) - 1)
        for p, q in zip(sp.points, pts3):
            p.co = (*q, 1)
        o = bpy.data.objects.new(f'{name}_Rail{side}', cu); ESC.objects.link(o)
        cu.materials.append(EM['rubber'])
    # comb and landing plates at both ends
    bm = bmesh.new()
    _box(bm, u0 + 0.04, FOOT - 0.55, -0.01, u1 - 0.04, FOOT + 0.25, 0.012, 0)
    _box(bm, u0 + 0.04, HEAD - 0.25, RISE - 0.01, u1 - 0.04, HEAD + 0.55, RISE + 0.012, 0)
    _obj(name + '_Landings', bm, [EM['comb']])


ex0, ex1 = ns['ex0'], ns['ex1']
build_escalator(ex0, (ex0 + ex1) / 2 - 0.05, 'EscUp')
build_escalator((ex0 + ex1) / 2 + 0.05, ex1, 'EscDown')

glass = thin_glass('A1_ThinGlass')
for o in bpy.data.objects:
    if o.type == 'MESH':
        for s in o.material_slots:
            if s.material and s.material.name.startswith('Window_Glass'):
                s.material = glass

# ------------------------------------------------------------------ tour stops (u, v), clear of the columns
STOPS = {
    'west': (-14.0, 16.5),      # the entrance hall's curved glass front
    'escalator': (-3.0, 8.0),   # beside the escalators up to floor 2
    'hall': (5.2, -1.0),        # the middle of the empty shop floor
    'south': (-7.5, -9.0),      # its south-west wing, along the west glazing
    'east': (14.5, 10.0),       # its east side
    'north': (14.0, 27.5),      # its north end
}
cols = ns['cols']
for k, p in STOPS.items():
    assert ns['inpoly'](p, ns['hall']) or ns['inpoly'](p, ns['shop']), k
    assert all(math.dist(p, c) > 1.0 for c in cols), k

sc['top_rect'] = [-19.0, -32.2, 18.8, 32.4]
sc['ground_z'] = 0.0   # floor 1 is at street level; add_city.py puts the street 2 cm below it
sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 3.0
finish('A1', STOPS, exposure=-1.1, sun_energy=4.5)
