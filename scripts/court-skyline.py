# The roof court's skyline (PodiumScene's Skyline): the drone's photo from floor 5 (a real stitch, at about the
# court's eye height), with its top eased into the sky over 7 to 13.5 degrees, as Ulaanbaatar's winter haze
# does, instead of the stitch's hard cut where tall buildings near by stop.
import numpy as np
from PIL import Image
im=np.asarray(Image.open('/home/claude/ptm/public/views/4k/B-05.jpg').convert('RGB')).astype(np.float32)
H,W,_=im.shape
el=(0.5-(np.arange(H)+0.5)/H)*180
sky=im[(el>25)&(el<35)].reshape(-1,3).mean(0)
# a slightly brighter sky towards the zenith, so it isn't one flat grey
grad=np.clip((el-14)/60,0,1)[:,None]
skycol=sky[None,:]*(1-grad)+np.minimum(255,sky*1.06)[None,:]*grad
x=np.clip((el-7)/(13.5-7),0,1); a=(x*x*(3-2*x))[:,None]
out=im.copy()
out=out*(1-a[:,:,None]) + skycol[:,None,:]*a[:,:,None]
Image.fromarray(np.clip(out,0,255).astype(np.uint8)).save('/home/claude/ptm/public/views/court-skyline.jpg',quality=86,optimize=True,progressive=True)
Image.fromarray(np.clip(out,0,255).astype(np.uint8)).resize((1600,800)).save('/tmp/haze_s.jpg')
print(sky)
