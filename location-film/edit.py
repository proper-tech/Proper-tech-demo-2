"""Cut the Higgsfield shots into the map film.

map (Ulaanbaatar down to the parcel) -> A (the towers rise and the camera tilts down onto them)
-> map (roads, routes, landmarks, list) -> B (the complex at sunset, with the closing title).
python3 edit.py map.mp4 shotA.mp4 shotB.mp4 out.mp4"""
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

import camera

MAP, A, B, OUT = sys.argv[1:5]
W, H, FPS, K = camera.W, camera.H, camera.FPS, camera.K
S0 = camera.START
CUT_A = 19.0 - S0      # the map frame Higgsfield's shot A starts from
END_MAP = 44.6 - S0    # after the list has been on screen for three seconds
XF_IN, XF_OUT, XF_B = 0.6, 0.7, 0.9

# the closing title over the sunset shot
INTER = '/usr/share/fonts/opentype/inter/'
img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
g = int(H * 0.36 if W < H else H * 0.5)
for y in range(H - g, H):
    k = (y - (H - g)) / g
    d.line([(0, y), (W, y)], fill=(8, 14, 26, int(200 * k ** 1.3)))
big = ImageFont.truetype(INTER + 'InterDisplay-Bold.otf', int(120 * K))
sub = ImageFont.truetype(INTER + 'Inter-Medium.otf', int(36 * K))
for dy, a in ((4, 120), (10, 60)):
    d.text((W / 2, H - 330 * K + dy * K), 'SEBOTSE', font=big, fill=(0, 0, 0, a), anchor='mm')
d.text((W / 2, H - 330 * K), 'SEBOTSE', font=big, fill=(255, 255, 255, 255), anchor='mm')
d.text((W / 2, H - 232 * K), 'Chingeltei District · Ulaanbaatar', font=sub, fill=(255, 255, 255, 220), anchor='mm')
img.save('/tmp/title.png')

dur = lambda f: float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f],
                                     capture_output=True, text=True).stdout)
la, lb = dur(A), dur(B)
norm = f'scale={W}:{H}:flags=lanczos,setsar=1,fps={FPS},format=yuv420p'
o1 = CUT_A - XF_IN                     # map1 runs to CUT_A, A dissolves in over its last XF_IN
seg1 = CUT_A
o2 = seg1 + la - XF_IN - XF_OUT        # A dissolves out into map2 (which starts at CUT_A)
seg2 = END_MAP - CUT_A
o3 = o2 + seg2 - XF_B + XF_OUT - XF_OUT
total = o3 + lb
fc = (
    f'[0:v]trim=0:{seg1},setpts=PTS-STARTPTS,{norm}[m1];'
    f'[0:v]trim={CUT_A}:{END_MAP},setpts=PTS-STARTPTS,{norm}[m2];'
    f'[1:v]{norm}[a];'
    f'[2:v]{norm}[b0];'
    f'[3:v]format=rgba,fade=in:st=1.2:d=0.8:alpha=1[t];'
    f'[b0][t]overlay=0:0:shortest=1,fade=out:st={lb - 0.8}:d=0.8[b];'
    f'[m1][a]xfade=transition=fade:duration={XF_IN}:offset={o1}[x1];'
    f'[x1][m2]xfade=transition=fade:duration={XF_OUT}:offset={o1 + la - XF_OUT}[x2];'
    f'[x2][b]xfade=transition=fade:duration={XF_B}:offset={o1 + la - XF_OUT + seg2 - XF_B}[v]'
)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', MAP, '-i', A, '-i', B, '-loop', '1', '-t', str(lb), '-i', '/tmp/title.png',
                '-filter_complex', fc, '-map', '[v]', '-c:v', 'libx264', '-crf', '14', '-preset', 'slow',
                '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT], check=True)
print('wrote', OUT, round(o1 + la - XF_OUT + seg2 - XF_B + lb, 1), 's')
