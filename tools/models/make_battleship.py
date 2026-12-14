"""Builds a basic low-poly pre-dreadnought battleship as a glTF binary (.glb).

Reference model only (the game is 2D). Run:  python3 tools/models/make_battleship.py
Writes tools/models/battleship.glb. Units are metres; +Y is up, the bow points to +Z.
Needs only the Python standard library.
"""
import json, math, struct, os

MATERIALS = {   # name: (RGBA base colour as sRGB, roughness, metallic); converted to linear when written
    'hull_grey':  ([0.42, 0.45, 0.50, 1], 0.7, 0.3),
    'upper_grey': ([0.58, 0.61, 0.66, 1], 0.6, 0.3),
    'dark_grey':  ([0.25, 0.27, 0.30, 1], 0.6, 0.4),
    'hull_red':   ([0.62, 0.12, 0.10, 1], 0.8, 0.1),
    'deck_wood':  ([0.60, 0.42, 0.26, 1], 0.9, 0.0),
    'black':      ([0.06, 0.06, 0.07, 1], 0.8, 0.2),
    'funnel_band':([0.85, 0.42, 0.15, 1], 0.7, 0.1),
}
tris = {m: [] for m in MATERIALS}   # material -> list of triangles ((x,y,z),(x,y,z),(x,y,z))

def add_tri(m, a, b, c): tris[m].append((a, b, c))
def add_quad(m, a, b, c, d): add_tri(m, a, b, c); add_tri(m, a, c, d)

def rot_y(p, ang, about=(0, 0, 0)):
    x, y, z = p[0]-about[0], p[1], p[2]-about[2]
    c, s = math.cos(ang), math.sin(ang)
    return (about[0] + c*x + s*z, y, about[2] - s*x + c*z)

