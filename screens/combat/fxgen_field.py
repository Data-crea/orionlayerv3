"""The effects' fields, blasts, beam textures, star field and cursor — HD
EXTENSION `battle_effects`: computed here, from no picture
(`tools/fx_sprites.py`). An entry keeps the size and frame count of the
stored drawing it stands for; a negative one is a spherical blast
(`sphersfx`), its radius the shown ring's (`cbblast.ring`).
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import map_coordinates

from . import cbblast
from .fxgen_fly import (FROST, GOLD, ICE, MINT, PINK, TAU, cos, emit, exp,
                        gas, grid, save, sin)

def field(e,i,n,w,h,k):
    x,y=grid(w,h,k)
    x,y=x*2/w,y*2/h
    r=np.hypot(x,y)
    a=np.arctan2(y,x)
    t=i/n
    fade=np.clip((1-r)*12,0,1)
    if e in (3,4,5,7,41):
        # Advect the noise with the front of the fireball. Charred pockets
        # stay cool while the crest breaks into small tongues of flame.
        q=.24+.71*(1-(1-t)**3)
        f=gas(4*x/q,4*y/q+t)
        d=r/q+.27*f+.064*sin(7*a+f)
        folds=abs(gas(4*x/q+f,4*y/q+t))
        heat=np.maximum(0,1.31-d-.93*t+.51*f-.88*folds)
        heat+=.3*exp(-40*(d-.72)**2)*(1+f)*(1-t)
        ash=np.clip((1-d)*2.5,0,1)*(1-t**4)
        return emit([(fade*ash,(54,39,48)),(fade*heat,(520,52,4)),
                     (fade*heat**2,(255,390,60)),(fade*heat**4,(82,136,380)),
                     (fade*exp(-9*r*r)*(1-t)**4,(200,86,8))],fade*ash*.86)
    if e in (43,44,45,46):
        t=i/8
        X,Y=(x*.97+y*.24),(-x*.24+y*.97)
        d=np.hypot(X,Y*4.2)
        theta=np.arctan2(Y*4.2,X)
        disc=exp(-6*(d-.49)**2)*(.6+.25*sin(54*d+theta*3+t*TAU)+
                 .15*cos(112*d+theta*2+t*TAU*2))
        b=.24+.017*sin(TAU*t)+.07*(i>=8)
        front=np.where(Y>0,1,np.clip((r-b)*75,0,1))
        dark=np.clip((r-b+.026)*36,0,1)
        lens=exp(-1000*(r-b)**2)*(.58+.33*cos(5*a+TAU*t))
        halo=exp(-100*(r-b)**2)
        return emit([(dark*fade*exp(-3*r*r), (62,28,158)),(dark*halo,(136,61,195)),
                     (lens,(255,218,142)),(front*fade*disc,(451,206,75)),
                     (front*exp(-900*Y**2-2*X**2),(255,241,199))],
                    np.clip((b+.015-r)*90,0,1))
    if e==42:
        q=.12+.86*min(1,(i+1)/6,(20-i)/6)
        d=np.hypot(x,y)/q
        f=gas(x*2,y*4-t*3)
        v=d+.046*f
        return emit([(fade*exp(-6*d*d),ICE),(fade*exp(-46*(v-.72)**2), (43,109,245)),
                     (fade*exp(-790*(v-.72)**2)*(1+f),FROST),
                     (fade*exp(-66*x*x-y*y*2)*q,FROST)])
    if 48<=e<=51:
        d=r+.052*sin(11*a+TAU*t)+.026*cos(21*a-TAU*t)
        return emit([(fade*exp(-14*(d-.60)**2)*.62,GOLD),
                     (fade*exp(-260*(d-.73)**2)*(.62+.26*sin(15*a-TAU*t)), (255,245,185))])
    if e in range(9,14) or 53<=e<=67:
        face=e-9 if e<14 else (e-53)%5
        a+=face*TAU/16
        X,Y=r*cos(a),r*sin(a)
        facet=np.maximum(abs(Y),abs(X)*.866+abs(Y)*.5)
        ridge=exp(-500*(facet-.83)**2)
        lattice=abs(sin(X*9)+cos(Y*13))
        return emit([(fade*(.16+.42*r**4),ICE),(fade*ridge,ICE),
                     (fade*.63*exp(-3900*(r-.94)**2),FROST),
                     (fade*exp(-260*lattice**2)*.24,FROST),
                     (fade*exp(-40*((X+.45)**2+(Y+.64)**2)),FROST)])
    if e==14 or 16<=e<=39:
        travel=e==14
        pulse=e>=36
        if pulse:
            r=r/(.27+.72*min(1,t*2))
            fade=np.clip((1-r)*8,0,1)*(1-.55*t)
        a=a+(e%5)*TAU/16
        b=TAU*t
        f=gas(x*2,y*2)
        phase=5*a+.75*sin(9*r+b)+2*f
        radial=sin(phase)
        ring=sin(12*r+1.35*abs(cos(phase))+.43*sin(a*7+b)+f)
        net=exp(-26*np.minimum(radial**2,ring**2))
        return emit([(fade*(.2+.63*net+.28*f),(255,68,6)),
                     (fade*net**4,(254,202,45)),
                     (fade*exp(-6*r*r)*(2 if travel else .32),GOLD)])
    if e in (6,52) or e<0:
        if e<0:
            rad=cbblast.ring(-e,i)
            q=rad/135
            if e==-4:
                t=i/11 if i<11 else (i-11)/12
            y*=h/w
            r=np.hypot(x,y)
            tint=(179,109,255)
        else:
            q=.13+.85*(1-(1-t)**5)
            tint=MINT if e==6 else ICE
        f=gas(2*x+t,2*y)
        d=r-q+.021*f
        gain=(1-t**3)*fade
        peak=exp(-1250*d*d)
        return emit([(gain*(.24+.12*f)*np.clip(-d*9,0,1),tint),
                     (gain*exp(-70*d*d)*(.38+.25*f),tint),
                     (gain*peak*(.64+.51*f+.11*sin(a*57)),tint),
                     (gain*exp(-4900*d*d)*np.maximum(0,.35+f),FROST),
                     (gain*exp(-25*r*r)*(1-t),tint)])
    if e==0:
        paths=Image.new('L',(w*k,h*k))
        draw=ImageDraw.Draw(paths)
        rng=np.random.default_rng(128+i)
        def arc(start,end,thick):
            pts=[start,end]
            for j in range(5):
                mid=[]
                for l,r in zip(pts,pts[1:]):
                    mid.extend([l,(l+r)/2+rng.normal(0,k*3.4/2**j,2)])
                pts=mid+[end]
            draw.line([tuple(p) for p in pts],255,thick)
        c=np.array([w*k/2,h*k/2])
        for j in range(7):
            theta=TAU*(j+rng.random()*.55)/7
            p=c+c*.82*np.array([cos(theta),sin(theta)])
            arc(c,p,k)
            arc((p+c)/2,p*.85,k//2)
        return emit([(np.asarray(paths)/255,FROST),
                     (np.asarray(paths.filter(ImageFilter.GaussianBlur(k)))/96,ICE),
                     (np.asarray(paths.filter(ImageFilter.GaussianBlur(4*k)))/64,(83,39,174))])
    # Line textures run from -1 to 1. Each uses the existing animation counter.
    u=(x+1)*.5
    b=TAU*t
    wave=sin(4*TAU*u-b)
    edge=np.clip((1-abs(y))*6,0,1)
    if e==2:
        d=y/(.14+.86*u)
        band=exp(-38*sin(17*u+b*.5+.66*d*d)**2)
        return emit([(edge*exp(-2*d*d)*(.26+.7*band),MINT),
                     (edge*exp(-120*(abs(d)-.86)**2),MINT),
                     (edge*exp(-600*(abs(d)-.86)**2),FROST)])
    if e==8:
        d=y-.66*wave
        return emit([(edge*exp(-4*y*y)*.65,PINK),
                     (edge*(exp(-60*d*d)+exp(-80*(y+.66*wave)**2)),PINK),
                     (edge*exp(-450*d*d),FROST),(exp(-180*y*y),ICE)])
    if e==40:
        q=.16+.72*sin(np.pi*(i+1)/19)
        d=y/q+.08*wave
        f=gas(u*12,d+t)
        return emit([(edge*exp(-2*d*d)*(1+.43*f),GOLD),
                     (edge*exp(-14*d*d)*(1+f),FROST),
                     (edge*exp(-120*(abs(d)-.75)**2),GOLD)])
    tint={1:ICE,15:(67,255,237),47:PINK}[e]
    strands=sum(exp(-170*(y-.52*sin(12*u+b+j*TAU/3))**2) for j in range(3))
    if e==15:
        strands=exp(-55*sin(11*y)**2)*(.6+.5*sin(u*90+b))
    return emit([(edge*(exp(-4*y*y)*.43+strands*.87),tint),
                 (exp(-170*y*y),FROST),(strands**3*.25,FROST)])


def fields(out):
    names={0:(73,73,7),1:(76,27,7),2:(129,19,7),3:(23,23,18),4:(47,47,12),
           5:(95,95,12),6:(192,192,12),7:(23,23,7),8:(308,39,8),14:(39,39,12),
           15:(303,16,3),40:(460,40,18),41:(119,119,9),42:(59,157,20),
           47:(303,16,3),52:(245,245,11),-3:(270,257,12),-4:(270,257,23)}
    for base,sizes,n in [(9,[73]*5,1),(16,[76]*5+[63]*5+[48]*5+[25]*5,4),
                         (36,[29,53,67,80],20),(43,[73,60,46,23],16),
                         (48,[85,69,50,40],4),(53,[23]*5+[46]*5+[60]*5,1)]:
        for i,size in enumerate(sizes):
            names[base+i]=(size,size,19 if base+i in (36,37) else n)
    for e,(w,h,n) in names.items():
        for i in range(n):
            k=3 if max(w,h)>160 else 6
            im=field(e,i,n,w,h,k)
            save(out,im,'sphersfx' if e<0 else 'cmbtsfx',-e-3 if e<0 else e,i)


def space(out):
    # Periodic background so camera motion never reveals a seam.
    for e in (46,35):
        w,h=1920,1440
        rng=np.random.default_rng(108)
        x,y=grid(640,480,3)
        f=np.zeros_like(x)
        for size in (4,8,16,32,64,128,256,512):
            f+=map_coordinates(rng.standard_normal((size,size),dtype='f'),
                               (x*size/640,y*size/480),order=1,mode='grid-wrap')/size**.57
        v=np.clip(.54+f*.42,0,1.3)
        dust=np.array((9,17,28) if e==46 else (82,30,73))
        sky=Image.fromarray(np.uint8((v*v)[...,None]*dust+[3,6,14]))
        for _ in range(2100):
            pos=(int(rng.integers(w)),int(rng.integers(h)))
            b=rng.random()**3
            sky.putpixel(pos,(round(30+b*134),round(42+b*132),round(65+b*126)))
        save(out,sky,'combat',e,0)
    for e,w in enumerate((28,50,77),32):
        for i in range(5):
            im=Image.new('RGBA',(w*6,)*2)
            draw=ImageDraw.Draw(im)
            for _ in range(4):
                d=w*1.04
                pts=[(6,d),(6,13),(13,6),(d,6)]
                for thickness,col in [(11,(2,14,24,170)),(6,(42,158,195,220)),(2,(194,249,255))]:
                    draw.line(pts,col,thickness)
                draw.line((d+6+i*2,6,d+12+i*2,6),(135,239,255),4)
                im=im.transpose(Image.Transpose.ROTATE_90)
                draw=ImageDraw.Draw(im)
            save(out,im,'combat',e,i)
    # Antares has no turning climate map.
    x,y=grid(108,108,6)
    x,y=x/52,y/52
    r=np.hypot(x,y)
    z=np.sqrt(np.clip(1-r*r,0,1))
    v=gas(4*x+z,4*y+z)
    light=np.clip(.57*z-.54*x-.6*y,0,1)
    rim=exp(-19*(1-r))
    save(out,emit([((r<1)*light*(.63+.52*v),(162,129,181)),
               ((r<1)*light*np.clip((v-.23)*4,0,1), (125,96,110)),
               ((r<1)*exp(-17*abs(v+.21)),(158,45,19)),
               (exp(-1150*(1-r)**2)*(.21+light),(212,139,255))],
              (r<1).astype(float)),'cmbtplnt',60,0)
