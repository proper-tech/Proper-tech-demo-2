"""Export Block A's 2nd or 3rd floor (A2.blend, A3.blend, the scenes of their 360° views) for the 3D floor view.

A cut-away "doll's house", as export_a1_web.py makes of the 1st floor: no ceiling, lights or surroundings,
everything cut at CUT m, the procedural floor tiles as a small image texture. The storey below is left
out too: seen from above it stuck out past the outline like a second, shifted floor. The stair, lift and toilet
cores are left out: the site draws those itself (three/Cores.tsx) and keeps their hover and click.
Writes public/models/interior/A<floor>.glb.
Run: blender -b interior/A2.blend -P interior/tools/export_podium_web.py -- 2   (A3.blend, 3)
"""
import bpy, bmesh, os, re, sys
import numpy as np

FLOOR = int(sys.argv[sys.argv.index('--') + 1])
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = f'{ROOT}/public/models/interior/A{FLOOR}.glb'
CUT = 2.6

# ---------------------------------------------------------------- drop what a floor plan doesn't show
DROP = re.compile(r'^(Ceiling|Slab_Ceiling|Panel|BandTop|Band_|FacadeHead|Head_|Ground_|Pavement_|Lower_|LowPanel|Stairs|Lifts|WC\d)')
for o in list(bpy.data.objects):
    if o.type != 'MESH' or DROP.match(o.name):
        bpy.data.objects.remove(o, do_unlink=True)

# ---------------------------------------------------------------- cut everything at CUT
def cut(o):
    me = o.data
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world)
    if max(v.co.z for v in bm.verts) <= CUT + 1e-4: bm.free(); return
    if min(v.co.z for v in bm.verts) >= CUT: bm.free(); bpy.data.objects.remove(o, do_unlink=True); return
    res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, CUT), plane_no=(0, 0, 1), clear_outer=True)
    edges = [e for e in res['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
    if edges: bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    bm.transform(o.matrix_world.inverted()); bm.to_mesh(me); bm.free()

for o in list(bpy.data.objects):
    if o.data.users > 1: o.data = o.data.copy()
    cut(o)

# ---------------------------------------------------------------- web materials
def image_tile(name, size_m, tile, c1, c2, grout, px=1024):
    """A square texture covering size_m metres of floor in square tiles of tile m."""
    img = bpy.data.images.new(name, px, px)
    rng = np.random.default_rng(3)
    a = np.zeros((px, px, 4), np.float32); a[..., 3] = 1
    k = px / size_m; g = max(1, int(0.004 * k)); n = int(round(size_m / tile))
    for r in range(n):
        for c in range(n):
            col = np.array(c1 if rng.random() < .5 else c2) * rng.uniform(0.97, 1.03)
            a[int(r * tile * k):int((r + 1) * tile * k), int(c * tile * k):int((c + 1) * tile * k), :3] = col
    for i in range(n):
        p = int(i * tile * k)
        a[p:p + g, :, :3] = grout; a[:, p:p + g, :3] = grout
    img.pixels.foreach_set(np.clip(a, 0, 1).ravel()); img.pack()
    return img

def tex_mat(name, img, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    bs = nt.nodes['Principled BSDF']; t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
    nt.links.new(t.outputs['Color'], bs.inputs['Base Color']); bs.inputs['Roughness'].default_value = rough
    return m

TILE = 2.4
hall = tex_mat('Web_HallFloor', image_tile('web_hall_floor', TILE, 1.2, (0.80, 0.78, 0.74), (0.77, 0.75, 0.72), (0.56, 0.55, 0.53)), 0.2)
lower = tex_mat('Web_LowerFloor', image_tile('web_lower_floor', TILE, 0.6, (0.70, 0.68, 0.64), (0.67, 0.65, 0.62), (0.5, 0.5, 0.48)), 0.3)
glass = bpy.data.materials.new('Web_Glass'); glass.use_nodes = True
gb = glass.node_tree.nodes['Principled BSDF']; gb.inputs['Base Color'].default_value = (0.75, 0.86, 0.92, 1)
gb.inputs['Alpha'].default_value = 0.22; gb.inputs['Roughness'].default_value = 0.05
if hasattr(glass, 'surface_render_method'): glass.surface_render_method = 'BLENDED'

def world_uv(o, size):
    me = o.data
    uv = me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap')
    me.uv_layers.active = uv
    for li, l in enumerate(me.loops):
        co = o.matrix_world @ me.vertices[l.vertex_index].co
        uv.data[li].uv = (co.x / size, co.y / size)

for o in bpy.data.objects:
    for s in o.material_slots:
        n = s.material.name.split('.')[0] if s.material else ''
        if n == 'A2_Porcelain': s.material = hall; world_uv(o, TILE)
        elif n == 'A2_LowerFloor': s.material = lower; world_uv(o, TILE)
        elif n in ('A2_ThinGlass', 'Window_Glass'): s.material = glass
# procedural base colours the exporter can't read: give them their look as a flat colour
FLAT = {'A2_Column': (0.87, 0.86, 0.83), 'A2_CoreWall': (0.83, 0.81, 0.77)}
for m in bpy.data.materials:
    if not m.use_nodes: continue
    bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not bs: continue
    if bs.inputs['Base Color'].is_linked and m not in (hall, lower):
        for l in list(bs.inputs['Base Color'].links): m.node_tree.links.remove(l)
        bs.inputs['Base Color'].default_value = (*FLAT.get(m.name.split('.')[0], (0.7, 0.7, 0.7)), 1)
        print('FLATTENED', m.name)
    bs.inputs['Emission Strength'].default_value = min(bs.inputs['Emission Strength'].default_value, 1.0)

# ---------------------------------------------------------------- export
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_visible=True, export_apply=True,
                          export_draco_mesh_compression_enable=True, export_image_format='WEBP',
                          export_lights=False, export_cameras=False, export_animations=False)
print('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB', sorted({re.sub(r'[\d._-]+$', '', re.sub(r'_[-\d.]+_[-\d.]+$', '', o.name)) for o in bpy.data.objects}))