def box(m, cx, cy, cz, sx, sy, sz, yaw=0.0, about=None):
    hx, hy, hz = sx/2, sy/2, sz/2
    v = [(cx+dx*hx, cy+dy*hy, cz+dz*hz) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
    if yaw: v = [rot_y(p, yaw, about or (cx, cy, cz)) for p in v]
    i = lambda dx, dy, dz: v[(dx > 0)*4 + (dy > 0)*2 + (dz > 0)]
    faces = [  # outward, counter-clockwise
        (i(1,-1,-1), i(1,1,-1), i(1,1,1), i(1,-1,1)),
        (i(-1,-1,1), i(-1,1,1), i(-1,1,-1), i(-1,-1,-1)),
        (i(-1,1,-1), i(-1,1,1), i(1,1,1), i(1,1,-1)),
        (i(-1,-1,1), i(-1,-1,-1), i(1,-1,-1), i(1,-1,1)),
        (i(-1,-1,1), i(1,-1,1), i(1,1,1), i(-1,1,1)),
        (i(1,-1,-1), i(-1,-1,-1), i(-1,1,-1), i(1,1,-1)),
    ]
    for f in faces: add_quad(m, *f)

def cylinder(m, base, top, rx, rz, seg=16, rx_top=None, rz_top=None, cap_top=True, cap_bot=True, cap_m=None):
    """A (possibly tapered, elliptical) cylinder from point `base` to point `top`."""
    rx_top = rx if rx_top is None else rx_top
    rz_top = rz if rz_top is None else rz_top
    ax = [top[k]-base[k] for k in range(3)]
    L = math.sqrt(sum(a*a for a in ax)); ax = [a/L for a in ax]
    ref = (0, 1, 0) if abs(ax[1]) < 0.9 else (1, 0, 0)
    u = [ax[1]*ref[2]-ax[2]*ref[1], ax[2]*ref[0]-ax[0]*ref[2], ax[0]*ref[1]-ax[1]*ref[0]]
    n = math.sqrt(sum(a*a for a in u)); u = [a/n for a in u]
    w = [ax[1]*u[2]-ax[2]*u[1], ax[2]*u[0]-ax[0]*u[2], ax[0]*u[1]-ax[1]*u[0]]
    if abs(ax[1]) > 0.9: u, w = [1, 0, 0], [0, 0, 1]   # vertical: rx along X, rz along Z
    ring = lambda c, a, b: [tuple(c[k] + a*math.cos(t)*u[k] + b*math.sin(t)*w[k] for k in range(3))
                            for t in [2*math.pi*j/seg for j in range(seg)]]
    lo, hi = ring(base, rx, rz), ring(top, rx_top, rz_top)
    for j in range(seg):
        k = (j+1) % seg
        add_quad(m, lo[j], lo[k], hi[k], hi[j])
    cm = cap_m or m
    for j in range(seg):
        k = (j+1) % seg
        if cap_top: add_tri(cm, tuple(top), hi[j], hi[k])
        if cap_bot: add_tri(cm, tuple(base), lo[k], lo[j])

# ---------------------------------------------------------------- hull
L, BEAM, DECK, KEEL = 120.0, 22.0, 6.0, -8.0
def half_beam(z):              # z from -60 (stern) to +60 (bow)
    t = (z + L/2) / L          # 0 stern .. 1 bow
    if t > 0.62: return BEAM/2 * math.cos((t-0.62)/0.38 * math.pi/2) ** 0.9
    if t < 0.22: return BEAM/2 * (0.55 + 0.45*math.sin(t/0.22 * math.pi/2))
    return BEAM/2
def deck_h(z):                 # slight sheer: deck rises towards the bow
    t = (z + L/2) / L
    return DECK + 2.5*max(0, t-0.6)/0.4
# cross-section profile: (fraction of half-beam, height)  from deck edge down to the keel
def section(z):
    b, d = max(half_beam(z), 0.05), deck_h(z)
    return [(b, d), (b*0.99, 0.0), (b*0.93, -4.0), (b*0.6, -7.0), (b*0.15, KEEL)]
NZ = 48
zs = [-L/2 + L*i/NZ for i in range(NZ+1)]
secs = [section(z) for z in zs]
for i in range(NZ):
    z0, z1, s0, s1 = zs[i], zs[i+1], secs[i], secs[i+1]
    for j in range(len(s0)-1):
        m = 'hull_grey' if j == 0 else 'hull_red'
        for sgn in (1, -1):
            a = (sgn*s0[j][0], s0[j][1], z0); b = (sgn*s0[j+1][0], s0[j+1][1], z0)
            c = (sgn*s1[j+1][0], s1[j+1][1], z1); d = (sgn*s1[j][0], s1[j][1], z1)
            if sgn > 0: add_quad(m, a, d, c, b)
            else: add_quad(m, a, b, c, d)
    # keel strip and deck
    k0, k1 = s0[-1], s1[-1]
    add_quad('hull_red', (-k0[0], KEEL, z0), (k0[0], KEEL, z0), (k1[0], KEEL, z1), (-k1[0], KEEL, z1))
    e0, e1 = s0[0], s1[0]
    add_quad('deck_wood', (-e0[0], e0[1], z0), (-e1[0], e1[1], z1), (e1[0], e1[1], z1), (e0[0], e0[1], z0))
# transom (flat stern)
s = secs[0]
for j in range(len(s)-1):
    m = 'hull_grey' if j == 0 else 'hull_red'
    add_quad(m, (-s[j][0], s[j][1], -L/2), (-s[j+1][0], s[j+1][1], -L/2), (s[j+1][0], s[j+1][1], -L/2), (s[j][0], s[j][1], -L/2))
add_quad('hull_red', (-s[-1][0], KEEL, -L/2), (s[-1][0], KEEL, -L/2), (s[-1][0], KEEL, -L/2), (-s[-1][0], KEEL, -L/2))
# boot-topping stripe at the waterline
for i in range(NZ):
    for sgn in (1, -1):
        b0, b1 = half_beam(zs[i])*0.99+0.05, half_beam(zs[i+1])*0.99+0.05
        a, b_, c, d = (sgn*b0, -0.3, zs[i]), (sgn*b0, 0.5, zs[i]), (sgn*b1, 0.5, zs[i+1]), (sgn*b1, -0.3, zs[i+1])
        if sgn > 0: add_quad('black', a, b_, c, d)
        else: add_quad('black', a, d, c, b_)

# ---------------------------------------------------------------- upperworks
# armoured citadel / casemate deck amidships
box('upper_grey', 0, DECK+2.0, -2, 15.0, 4.0, 52)
box('deck_wood', 0, DECK+4.05, -2, 14.6, 0.1, 51.6)

def main_turret(z, facing):          # facing +1 = forward, -1 = aft
    y0 = deck_h(z)
    cylinder('dark_grey', (0, y0, z), (0, y0+2.2, z), 4.6, 4.6, seg=20)            # barbette
    box('upper_grey', 0, y0+3.6, z - facing*0.6, 8.4, 3.0, 8.0)                       # gunhouse
    box('upper_grey', 0, y0+3.4, z + facing*3.6, 7.6, 2.4, 1.2)                       # sloped face (simple)
    for dx in (-1.8, 1.8):
        cylinder('dark_grey', (dx, y0+3.4, z + facing*3.8), (dx, y0+3.5, z + facing*16.0), 0.55, 0.55, seg=10, rx_top=0.42, rz_top=0.42)
        cylinder('black', (dx, y0+3.5, z + facing*15.8), (dx, y0+3.5, z + facing*16.05), 0.45, 0.45, seg=10)
main_turret(36.0, 1)
main_turret(-38.0, -1)

def secondary(x, z, yaw):
    y0 = DECK+4.0
    cylinder('dark_grey', (x, y0, z), (x, y0+0.8, z), 1.8, 1.8, seg=12)
    box('upper_grey', x, y0+1.7, z, 3.0, 1.8, 3.4, yaw=yaw)
    dirx, dirz = math.sin(yaw), math.cos(yaw)
    cylinder('dark_grey', (x+dirx*1.6, y0+1.8, z+dirz*1.6), (x+dirx*7.5, y0+1.85, z+dirz*7.5), 0.3, 0.3, seg=8)
for z in (14.0, 0.0, -14.0):
    secondary(7.4, z, math.radians(90 - 20*(1 if z > 0 else (-1 if z < 0 else 0))))
    secondary(-7.4, z, math.radians(-90 + 20*(1 if z > 0 else (-1 if z < 0 else 0))))

# forward superstructure: stacked bridge decks, conning tower and tripod/pole mast
y = DECK+4.0
for k, (w, d, h) in enumerate([(12, 12, 3.0), (10, 9, 2.6), (8, 7, 2.4), (6, 5, 2.2)]):
    box('upper_grey', 0, y + h/2, 18.0 - k*0.4, w, h, d); y += h
    box('dark_grey', 0, y + 0.1, 18.0 - k*0.4, w + 1.2, 0.2, d + 1.0)          # bridge wings / platforms
box('dark_grey', 0, DECK+4.0+2.0, 24.5, 3.6, 4.0, 3.0)                        # conning tower
cylinder('dark_grey', (0, y, 17.0), (0, y+14, 17.0), 0.7, 0.7, seg=10, rx_top=0.4, rz_top=0.4)
box('dark_grey', 0, y+9.0, 17.0, 6.0, 0.25, 0.4)                               # yard
box('dark_grey', 0, y+11.0, 17.0, 2.6, 1.6, 2.6)                               # spotting top

# funnels
for z in (4.0, -6.0):
    base = DECK+4.0
    cylinder('upper_grey', (0, base, z), (0, base+10.0, z), 2.2, 3.0, seg=18, rx_top=2.13, rz_top=2.93, cap_top=False)
    cylinder('funnel_band', (0, base+10.0, z), (0, base+11.6, z), 2.13, 2.93, seg=18, rx_top=2.11, rz_top=2.91, cap_top=False, cap_bot=False)
    cylinder('upper_grey', (0, base+11.6, z), (0, base+13.0, z), 2.11, 2.91, seg=18, rx_top=2.1, rz_top=2.9, cap_top=False, cap_bot=False)
    cylinder('black', (0, base+13.0, z), (0, base+14.6, z), 2.1, 2.9, seg=18, cap_m='black')

# aft superstructure and mainmast
box('upper_grey', 0, DECK+4.0+1.5, -20.0, 9, 3.0, 8)
box('dark_grey', 0, DECK+4.0+3.1, -20.0, 10, 0.2, 9)
cylinder('dark_grey', (0, DECK+7.0, -21.0), (0, DECK+24.0, -21.0), 0.6, 0.6, seg=10, rx_top=0.35, rz_top=0.35)
box('dark_grey', 0, DECK+20.0, -21.0, 5.0, 0.25, 0.4)
# ship's boats on the citadel deck
for x in (-4.5, 4.5):
    for z in (-11.0, -14.5):
        box('hull_grey', x, DECK+4.6, z, 1.8, 1.0, 3.0)
# jack staff and ensign staff
cylinder('dark_grey', (0, deck_h(58), 58.5), (0, deck_h(58)+5, 58.5), 0.12, 0.12, seg=6)
cylinder('dark_grey', (0, DECK, -59.0), (0, DECK+6, -59.0), 0.12, 0.12, seg=6)

# ---------------------------------------------------------------- write .glb
def normal(a, b, c):
    u = [b[k]-a[k] for k in range(3)]; v = [c[k]-a[k] for k in range(3)]
    n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
    l = math.sqrt(sum(x*x for x in n)) or 1.0
    return [x/l for x in n]

buf = bytearray(); views = []; accessors = []; prims = []; mats = []
for mi, (name, (col, rough, metal)) in enumerate(MATERIALS.items()):
    lin = [round(c ** 2.2, 4) for c in col[:3]] + [col[3]]   # glTF colours are linear
    mats.append({'name': name, 'pbrMetallicRoughness': {'baseColorFactor': lin, 'roughnessFactor': rough, 'metallicFactor': metal},
                 'doubleSided': True})
    T = [t for t in tris[name] if normal(*t) != [0, 0, 0]]
    if not T: continue
    pos, nor = [], []
    for t in T:
        n = normal(*t)
        for p in t: pos.append(p); nor.append(n)
    for data, attr in ((pos, 'POSITION'), (nor, 'NORMAL')):
        off = len(buf)
        for p in data: buf += struct.pack('<3f', *p)
        views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(buf)-off, 'target': 34962})
        acc = {'bufferView': len(views)-1, 'componentType': 5126, 'count': len(data), 'type': 'VEC3'}
        if attr == 'POSITION':
            acc['min'] = [min(p[k] for p in data) for k in range(3)]
            acc['max'] = [max(p[k] for p in data) for k in range(3)]
        accessors.append(acc)
    prims.append({'attributes': {'POSITION': len(accessors)-2, 'NORMAL': len(accessors)-1}, 'material': mi})
gltf = {'asset': {'version': '2.0', 'generator': 'Cold Steel Squadron make_battleship.py'},
        'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'Battleship'}],
        'meshes': [{'name': 'Battleship', 'primitives': prims}], 'materials': mats,
        'buffers': [{'byteLength': len(buf)}], 'bufferViews': views, 'accessors': accessors}
js = json.dumps(gltf, separators=(',', ':')).encode()
js += b' ' * ((4 - len(js) % 4) % 4); buf += b'\0' * ((4 - len(buf) % 4) % 4)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'battleship.glb')
with open(out, 'wb') as f:
    f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(buf)))
    f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
    f.write(struct.pack('<II', len(buf), 0x004E4942)); f.write(buf)
print('wrote', out, sum(len(v) for v in tris.values()), 'triangles', os.path.getsize(out)//1024, 'KB')
