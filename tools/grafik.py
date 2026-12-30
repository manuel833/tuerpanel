"""Erzeugt firmware/esphome/panel_art.h (Hintergrund, Symbole, Schriften) für 320x480 Pixel.

Mit --small entsteht panel_art_small.h für 240x320 Pixel.
Maße stehen in Entwurfseinheiten mit 240 Einheiten Breite.

Benötigt Pillow und numpy. Eigene Schriften lassen sich per --sans, --bold und --serif angeben.
"""
import argparse, math, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageColor
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import CHARSET, ROOT

ap = argparse.ArgumentParser()
FONTS = Path(__file__).resolve().parent / 'fonts'
ap.add_argument('--sans', default=str(FONTS / 'Rubik-Regular.ttf'))
ap.add_argument('--bold', default=str(FONTS / 'Rubik-Bold.ttf'))
ap.add_argument('--serif', default=str(FONTS / 'Caladea-Regular.ttf'))
ap.add_argument('--small', action='store_true', help='für das 2,8"-Display mit 240x320')
args = ap.parse_args()
random.seed(81)
K=1 if args.small else 4/3
S=4; paper='#101928'; deep='#0C1522'; gold='#FFCD87'; milk='#FFF5E7'
def new(w,h,fill=paper):
 global im,d
 im=Image.new('RGB',(w*S,h*S),fill);d=ImageDraw.Draw(im)
def coords(pts):return tuple(round(f*S) for f in pts)
def rect(x,y,w,h,fill,r=0,border=None,b=1):
 a=coords([x,y,x+w,y+h]);d.rounded_rectangle((a[0],a[1],a[2]-1,a[3]-1),radius=int(r*S),fill=fill,outline=border,width=round(b*S))
def oval(x,y,r,fill,border=None,b=1):
 d.ellipse(coords([x-r,y-r,x+r,y+r]),fill=fill,outline=border,width=round(b*S))
def stroke(pts,col,width=1.6):
 d.line(coords(pts),fill=col,width=round(width*S),joint='curve')
 for i in [0,-2]:oval(pts[i],pts[i+1],width/2-.08,col)
def poly(pts,col):d.polygon(coords(pts),fill=col)
def arc(x,y,r,a1,a2,col,width=1.7):d.arc(coords([x-r,y-r,x+r,y+r]),a1,a2,col,round(width*S))
def icon(name,x,y,c=gold,k=1):
 def l(*v,w=1.8):
  stroke([a*k+(x if i%2==0 else y) for i,a in enumerate(v)],c,w*k)
 def b(a,q,r,filled=False):oval(x+a*k,y+q*k,r*k,c if filled else None,c,1.8*k)
 if name=='grid':
  for a in [-7,0,7]:
   for v in [-7,0,7]:b(a,v,1.9,True)
 elif name=='bulb':
  arc(x,y-2*k,7.6*k,42,498-360,c,0) if False else None
  arc(x,y-2*k,8*k,140,400,c,1.9*k)
  l(-5.65,2.4,-3.3,6,3.3,6,5.65,2.4);l(-2.5,9,2.5,9);l(-1,11.8,1,11.8)
  for a in (208,270,332):
   ang=math.radians(a);l(11*math.cos(ang),11*math.sin(ang)-2,13*math.cos(ang),13*math.sin(ang)-2,w=1.5)
 elif name=='bell':
  arc(x,y-1.6*k,7.7*k,180,360,c,1.9*k);l(0,-11,0,-9)
  l(-6.8,-1.6,-7.3,2,-9.6,6,-9,6.6,9,6.6,9.6,6,7.3,2,6.8,-1.6);arc(x,y+8*k,3*k,18,162,c,2*k)
 elif name=='right':l(-2.5,-5.5,3,0,-2.5,5.5)
 elif name=='back':l(2,-7,-5,0,2,7)
 elif name=='ok':l(-8,0,-2,6,9,-6,w=2.6)
 elif name=='wrong':l(-6,-6,6,6,w=2.6);l(6,-6,-6,6,w=2.6)
 elif name=='delete':l(-12,0,-5,-8,11,-8,11,8,-5,8,-12,0);l(-1,-3,5,3);l(5,-3,-1,3)
 elif name=='key':b(-4,-4,6);l(.5,.5,9,9);l(4,4,7,1);l(7.5,7.5,10,5)
 elif name=='lock':
  arc(x,y-3*k,6*k,180,360,c,2*k);rect(x-9*k,y-3*k,18*k,14*k,None,3*k,c,1.9*k);l(0,2,0,5)
 elif name=='plus':l(0,-7,0,7);l(-7,0,7,0)
 elif name=='power':arc(x,y,9*k,-66,246,c,2*k);l(0,-10,0,-1)
 elif name=='door':
  l(-10,9,10,9);l(-7,9,-7,-10,7,-10,7,9);b(3,0,1.2,True)
 elif name=='sofa':
  rect(x-10*k,y-4*k,20*k,11*k,None,3*k,c,1.6*k);l(-7,-4,-7,-8,7,-8,7,-4);l(-6,-2,-6,2,6,2,6,-2);l(-7,7,-7,9);l(7,7,7,9)
 elif name=='kitchen':
  l(-10,-5,10,-5,10,9,-10,9,-10,-5);l(-4,-8,4,-8);l(0,-8,0,-10);l(-12,-1,-10,-1);l(12,-1,10,-1)
 elif name=='trash':
  l(-9,-7,9,-7);l(-3,-7,-3,-10,3,-10,3,-7);l(-7,-6,-6,9,6,9,7,-6);l(-2,-2,-2,5);l(2,-2,2,5)
 elif name=='touch':b(0,0,8);b(0,0,2,True);l(-13,0,-6,0);l(13,0,6,0);l(0,-13,0,-6);l(0,13,0,6)
