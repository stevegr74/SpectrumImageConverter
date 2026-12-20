"""Conservative subject framing using local pixels and bundled face detection.

Close portraits use OpenCV's bundled face cascade with generous hair/shoulder
context. Other scenes use background separation; ambiguous scenes retain the
complete image. This detects faces, not identities. Crops never impose a screen
ratio; the subject is subsequently contained without distortion.
"""
from collections import Counter, deque
from math import ceil, floor
from functools import lru_cache
from threading import RLock
from PIL import Image, ImageFilter

_face_lock=RLock()


@lru_cache(maxsize=1)
def _face_model():
    try:
        import cv2
    except ImportError:
        return None
    model=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
    return None if model.empty() else model


def _detect_faces(image):
    model=_face_model()
    if model is None or min(image.size)<80:
        return []
    import cv2
    import numpy as np
    small=image.convert('RGB')
    small.thumbnail((768,768),Image.Resampling.LANCZOS)
    grey=cv2.equalizeHist(cv2.cvtColor(np.asarray(small),cv2.COLOR_RGB2GRAY))
    with _face_lock:
        boxes,_,weights=model.detectMultiScale3(grey,scaleFactor=1.1,minNeighbors=6,
                                               minSize=(40,40),outputRejectLevels=True)
    sx,sy=image.width/small.width,image.height/small.height
    return [(x*sx,y*sy,w*sx,h*sy) for (x,y,w,h),weight in zip(boxes,weights) if float(weight)>=4]


def _snap(box,size):
    w,h=size
    l,t,r,b=box
    return (0 if l<w*.07 else max(0,floor(l)),0 if t<h*.07 else max(0,floor(t)),
            w if r>w*.93 else min(w,ceil(r)),h if b>h*.93 else min(h,ceil(b)))


def _portrait_crop(image):
    faces=_detect_faces(image)
    if not faces:
        return None
    largest=max(w*h for _,_,w,h in faces)
    relevant=[f for f in faces if f[2]*f[3]>=largest*.25]
    if len(relevant)>1:
        return (0,0,image.width,image.height),'whole-image (multiple faces)'
    x,y,w,h=relevant[0]
    # Small heads often belong to full-length/seated subjects: do not turn a
    # whole-body picture into a headshot just because a face can be detected.
    if h<image.height*.22 or w<image.width*.15:
        return None
    box=_snap((x-.55*w,y-.6*h,x+1.55*w,y+1.5*h),image.size)
    return validate_crop(box,image.size),'close portrait with hair and shoulder context'


def validate_crop(box, size):
    if (len(box)!=4 or not all(isinstance(v,int) for v in box)
        or not 0<=box[0]<box[2]<=size[0] or not 0<=box[1]<box[3]<=size[1]):
        raise ValueError('Crop must lie inside the EXIF-oriented source image')
    return tuple(box)


def subject_crop(image):
    w,h=image.size
    whole=(0,0,w,h)
    portrait=_portrait_crop(image)
    if portrait is not None:
        return portrait
    small=image.convert('RGB')
    small.thumbnail((128,128),Image.Resampling.LANCZOS)
    small=small.filter(ImageFilter.GaussianBlur(.7))
    sw,sh=small.size
    if min(sw,sh)<12:
        return whole,'whole-image'
    pixels=list(small.get_flattened_data())
    border=[pixels[y*sw+x] for y in range(sh) for x in range(sw)
            if x<2 or y<2 or x>=sw-2 or y>=sh-2]
    histogram=Counter(tuple(c//32 for c in rgb) for rgb in border)
    dominant=histogram.most_common(6)
    if sum(count for _,count in dominant)<.65*len(border):
        return whole,'whole-image'
    colours=[tuple(c*32+16 for c in cell) for cell,_ in dominant]
    foreground=[min(sum((a-b)**2 for a,b in zip(rgb,c)) for c in colours)>3*35**2
                for rgb in pixels]
    # Include nearby thin features, then union all substantial components so a
    # group is retained rather than choosing only the largest person/object.
    mask=Image.new('L',(sw,sh)); mask.putdata([255 if v else 0 for v in foreground])
    active=list(mask.filter(ImageFilter.MaxFilter(3)).get_flattened_data())
    seen=set(); boxes=[]
    minimum=max(12,round(sw*sh*.006))
    for index,value in enumerate(active):
        if not value or index in seen:
            continue
        queue=deque([index]); seen.add(index); component=[]
        while queue:
            i=queue.popleft(); component.append(i)
            x,y=i%sw,i//sw
            for nx,ny in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                j=ny*sw+nx
                if 0<=nx<sw and 0<=ny<sh and active[j] and j not in seen:
                    seen.add(j);queue.append(j)
        if len(component)>=minimum:
            boxes.append((min(i%sw for i in component),min(i//sw for i in component),
                          max(i%sw for i in component)+1,max(i//sw for i in component)+1))
    if not boxes:
        return whole,'whole-image'
    left,top=min(b[0] for b in boxes),min(b[1] for b in boxes)
    right,bottom=max(b[2] for b in boxes),max(b[3] for b in boxes)
    area=(right-left)*(bottom-top)/(sw*sh)
    if area<.08 or area>.90:
        return whole,'whole-image'
    # Colour masks can miss hair, pale paws or low-contrast limbs. A tight mask
    # is not a complete subject silhouette; retain substantial context and snap
    # near-edge bounds back to the source edge instead of cutting a foot/ear.
    px,py=max(sw*.07,(right-left)*.4),max(sh*.07,(bottom-top)*.4)
    box=_snap(((left-px)*w/sw,(top-py)*h/sh,(right+px)*w/sw,(bottom+py)*h/sh),image.size)
    if (box[2]-box[0])*(box[3]-box[1])>w*h*.93:
        return whole,'whole-image'
    return validate_crop(box,image.size),'background-separated subject'
