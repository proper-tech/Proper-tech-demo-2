"""Render the outside-glass mask of every 360° stop of a Block A or Block D floor: white where the camera looks out through
the facade glazing, black everywhere else (frames, columns, walls, and the glass inside the building, which is
taken out so that it hides nothing). podium_outside.py puts the drone's real photograph where the mask is white.
Writes interior/hd/<scene>/mask/<stop>.png (4096 x 2048).
Run: blender -b interior/A2.blend -P interior/tools/podium_window_masks.py -- A2   (A1, A3, D1, D2, D3)
"""
import bpy, sys, os, re, json, math

NAME = sys.argv[sys.argv.index('--') + 1]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = f'{ROOT}/interior/hd/{NAME}/mask'
cams = json.load(open(f'{ROOT}/interior/{NAME}_cams.json'))
# the glazing between inside and outside; every other pane is glass inside the building
OUTER = re.compile(r'^(Hall_Front_Glass|Shop_West_Glass)' if NAME == 'A1' else r'^Open_.*_Glass' if NAME[0] == 'D' else r'^Facade_Glass')
sc = bpy.context.scene

def emit(name, v):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (v, v, v, 1)
    nt.links.new(e.outputs[0], nt.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    return m
white, black = emit('MaskWhite', 1), emit('MaskBlack', 0)
for lc in bpy.context.view_layer.layer_collection.children: lc.exclude = lc.name.endswith('_Products')
for o in list(bpy.data.objects):
    glass = o.type == 'MESH' and any(s.material and 'Glass' in s.material.name for s in o.material_slots)
    if o.type not in ('MESH', 'CAMERA') or (glass and not OUTER.match(o.name)):
        bpy.data.objects.remove(o, do_unlink=True)
    elif o.type == 'MESH':
        if o.data.users > 1: o.data = o.data.copy()
        o.data.materials.clear(); o.data.materials.append(white if OUTER.match(o.name) else black)
w = sc.world.node_tree; w.nodes.clear()
b = w.nodes.new('ShaderNodeBackground'); b.inputs['Color'].default_value = (0, 0, 0, 1)
w.links.new(b.outputs[0], w.nodes.new('ShaderNodeOutputWorld').inputs[0])
sc.render.engine = 'CYCLES'; sc.cycles.samples = 8; sc.cycles.use_denoising = False; sc.cycles.max_bounces = 0
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 4096, 2048, 100
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'BW'
cam = next(o for o in bpy.data.objects if o.type == 'CAMERA' and o.data.type == 'PANO'); sc.camera = cam
os.makedirs(OUT, exist_ok=True)
for stop, (x, y, z) in cams.items():
    # the stops are stored as (u, -v, eye); every panorama looks east in its middle, as the renders do
    cam.location = (x, -y, z); cam.rotation_euler = (math.radians(90), 0, math.radians(-90))
    sc.render.filepath = f'{OUT}/{stop}.png'
    bpy.ops.render.render(write_still=True)
    print('MASK', NAME, stop)