def capture(key,area=None):
 v=im if area==None else im.crop(coords(area))
 art[key]=v.resize((v.width//S,v.height//S),Image.Resampling.LANCZOS)
def background():
 global d,im
 new(240,156)
 for y in range(156*S):
  v=y/S
  colors=[(0,'#0e192c'),(39,'#243551'),(74,'#695775'),(95,'#D3877F'),(111,'#ffc794'),(145,'#b1aaab'),(156,paper)]
  for (ay,aa),(by,bb) in zip(colors,colors[1:]):
   if ay<=v<=by:
    col=tuple(int(i+(j-i)*(v-ay)/(by-ay)) for i,j in zip(ImageColor.getrgb(aa),ImageColor.getrgb(bb)))
    d.line((0,y,240*S,y),fill=col);break
 def glow(x,y,rad,col,opacity):
  global im,d
  cover=Image.new('L',im.size,0);b=ImageDraw.Draw(cover);b.ellipse(coords([x-rad,y-rad,x+rad,y+rad]),opacity)
  im.paste(col,(0,0,*im.size),cover.filter(ImageFilter.GaussianBlur(rad*S*.78)));d=ImageDraw.Draw(im)
 glow(195,38,21,'#ffeab1',59)
 for i in range(82):
  x=random.uniform(4,238);y=random.uniform(1,90)
  if (x>138 or y>68) and (x-197)**2+(y-36)**2>260:oval(x,y,random.uniform(.15,.55),random.choice(['#D7DEF0','#8F95AD','#FAC29A']))
 for x,y in [(163,26),(221,61),(143,55)]:
  stroke([x-1.4,y,x+1.4,y],milk,.6);stroke([x,y-1.5,x,y+1.5],milk,.6)
 oval(197,36,13,'#FFE3B2');oval(201,32,12,'#333F57')
 for x,y,length in [(12,85,58),(168,89,37),(110,91,55),(85,75,31),(10,95,85)]:
  poly([x,y,x+length*.45,y-1.4,x+length,y], '#CC8C90')
 poly([0,72,16,85,34,81,60,101,93,76,108,82,119,78,149,100,174,88,189,90,218,75,240,74,240,156,0,156],'#645A77')
 poly([66,96,93,76,108,82,103,82,96,81,91,85,88,83,85,86,83,85],'#E4ABB0')
 poly([0,77,32,100,50,96,62,102,71,97,96,111,113,102,138,88,148,91,174,71,183,77,192,85,203,80,224,91,240,81,240,156,0,156],'#39435D')
 poly([151,90,174,71,188,82,177,77,174,79,172,76,166,83,166,79],'#B38B97')
 poly([0,91,45,104,75,118,123,111,170,104,227,76,240,79,240,156,0,156],'#23334E')
 def pine(x,y,h,col):
  stroke([x,y,x,y-h],col,max(.4,h/46))
  for j in range(6):
   a=x;b=y-h+h*j*.118;r=h*(.042+j*.021)
   poly([x,b,x-r*.8,b+h*.159,x-r*.53,b+h*.15,x-r,b+h*.23,x,b+h*.194,x+r,b+h*.221,x+r*.6,b+h*.16,x+r*.85,b+h*.185],col)
 for i in range(72):
  x=random.uniform(0,240);pine(x,131-abs(120-x)*.22,random.uniform(5,20),'#1B2C46')
 for x,y,h in [(0,132,62),(15,126,60),(24,133,44),(40,119,30),(202,136,54),(228,128,63),(215,141,42),(234,130,79)]:pine(x,y,h,'#101D31')
 # Gabled house, a lit entry, timber siding and glazed facade.
 poly([38,127,38,100,81,77,119,99,119,140,38,145],'#131D2F')
 poly([81,77,131,84,169,102,119,99],'#25334B')
 for x in range(45,115,3):stroke([x,99-20*(1-abs(x-81)/37),x,137],'#334052',.56)
 poly([103,103,156,88,200,104,200,136,103,139],'#152236')
 poly([105,107,156,92,193,106,193,110,156,97,105,111],'#93604E')
 poly([34,101,81,74,124,99,123,103,81,80,34,106],'#0A1726')
 stroke([35,101,81,74,124,99],'#B58372',.85)
 poly([95,104,156,85,204,102,204,106,156,90,95,109],'#091422')
 stroke([95,104,156,85,204,102],'#9A7276',.9)
 for a,b,w,h in [(51,104,20,20),(76,92,11,11),(82,112,11,19),(114,109,28,21),(159,108,25,16)]:
  rect(a-1,b-1,w+2,h+2,'#0E1422')
  rect(a,b,w,h,'#FFA551');rect(a,b,w,h*.46,'#FFDB91');rect(a+1,b+1,w*.2,h-1,'#DF7B39')
  for x in np.arange(a+w/3,a+w-.5,w/3):stroke([x,b,x,b+h],'#322438',1.25)
  stroke([a,b+h*.46,a+w,b+h*.46],'#8A4B40',.7)
  glow(a+w/2,b+h/2,w*.67,'#FF9D33',73)
 for yy in (118,123,128):stroke([109,yy,190,yy],'#1D2333',.9)
 for x in range(109,191,9):stroke([x,117,x,130],'#141E30',1)
 poly([0,115,23,126,42,123,77,132,149,131,176,125,216,126,240,109,240,156,0,156],paper)
 for x,y,h in [(5,144,46),(26,150,49),(39,137,28),(196,142,38),(217,150,55),(238,139,35)]:pine(x,y,h,paper)
 for i in range(7):
  y=132+i*3;rect(81-i*2.7,y,12+i*2.4,1.6,['#B8774A','#945B42','#6B4541','#4F3A3B','#362D34','#272634','#1A2030'][i])
 for x,y in [(47,125),(104,126),(151,129),(186,122)]:
  stroke([x,y,x,y+5],'#0A1423',1.4);oval(x,y,1,'#FFDA84');glow(x,y,4,'#FFA132',125)
background()
sky = im.resize((round(240*K), round(156*K)), Image.Resampling.LANCZOS)

def icon2(name, x, y, c, k=1):
    def l(*v, w=1.8):
        stroke([a*k+(x if i%2==0 else y) for i, a in enumerate(v)], c, w*k)
    def b(a, q, r, filled=False): oval(x+a*k, y+q*k, r*k, c if filled else None, c, 1.8*k)
    def r(a, q, w, h, rad=2): rect(x+a*k, y+q*k, w*k, h*k, None, rad*k, c, 1.8*k)
    if name == 'plug':
        r(-6, -4, 12, 9, 3); l(-3, -4, -3, -10); l(3, -4, 3, -10); l(0, 5, 0, 11)
    elif name == 'garage':
        l(-11, -2, 0, -10, 11, -2); l(-9, -3, -9, 10); l(9, -3, 9, 10)
        for q in (1, 5, 9): l(-5, q, 5, q)
    elif name == 'scene':
        l(0, -11, 2.5, -2.5, 11, 0, 2.5, 2.5, 0, 11, -2.5, 2.5, -11, 0, -2.5, -2.5, 0, -11)
    elif name == 'music':
        l(-4, 7, -4, -7, 8, -10, 8, 5); b(-7, 7, 3, True); b(5, 5, 3, True)
    elif name == 'fan':
        b(0, 0, 2, True)
        for a in range(3):
            ang = math.radians(a*120-90)
            b(6.5*math.cos(ang), 6.5*math.sin(ang), 4.5)
    elif name == 'home':
        l(-11, 0, 0, -10, 11, 0); l(-8, -2, -8, 10, 8, 10, 8, -2); l(-2.5, 10, -2.5, 3, 2.5, 3, 2.5, 10)
    elif name == 'play':
        l(-6, -9, 9, 0, -6, 9, -6, -9)
    elif name == 'user':
        b(0, -5, 4.5); arc(x, y+11*k, 9*k, 180, 360, c, 1.9*k); l(-8.2, 10.5, 8.2, 10.5)
    else:
        icon(name, x, y, c, k)

out = ['// Erzeugt von tools/grafik.py', '#pragma once', '#include <stdint.h>']
# ESPHome bindet beide Dateien ein, aktiv ist jeweils nur eine.
if args.small:
    out += ['#ifdef PANEL_SMALL']
else:
    out += ['#ifdef PANEL_SMALL', '#include "panel_art_small.h"', '#else']
out += ['namespace panel { namespace art {',
       'struct Sprite { unsigned w,h; const uint8_t *data; };',
       'struct Mask { uint8_t w,h; const uint8_t *data; };',
       'struct Glyph { uint32_t off; uint8_t w,h; int8_t x,y; uint8_t adv; };',
       'struct Font { const Glyph *glyphs; const uint8_t *data; uint8_t line, mid; };']

def arr(name, vals):
    vals = list(vals) or [0]
    out.append('alignas(4) inline constexpr uint8_t %s[]={' % name)
    out.extend(','.join(map(str, vals[i:i+48]))+',' for i in range(0, len(vals), 48))
    out.append('};')

def nibbles(img):
    px = [min(15, (v+8)//17) for v in img.tobytes()]
    if len(px) % 2: px.append(0)
    return [(px[i] << 4) | px[i+1] for i in range(0, len(px), 2)]

def pack(vals):
    result = []; i = 0
    while i < len(vals):
        j = i+1
        while j < len(vals) and vals[j] == vals[i] and j-i < 128: j += 1
        if j-i >= 3:
            result += [127+j-i, vals[i] & 255, vals[i] >> 8]; i = j
        else:
            k = i+1
            while k < len(vals) and k-i < 128 and not (k+2 < len(vals) and vals[k] == vals[k+1] == vals[k+2]): k += 1
            result.append(k-i-1)
            for v in vals[i:k]: result += [v & 255, v >> 8]
            i = k
    return result

pic = np.asarray(sky).astype(np.uint16)
codes = ((pic[:, :, 0] >> 3) << 11) | ((pic[:, :, 1] >> 2) << 5) | (pic[:, :, 2] >> 3)
arr('data_sky', pack(codes.flatten().tolist()))
out.append('inline constexpr Sprite s_sky={%d,%d,data_sky};' % sky.size)

def mask(key, name, size, k):
    global im, d
    im = Image.new('L', (size*S, size*S), 0); d = ImageDraw.Draw(im)
    icon2(name, size/2, size/2, 255, k)
    px = round(size*K)
    arr('m_'+key, nibbles(im.resize((px, px), Image.Resampling.LANCZOS)))
    out.append('inline constexpr Mask i_%s={%d,%d,m_%s};' % (key, px, px, key))

for name in ['grid', 'bulb', 'bell', 'right', 'back', 'ok', 'delete', 'power', 'touch']:
    mask(name, name, 36, 1.2 if name in ('touch', 'grid') else 1.0)
mask('grid_xl', 'grid', 64, 2.4)
mask('bulb_xl', 'bulb', 64, 2.0)
for name in ['wrong', 'lock', 'bell', 'ok', 'key', 'grid', 'touch']:
    mask('big_'+name, name, 48, 1.55)
chan = ['bulb', 'plug', 'door', 'garage', 'scene', 'music', 'fan', 'lock', 'home', 'play']
for name in chan: mask('c_'+name, name, 30, 0.95)
out.append('inline constexpr const Mask *CHANNEL_ICONS[]={%s};' % ','.join('&i_c_'+n for n in chan))

def load(path, size, index):
    return ImageFont.truetype(path, size)

def make_font(key, path, size, index=0):
    size = round(size*K)
    f = load(path, size, index)
    asc, desc = f.getmetrics()
    cap = f.getbbox('H', anchor='ls')
    data = []; glyphs = []
    for ch in CHARSET:
        adv = round(f.getlength(ch))
        x0, y0, x1, y1 = f.getbbox(ch, anchor='ls')
        w, h = x1-x0, y1-y0
        if ch == ' ' or w <= 0 or h <= 0:
            glyphs.append('{%d,0,0,0,0,%d}' % (len(data), adv)); continue
        g = Image.new('L', (w, h), 0)
        ImageDraw.Draw(g).text((-x0, -y0), ch, font=f, fill=255, anchor='ls')
        glyphs.append('{%d,%d,%d,%d,%d,%d}' % (len(data), w, h, x0, y0, adv))
        data += nibbles(g)
    arr('fd_'+key, data)
    out.append('inline constexpr Glyph fg_%s[]={%s};' % (key, ','.join(glyphs)))
    out.append('inline constexpr Font f_%s={fg_%s,fd_%s,%d,%d};' % (key, key, key, round(size*1.25), round(-cap[1]/2)))
    print(key, len(data))

make_font('small', args.sans, 12)
make_font('body', args.sans, 14)
make_font('label', args.bold, 15)
make_font('head', args.bold, 19)
make_font('big', args.bold, 26)
make_font('title', args.serif, 34)
make_font('title2', args.serif, 26)
out.append('} }')
out.append('#endif')
(ROOT/('firmware/esphome/panel_art_small.h' if args.small else 'firmware/esphome/panel_art.h')).write_text('\n'.join(out)+'\n')
