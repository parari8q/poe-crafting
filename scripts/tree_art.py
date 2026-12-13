# Buduje atlasy grafik drzewka (ikony, ramki, tła ascendancy) z plików PoB-PoE2 i dopisuje meta do trees/poe2-<v>.json
import sys, os, json, math, subprocess
sys.path.insert(0, os.path.dirname(__file__)); import tree_dds as dds
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
V, TREE = sys.argv[1], sys.argv[2]
WEBP = V >= '1_0'           # 0_5 /home/claude/treedl/tree.json
SRC = f'/home/claude/treeart/v{V.replace("_","")}'; os.makedirs(SRC, exist_ok=True)
REPO = '/home/claude/poe-crafting/kampania/trees'; OUT = f'{REPO}/img/{V}'; os.makedirs(OUT + '/asc', exist_ok=True)
B = f'https://raw.githubusercontent.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/dev/src/TreeData/{V}/'
t = json.load(open(TREE)); C = json.load(open(f'{REPO}/poe2-{V}.json')); DC = t['spriteCoords'] if WEBP else t['ddsCoords']
def where(name, pref=()):
    fs = [f for f in DC if name in DC[f]]
    for p in pref:
        for f in fs:
            if f.startswith(p): return f
    return fs[0] if fs else None
cache = {}
def sheet(f):
    if f not in cache:
        p = f'{SRC}/{f}'
        if not os.path.exists(p):
            subprocess.run(['curl', '-sf', '-o', p, B + f], check=True)
        cache[f] = Image.open(p).convert('RGBA') if WEBP else dds.load(p)
    return cache[f]
def sprite(name, pref=()):
    f = where(name, pref)
    if not f: return None
    v = DC[f][name]; d = sheet(f)
    if WEBP: return d.crop((v['x'], v['y'], v['x'] + v['w'], v['y'] + v['h']))
    if isinstance(v, list):
        x, y, w, h, l = v; return d['layer'](l - 1).crop((x, y, x + w, y + h))
    return d['layer'](v - 1)
# --- ikony ---
CELL = 64
mask = Image.new('L', (CELL * 4, CELL * 4), 0); ImageDraw.Draw(mask).ellipse((6, 6, CELL * 4 - 6, CELL * 4 - 6), fill=255)
mask = mask.resize((CELL, CELL), Image.LANCZOS)
icons, iconIdx = [], {}
for nid, n in C['nodes'].items():
    tn = t['nodes'][nid]; ic = tn.get('icon')
    if n[2] in ('S', 'J') or not ic: n[6:] = [-1]; continue
    if ic not in iconIdx:
        im = sprite(ic, ('skills.webp', 'skills_128', 'skills_172', 'skills_176', 'skills_64'))
        if im is None: n[6:] = [-1]; continue
        iconIdx[ic] = len(icons); icons.append(im.convert('RGBA').resize((CELL, CELL), Image.LANCZOS))
    n[6:] = [iconIdx[ic]]
cols = 32; rows = math.ceil(len(icons) / cols)
A = Image.new('RGBA', (cols * CELL, rows * CELL)); Ad = Image.new('RGBA', A.size)
for i, im in enumerate(icons):
    x, y = i % cols * CELL, i // cols * CELL
    a = im.copy(); a.putalpha(Image.composite(im.getchannel('A'), Image.new('L', im.size, 0), mask))
    A.paste(a, (x, y))
    d = ImageEnhance.Brightness(ImageEnhance.Color(a).enhance(0.35)).enhance(0.55); Ad.paste(d, (x, y))
A.save(f'{OUT}/icons.webp', quality=82, method=6); Ad.save(f'{OUT}/icons-dim.webp', quality=78, method=6)
# --- ramki ---
FS = 0.5 if WEBP else 0.6; frames, fidx, sprites, simg = [], {}, [], []
def spr(name):
    if name in fidx: return fidx[name]
    im = sprite(name, ('frame.webp', 'group-background',))
    if im is None: fidx[name] = -1; return -1
    im = im.convert('RGBA')
    if not WEBP: im = im.resize((max(1, round(im.width * FS)), max(1, round(im.height * FS))), Image.LANCZOS)
    fidx[name] = len(simg); simg.append(im); return fidx[name]
fset = {}
for nid, n in C['nodes'].items():
    tn = t['nodes'][nid]
    if n[2] == 'S': n.append(-1); continue
    if tn.get('isAscendancyStart'): ov = {'unalloc': 'AscendancyMiddle', 'alloc': 'AscendancyMiddle', 'path': 'AscendancyMiddle'}
    else:
        ov = tn.get('nodeOverlay') or t['nodeOverlay']['Keystone' if tn.get('isKeystone') else 'Notable' if tn.get('isNotable') else 'Socket' if tn.get('isJewelSocket') else 'Normal']
    k = (ov['unalloc'], ov['alloc'], ov['path'])
    if k not in fset: fset[k] = len(frames); frames.append([spr(x) for x in k])
    n.append(fset[k])
startS = spr('PSStartNodeBackgroundInactive')
# pakowanie półkowe
W = 1024; x = y = sh = 0
for i, im in enumerate(simg):
    if x + im.width > W: x, y, sh = 0, y + sh + 2, 0
    sprites.append([x, y, im.width, im.height]); x += im.width + 2; sh = max(sh, im.height)
F = Image.new('RGBA', (W, y + sh))
for s, im in zip(sprites, simg): F.paste(im, (s[0], s[1]))
F.save(f'{OUT}/frames.webp', quality=85, method=6)
# --- tła ascendancy ---
ascBg = {}
asc_used = {n[5] for n in C['nodes'].values() if n[5]}
for cl in t['classes']:
    for a in cl['ascendancies']:
        if a['id'] not in asc_used: continue
        bg = a['background']; im = sprite(bg['image'], ('background-', 'ascendancy-background_1500',))
        if im is None: continue
        im.convert('RGBA').resize((640, 640), Image.LANCZOS).save(f'{OUT}/asc/{a["id"].replace(" ", "_")}.webp', quality=78, method=6)
        ascBg[a['id']] = [round(bg['x']), round(bg['y']), bg['width']]
C['art'] = {'dir': f'img/{V}/', 'cell': CELL, 'cols': cols, 'fs': FS, 'frames': frames, 'sprites': sprites, 'start': startS, 'ascBg': ascBg}
json.dump(C, open(f'{REPO}/poe2-{V}.json', 'w'), separators=(',', ':'), ensure_ascii=False)
print(V, 'icons', len(icons), 'frames', len(frames), 'sprites', len(sprites), 'asc', len(ascBg))
