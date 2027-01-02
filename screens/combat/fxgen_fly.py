"""The effects' missiles, torpedoes, fighters and bombs — HD EXTENSION
`battle_effects`: computed here, from no picture (`tools/fx_sprites.py`).
Coordinates are world pixels; each picture keeps the anchor and the facings
of the stored drawing it stands for. Also the light they share with
`fxgen_field`.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates

TAU = math.tau
sin, cos, exp = np.sin, np.cos, np.exp


def save(out, image, family, entry, frame):
    dest = os.path.join(out, family)
    os.makedirs(dest, exist_ok=True)
    image.save(os.path.join(dest, f'{entry}_{frame}.png'), compress_level=2)


def grid(w, h, k):
    return np.meshgrid(*[(np.arange(n*k, dtype=np.float32)+.5)/k - n/2 for n in (w,h)])


def emit(channels, shadow=0):
    """Build a straight-alpha light from premultiplied emission and occlusion."""
    rgb = sum(np.maximum(v,0)[...,None]*np.array(c,np.float32) for v,c in channels)
    a = np.maximum(shadow, np.minimum(1, rgb.max(axis=2)/255))
    rgba = np.dstack((rgb/np.maximum(a[...,None], .0001), a*255))
    return Image.fromarray(np.clip(rgba,0,255).astype('uint8'))


def noise(x, y, seed=41):
    return map_coordinates(np.random.default_rng(seed).random((128,128), dtype=np.float32),
                           (x,y), order=1, mode='grid-wrap')-.5


def gas(x,y):
    return sum(noise(x*f,y*f)/f**.56 for f in (2,5,12,26,54,112))


ICE=(65,178,255)
FROST=(195,254,255)
GOLD=(255,151,35)
PINK=(235,64,255)
MINT=(57,255,158)


def plasma(t, proton):
    x,y=grid(47,47,6)
    x,y=(x+3)/15,y/15
    r=np.hypot(x,y)
    a=np.arctan2(y,x)
    v=gas(x*3+t*.36,y*3)
    d=np.hypot((x+.08)*.93,y*1.35)+v*.16
    wisps=(.5+.5*cos(a*3+9*d+t*TAU+2*v))**4
    tail=exp(-6*y*y-2*(x+.48)**2)*np.clip(-x*4,0,1)
    tint=(255,41,22) if proton else (255,138,20)
    core=exp(-10*(x-.18)**2-23*y*y)
    f=exp(-3*d*d)*(1+v)+tail*(.45+v+wisps)
    f+=.9*exp(-190*(d-.46)**2)*wisps
    if proton:
        f+=exp(-600*(y-.13*sin(8*x+t*TAU))**2-3*x*x)
    return emit([(f*np.clip((1.21-r)*4,0,1),tint),(core,(255,254,215)),
                 (exp(-200*y*y-3*x*x)*.52,(255,225,164))])


def vehicle(kind, frame):
    # Draw once looking east. Paired bevels, intake slots, engine bells and glazing.
    s=24
    im=Image.new('RGBA',(s*36,)*2)
    draw=ImageDraw.Draw(im)
    def point(a,b):
        return round((18+a)*s),round((18+b)*s)
    def poly(c,*pts):
        draw.polygon([point(*p) for p in pts],c)
    def line(c,w,*pts):
        draw.line([point(*p) for p in pts],c,round(w*s))
    def box(c,l,t,r,b):
        draw.rectangle((point(l,t),point(r,b)),c)
    def oval(c,l,t,r,b):
        draw.ellipse((point(l,t),point(r,b)),c)
    def hull(l,r,y,h,colour,tip=.77):
        for j,c in enumerate(('#101729','#485770',colour,'#edfaff','#617294','#242c43')):
            top,bot=((-1.12,1.12),(-1,1),(-.83,.5),(-.61,-.3),(.22,.67),(.67,.89))[j]
            nose=l+(r-l)*tip
            poly(c,(l,y+top*h),(nose,y+top*h),(r,y),(nose,y+bot*h),(l,y+bot*h))
        line('#f4faff',.1,(l,y-.92*h),(nose,y-.92*h),(r,y))
    def motor(x,y,w,hot):
        p=(1,.72,.90)[frame]
        for j,(scale,c) in enumerate(((1,hot),(.7,'#ffecbe'),(.39,'#ffffff'))):
            poly(c,(x,y-w*scale),(x-(2.4-j*.38)*p,y),(x,y+w*scale))
        box('#192232',x,y-w,x+.96,y+w)
        for i in range(3):
            line('#b3d4ec',.12,(x+i*.32,y-w*.88),(x+i*.32,y+w*.65))
        line(hot,.25,(x,y-w*.8),(x,y+w*.8))
    if kind.startswith('f'):
        n=int(kind[1])
        accent=('#36caff','#ff6f32','#f3ab33','#72dfc4','#ee78ff')[n]
        wing=[(-6,-7,4,10),(-5,-6,5,8),(-7,-3,4,10),(-6,-4,4,6),(-6,5,3,9)][n]
        l,tip,r,b=wing
        for sign in (-1,1):
            def panel(c,*points):
                poly(c,*[(x,y*sign) for x,y in points])
            panel('#111829',(l,.3),(l-1,b*.52),(tip-1,b),(tip+1.6,b-.75),(r,.5))
            panel('#8594aa' if n!=4 else '#5c4481',(l,1),(l,b*.51),(tip,b-.32),(tip+1.3,b-.87),(r,.7))
            panel('#3a455d',(l,1),(l,b*.47),(tip,b-.32),(r-3,1))
            panel('#dce7f8',(r-1,1),(tip,b-.32),(tip+1.25,b-.87),(r,.7))
            panel(accent,(tip-.8,b-.9),(tip+1.8,b-1.42),(tip+2.35,b-2.22),(tip-.97,b-1.64))
            py=(2.3,4.4,5.6,3.8,3.25)[n]*sign
            length=(2.7,7,3.8,3,4.6)[n]
            width=(.88,1.34,1.67,1.36,1.03)[n]
            hull(-6.9,length,py,width,'#b3c2d8' if n!=4 else '#b28edd')
            motor(-7,py,width*.8,accent)
            for x in (-4.8,-4.28,-3.76):
                line('#1a2636',.3,(x,py-.62*width),(x+.25,py+.62*width))
            line(accent,.32,(-2,py),(length-1,py))
        h=(1.34,1.86,2.1,2.9,1.65)[n]
        hull(-5.4,10 if n!=3 else 8,0,h,'#cad9e5' if n!=4 else '#c989ef',.78 if n==3 else .53)
        motor(-5.6,0,h*.69,accent)
        for x in (-3,-2,-1):
            box('#25334c',x,-.69*h,x+.5,.64*h)
            line('#95b4d8',.12,(x,0),(x+.48,0))
        oval('#16253c',.4,-h*.7,6,h*.7)
        oval('#155076',1,-h*.55,5.5,h*.47)
        oval('#74f3ff',1.45,-h*.51,4.6,-.04)
        oval('white',2,-h*.46,3.4,-.23*h)
        line(accent,.28,(6.2,0),(8,0))
    else:
        n=int(kind)
        hot=('#ff9b2b','#60daff','#ff5835','#ff9231','#61ff9e','#ffc641','#7bff63')[n]
        paint=('#ffba23','#249be2','#e53f33','#ff9130','#35cb9d','#ffc842','#75ea44')[n]
        h=(1.46,1.18,1.65,1.5,2.34,2.73,2.8)[n]
        for sign in (-1,1):
            d=(3.1,4.1,3.6,4.4,3.1,4,4)[n]*sign
            poly('#1c2a3e',(-6,0),(-7.3,d),(-4,d),(3,0))
            poly(paint,(-6,0),(-7,d*.92),(-5,d*.92),(2,0))
            line('#d6edff',.2,(-5,d*.92),(2,0))
            if n in (2,3):
                y=sign*(2.15 if n==2 else 2.96)
                hull(-6.2,1.6 if n==2 else 5,y,.76,paint)
                motor(-6.2,y,.58,hot)
        hull(-6.1,9 if n<5 else 7,0,h,'#c6d6e2',(.73,.55,.72,.62,.65,.79,.79)[n])
        motor(-6.7,0,h*.91,hot)
        for x in (-4.95,-4.43,-3.88,2.6,3.15):
            box('#21334c',x,-h,x+.31,h*.91)
            line('#a1b5c5',.1,(x,-h*.8),(x,h*.58))
        for x in (-2.8,1.55):
            box(paint,x,-h*.95,x+.87,h*.87)
            box('#fff4cb',x,-h*.58,x+.87,-h*.32)
        if n in (4,6):
            oval('#0a382f',-3,-h*.8,3,h*.8)
            oval(hot,-2.58,-h*.6,2.55,h*.6)
            oval('#d5ffc9',-1.9,-h*.44,1,.05)
            for j in (-1,0,1):
                line('#334355',.25,(j-.44,-h*.77),(j+.12,h*.83))
        else:
            box('#334660',-1.7,-.14,1.2,.26)
            line(hot,.16,(-1.6,-.12),(.45,-.12))
            line(paint,.52,(4,0),(7,0))
    return im


accent_glow=[(89,217,255),(255,119,68),(255,186,65),(114,223,196),(211,107,255)]


def ordnance(out):
    for fam,types in [('cmbtmisl',[0,1,2,3,4,5,6,9,10]),('cmbtfgtr',range(5))]:
        for n in types:
            for frame in range(1 if n>=9 else 3):
                if fam=='cmbtmisl' and n in (5,6):
                    base=plasma(frame/3,n==5)
                    size=47
                else:
                    kind=f'f{n}' if fam=='cmbtfgtr' else str(n if n<5 else n-4)
                    body=vehicle(kind,frame)
                    # Preserve the small silhouette inside the transparent canvas.
                    side=108 if fam=='cmbtfgtr' else 150
                    if n>=9:
                        side=60
                    body=body.resize((side,side),Image.Resampling.LANCZOS)
                    base=Image.new('RGBA',(252,252))
                    if fam=='cmbtfgtr':
                        x,y=grid(42,42,6)
                        py=[2.3,4.4,5.6,3.8,3.25][n]/2
                        glow=np.zeros_like(x)
                        core=np.zeros_like(x)
                        for dy in (0,-py,py):
                            dx=x+(3.6 if dy else 2.85)
                            length=(2.65,1.9,2.25)[frame]*(1 if dy else 1.18)
                            glow+=exp(-(dx/length)**2-1.6*(y-dy)**2)*.79
                            core+=exp(-(dx/length)**2-14*(y-dy)**2)
                        base=emit([(glow,accent_glow[n]),(core,FROST)])
                    offsets=[(0,0)] if fam=='cmbtfgtr' else [(-2,0)]
                    if n>=9:
                        offsets=[(-9,0),(-3,-8),(-3,0),(-3,8),(6,-4),(6,4)]
                    for dx,dy in offsets:
                        base.alpha_composite(body,(126+6*dx-side//2,126+6*dy-side//2))
                    size=31 if n>=9 else 23
                anchor={23:12,47:23,31:17}[size]
                for i in range(16):
                    image=base.rotate(i*22.5,resample=Image.Resampling.BICUBIC)
                    off=image.width//2-anchor*6
                    w=20 if i==15 and fam=='cmbtmisl' and n<5 else size
                    save(out, image.crop((off,off,off+w*6,off+size*6)),fam,n*16+i,frame)
