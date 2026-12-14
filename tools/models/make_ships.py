"""Builds basic low-poly 3D models of every Cold Steel Squadron ship class as glTF binaries (.glb).

Reference models only (the game is 2D). Run:  python3 tools/models/make_ships.py
Writes tools/models/<class>.glb, e.g. battleship.glb. Units are metres; +Y is up, the bow points to +Z.
Lengths follow the game's hull lengths (about 4.8 m per hull unit). Needs only the Python standard library.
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
    'gold':       ([0.85, 0.65, 0.25, 1], 0.4, 0.7),
}
tris = {}

# ---------------------------------------------------------------- primitives
def add_tri(m, a, b, c): tris[m].append((a, b, c))
def add_quad(m, a, b, c, d): add_tri(m, a, b, c); add_tri(m, a, c, d)

def rot_y(p, ang, about):
    x, y, z = p[0]-about[0], p[1], p[2]-about[2]
    c, s = math.cos(ang), math.sin(ang)
    return (about[0] + c*x + s*z, y, about[2] - s*x + c*z)

def box(m, cx, cy, cz, sx, sy, sz, yaw=0.0):
    hx, hy, hz = sx/2, sy/2, sz/2
    v = [(cx+dx*hx, cy+dy*hy, cz+dz*hz) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
    if yaw: v = [rot_y(p, yaw, (cx, cy, cz)) for p in v]
    i = lambda dx, dy, dz: v[(dx > 0)*4 + (dy > 0)*2 + (dz > 0)]
    for f in [(i(1,-1,-1), i(1,1,-1), i(1,1,1), i(1,-1,1)), (i(-1,-1,1), i(-1,1,1), i(-1,1,-1), i(-1,-1,-1)),
              (i(-1,1,-1), i(-1,1,1), i(1,1,1), i(1,1,-1)), (i(-1,-1,1), i(-1,-1,-1), i(1,-1,-1), i(1,-1,1)),
              (i(-1,-1,1), i(1,-1,1), i(1,1,1), i(-1,1,1)), (i(1,-1,-1), i(-1,-1,-1), i(-1,1,-1), i(1,1,-1))]:
        add_quad(m, *f)

def cylinder(m, base, top, rx, rz, seg=16, rx_top=None, rz_top=None, cap_top=True, cap_bot=True, cap_m=None):
    """A (possibly tapered, elliptical) cylinder from point `base` to point `top`."""
    rx_top = rx if rx_top is None else rx_top
    rz_top = rz if rz_top is None else rz_top
    ax = [top[k]-base[k] for k in range(3)]
    L = math.sqrt(sum(a*a for a in ax)); ax = [a/L for a in ax]
    if abs(ax[1]) > 0.9: u, w = [1, 0, 0], [0, 0, 1]        # vertical: rx along X, rz along Z
    else:
        ref = (0, 1, 0)
        u = [ax[1]*ref[2]-ax[2]*ref[1], ax[2]*ref[0]-ax[0]*ref[2], ax[0]*ref[1]-ax[1]*ref[0]]
        n = math.sqrt(sum(a*a for a in u)); u = [a/n for a in u]
        w = [ax[1]*u[2]-ax[2]*u[1], ax[2]*u[0]-ax[0]*u[2], ax[0]*u[1]-ax[1]*u[0]]
    ring = lambda c, a, b: [tuple(c[k] + a*math.cos(t)*u[k] + b*math.sin(t)*w[k] for k in range(3))
                            for t in [2*math.pi*j/seg for j in range(seg)]]
    lo, hi = ring(base, rx, rz), ring(top, rx_top, rz_top)
    cm = cap_m or m
    for j in range(seg):
        k = (j+1) % seg
        add_quad(m, lo[j], lo[k], hi[k], hi[j])
        if cap_top: add_tri(cm, tuple(top), hi[j], hi[k])
        if cap_bot: add_tri(cm, tuple(base), lo[k], lo[j])

# ---------------------------------------------------------------- ship parts
def hull(S):
    L, B, D = S['length'], S['beam'], S['deck']
    KEEL = -S['draft']
    def half_beam(z):
        t = (z + L/2) / L
        if t > 0.62: return B/2 * math.cos((t-0.62)/0.38 * math.pi/2) ** 0.9
        if t < 0.22: return B/2 * (0.55 + 0.45*math.sin(t/0.22 * math.pi/2))
        return B/2
    def deck_h(z):
        t = (z + L/2) / L
        return D + S.get('sheer', 2.5)*max(0, t-0.6)/0.4
    def section(z):
        b, d = max(half_beam(z), 0.05), deck_h(z)
        return [(b, d), (b*0.99, 0.0), (b*0.93, KEEL*0.5), (b*0.6, KEEL*0.87), (b*0.15, KEEL)]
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
        k0, k1 = s0[-1], s1[-1]
        add_quad('hull_red', (-k0[0], KEEL, z0), (k0[0], KEEL, z0), (k1[0], KEEL, z1), (-k1[0], KEEL, z1))
        e0, e1 = s0[0], s1[0]
        add_quad('deck_wood', (-e0[0], e0[1], z0), (-e1[0], e1[1], z1), (e1[0], e1[1], z1), (e0[0], e0[1], z0))
        for sgn in (1, -1):    # black boot-topping stripe at the waterline
            b0, b1 = half_beam(z0)*0.99+0.05, half_beam(z1)*0.99+0.05
            a, b_, c, d = (sgn*b0, -0.3, z0), (sgn*b0, 0.5, z0), (sgn*b1, 0.5, z1), (sgn*b1, -0.3, z1)
            if sgn > 0: add_quad('black', a, b_, c, d)
            else: add_quad('black', a, d, c, b_)
    s = secs[0]   # flat transom
    for j in range(len(s)-1):
        m = 'hull_grey' if j == 0 else 'hull_red'
        add_quad(m, (-s[j][0], s[j][1], -L/2), (-s[j+1][0], s[j+1][1], -L/2), (s[j+1][0], s[j+1][1], -L/2), (s[j][0], s[j][1], -L/2))
    # bow crest (the gold scroll on the art) and jack and ensign staffs
    zb = L/2 - 1.0
    box('gold', 0, deck_h(zb) - 0.8, zb, 0.6 + B*0.03, 1.0, 1.4)
    cylinder('dark_grey', (0, deck_h(zb-1.5), zb-1.5), (0, deck_h(zb-1.5)+L*0.04, zb-1.5), 0.12, 0.12, seg=6)
    cylinder('dark_grey', (0, D, -L/2+1.0), (0, D+L*0.05, -L/2+1.0), 0.12, 0.12, seg=6)
    return deck_h

def gun_turret(y0, z, facing, k, guns=2, raised=0.0, x=0.0):
    """Main turret. k scales it (1 = battleship main gun); raised lifts a superfiring turret."""
    yb = y0 + raised
    cylinder('dark_grey', (x, y0, z), (x, yb + 2.2*k, z), 4.6*k, 4.6*k, seg=20)            # barbette
    box('upper_grey', x, yb + 3.6*k, z - facing*0.6*k, 8.4*k*(0.75 if guns == 1 else 1), 3.0*k, 8.0*k)
    box('upper_grey', x, yb + 3.4*k, z + facing*3.6*k, 7.6*k*(0.75 if guns == 1 else 1), 2.4*k, 1.2*k)
    offs = [0.0] if guns == 1 else [-1.8*k, 1.8*k]
    for dx in offs:
        cylinder('dark_grey', (x+dx, yb+3.4*k, z+facing*3.8*k), (x+dx, yb+3.5*k, z+facing*16.0*k), 0.55*k, 0.55*k, seg=10, rx_top=0.42*k, rz_top=0.42*k)

def secondary(y0, x, z, yaw, k=1.0):
    cylinder('dark_grey', (x, y0, z), (x, y0+0.8*k, z), 1.8*k, 1.8*k, seg=12)
    box('upper_grey', x, y0+1.7*k, z, 3.0*k, 1.8*k, 3.4*k, yaw=yaw)
    dx, dz = math.sin(yaw), math.cos(yaw)
    cylinder('dark_grey', (x+dx*1.6*k, y0+1.8*k, z+dz*1.6*k), (x+dx*7.5*k, y0+1.85*k, z+dz*7.5*k), 0.3*k, 0.3*k, seg=8)

def secondaries(y0, x, zs, k=1.0):
    for z in zs:
        ang = 20 if z > 0.5 else (-20 if z < -0.5 else 0)
        secondary(y0, x, z, math.radians(90 - ang), k)
        secondary(y0, -x, z, math.radians(-90 + ang), k)

def bridge(y, z, levels, k=1.0):
    for i, (w, d, h) in enumerate(levels):
        box('upper_grey', 0, y + h*k/2, z - i*0.4*k, w*k, h*k, d*k); y += h*k
        box('dark_grey', 0, y + 0.1, z - i*0.4*k, (w + 1.2)*k, 0.2, (d + 1.0)*k)
    return y

def mast(y, z, h, k=1.0, top=True, yards=1):
    cylinder('dark_grey', (0, y, z), (0, y+h, z), 0.7*k, 0.7*k, seg=10, rx_top=0.35*k, rz_top=0.35*k)
    for i in range(yards):
        box('dark_grey', 0, y + h*(0.62 + 0.15*i), z, (6.0 - 1.5*i)*k, 0.25, 0.4)
    if top: box('dark_grey', 0, y + h*0.78, z, 2.6*k, 1.6*k, 2.6*k)
    box('funnel_band', 0.0 + 0.9*k, y + h - 0.7*k, z, 1.4*k, 0.9*k, 0.06)    # pennant

def funnel(y, z, h, rx, rz):
    cylinder('upper_grey', (0, y, z), (0, y+h*0.69, z), rx, rz, seg=18, rx_top=rx*0.97, rz_top=rz*0.97, cap_top=False)
    cylinder('funnel_band', (0, y+h*0.69, z), (0, y+h*0.80, z), rx*0.97, rz*0.97, seg=18, cap_top=False, cap_bot=False)
    cylinder('upper_grey', (0, y+h*0.80, z), (0, y+h*0.90, z), rx*0.97, rz*0.97, seg=18, cap_top=False, cap_bot=False)
    cylinder('black', (0, y+h*0.90, z), (0, y+h, z), rx*0.97, rz*0.97, seg=18)

def torpedo_tube(y, x, z, yaw, n=3):
    cylinder('dark_grey', (x, y, z), (x, y+0.6, z), 1.4, 1.4, seg=12)
    dx, dz = math.sin(yaw), math.cos(yaw)
    px, pz = math.cos(yaw), -math.sin(yaw)
    for i in range(n):
        o = (i - (n-1)/2) * 0.75
        cylinder('upper_grey', (x+px*o-dx*2.5, y+1.0, z+pz*o-dz*2.5), (x+px*o+dx*3.0, y+1.0, z+pz*o+dz*3.0), 0.32, 0.32, seg=8)

def boats(y, xs, zs, k=1.0):
    for x in xs:
        for z in zs: box('hull_grey', x, y + 0.5*k, z, 1.8*k, 1.0*k, 3.0*k)

# ---------------------------------------------------------------- the classes
def frigate():
    S = dict(length=53, beam=8, deck=3.4, draft=4, sheer=1.6); dh = hull(S); y = S['deck']
    gun_turret(dh(17), 17, 1, 0.45, guns=1)
    gun_turret(dh(-19), -19, -1, 0.45, guns=1)
    top = bridge(y, 7, [(5, 5, 2.0), (3.6, 3.4, 1.6)], 1.0)
    funnel(y, -1, 9, 1.4, 1.8)
    mast(y, 4.5, 20, 0.6, yards=2); mast(y, -10, 16, 0.55, yards=2)
    boats(y, [-2.4, 2.4], [-5], 0.7)
    torpedo_tube(y, 0, -13, math.radians(90), n=2)
    return S

def destroyer():
    S = dict(length=77, beam=9.5, deck=4.0, draft=4.5, sheer=2.0); dh = hull(S); y = S['deck']
    gun_turret(dh(26), 26, 1, 0.55)
    gun_turret(dh(-28), -28, -1, 0.55)
    top = bridge(y, 13, [(7, 7, 2.4), (5.6, 5, 2.0), (4, 3.6, 1.8)], 1.0)
    funnel(y, 2, 11, 1.8, 2.3)
    mast(top, 12.5, 14, 0.7, yards=2); mast(y, -14, 18, 0.6, yards=2)
    secondaries(y, 3.6, [6.0, -6.0], 0.55)
    boats(y, [-3.0, 3.0], [-4], 0.8)
    for z in (-9, -19): torpedo_tube(y, 0, z, math.radians(90 if z == -9 else -90), n=3)
    return S

def light_cruiser():
    S = dict(length=101, beam=13, deck=5.0, draft=5.5); dh = hull(S); y = S['deck']
    box('upper_grey', 0, y+1.5, -2, 9.5, 3.0, 40)
    yc = y + 3.0
    gun_turret(dh(34), 34, 1, 0.6)
    gun_turret(dh(24), 24, 1, 0.6, raised=3.0)
    gun_turret(dh(-36), -36, -1, 0.6)
    gun_turret(dh(-26), -26, -1, 0.6, raised=3.0)
    top = bridge(yc, 14, [(9, 8, 2.6), (7, 6, 2.2), (5, 4.5, 2.0), (3.6, 3.2, 1.8)], 1.0)
    for z in (3, -5): funnel(yc, z, 11, 1.8, 2.4)
    mast(top, 13.5, 13, 0.75); mast(yc, -14, 19, 0.65, yards=2)
    secondaries(yc, 5.2, [6.0, -10.0], 0.6)
    boats(yc, [-3.2, 3.2], [-15], 0.8)
    torpedo_tube(yc, 0, -10, math.radians(90), n=2)
    return S

def medium_cruiser():
    S = dict(length=101, beam=15, deck=4.6, draft=6.0, sheer=1.8); dh = hull(S); y = S['deck']
    box('upper_grey', 0, y+1.4, -1, 11, 2.8, 50)
    yc = y + 2.8
    gun_turret(dh(36), 36, 1, 0.65)
    gun_turret(dh(-38), -38, -1, 0.65)
    secondaries(yc, 6.0, [17.0, 9.0, -9.0, -17.0], 0.65)
    top = bridge(yc, 19, [(9, 6, 2.2), (7, 4.6, 2.0), (4, 3, 1.8)], 1.0)
    for z in (8, 0, -8): funnel(yc, z, 12, 1.7, 2.3)
    mast(top, 18.5, 18, 0.7, yards=2); mast(yc, -20, 22, 0.65, yards=2)
    boats(yc, [-3.6, 3.6], [-13, -16.5], 0.8)
    return S

def heavy_cruiser():
    S = dict(length=106, beam=18, deck=5.5, draft=7.0, sheer=2.2); dh = hull(S); y = S['deck']
    box('upper_grey', 0, y+1.8, -3, 13, 3.6, 44)
    yc = y + 3.6
    gun_turret(dh(37), 37, 1, 0.8)
    gun_turret(dh(26), 26, 1, 0.8, raised=3.4)
    gun_turret(dh(-38), -38, -1, 0.8)
    secondaries(yc, 6.4, [10.0, -14.0], 0.8)
    top = bridge(yc, 13, [(11, 10, 3.0), (9, 8, 2.6), (7, 6, 2.4), (5, 4, 2.2)], 1.0)
    box('dark_grey', 0, yc + 2.0, 19.5, 3.4, 4.0, 2.8)                     # conning tower
    for z in (1, -8): funnel(yc, z, 12, 2.2, 2.9)
    mast(top, 12, 13, 0.9); mast(yc, -19, 19, 0.7, yards=2)
    boats(yc, [-4.0, 4.0], [-13, -16.5], 0.9)
    return S

def battleship():
    S = dict(length=120, beam=22, deck=6.0, draft=8.0, sheer=2.5); dh = hull(S); y = S['deck']
    box('upper_grey', 0, y+2.0, -2, 15.0, 4.0, 52)
    box('deck_wood', 0, y+4.05, -2, 14.6, 0.1, 51.6)
    yc = y + 4.0
    gun_turret(dh(36), 36, 1, 1.0)
    gun_turret(dh(-38), -38, -1, 1.0)
    secondaries(yc, 7.4, [14.0, 0.0, -14.0], 1.0)
    top = bridge(yc, 18, [(12, 12, 3.0), (10, 9, 2.6), (8, 7, 2.4), (6, 5, 2.2)], 1.0)
    box('dark_grey', 0, yc + 2.0, 24.5, 3.6, 4.0, 3.0)                     # conning tower
    for z in (4, -6): funnel(yc, z, 14.6, 2.2, 3.0)
    mast(top, 17, 14, 1.0)
    box('upper_grey', 0, yc + 1.5, -20, 9, 3.0, 8); box('dark_grey', 0, yc + 3.1, -20, 10, 0.2, 9)
    mast(yc + 3.0, -21, 17, 0.85, top=False)
    boats(yc, [-4.5, 4.5], [-11, -14.5], 1.0)
    return S

CLASSES = [('frigate', 'Frigate', frigate), ('destroyer', 'Destroyer', destroyer),
           ('light-cruiser', 'Light Cruiser', light_cruiser), ('medium-cruiser', 'Medium Cruiser', medium_cruiser),
           ('heavy-cruiser', 'Heavy Cruiser', heavy_cruiser), ('battleship', 'Battleship', battleship)]

# ---------------------------------------------------------------- write .glb
def normal(a, b, c):
    u = [b[k]-a[k] for k in range(3)]; v = [c[k]-a[k] for k in range(3)]
    n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
    l = math.sqrt(sum(x*x for x in n))
    return [x/l for x in n] if l > 1e-9 else None

def write_glb(path, name):
    buf = bytearray(); views = []; accessors = []; prims = []; mats = []
    for name_m, (col, rough, metal) in MATERIALS.items():
        T = [(t, n) for t in tris[name_m] for n in [normal(*t)] if n]
        if not T: continue
        lin = [round(c ** 2.2, 4) for c in col[:3]] + [col[3]]          # glTF colours are linear
        mats.append({'name': name_m, 'doubleSided': True,
                     'pbrMetallicRoughness': {'baseColorFactor': lin, 'roughnessFactor': rough, 'metallicFactor': metal}})
        pos = [p for t, n in T for p in t]; nor = [n for t, n in T for _ in t]
        for data, attr in ((pos, 'POSITION'), (nor, 'NORMAL')):
            off = len(buf)
            for p in data: buf += struct.pack('<3f', *p)
            views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(buf)-off, 'target': 34962})
            acc = {'bufferView': len(views)-1, 'componentType': 5126, 'count': len(data), 'type': 'VEC3'}
            if attr == 'POSITION':
                acc['min'] = [min(p[k] for p in data) for k in range(3)]
                acc['max'] = [max(p[k] for p in data) for k in range(3)]
            accessors.append(acc)
        prims.append({'attributes': {'POSITION': len(accessors)-2, 'NORMAL': len(accessors)-1}, 'material': len(mats)-1})
    gltf = {'asset': {'version': '2.0', 'generator': 'Cold Steel Squadron make_ships.py'},
            'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': name}],
            'meshes': [{'name': name, 'primitives': prims}], 'materials': mats,
            'buffers': [{'byteLength': len(buf)}], 'bufferViews': views, 'accessors': accessors}
    js = json.dumps(gltf, separators=(',', ':')).encode()
    js += b' ' * ((4 - len(js) % 4) % 4); buf += b'\0' * ((4 - len(buf) % 4) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(buf)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II', len(buf), 0x004E4942)); f.write(buf)

if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    for slug, name, build in CLASSES:
        tris.clear(); tris.update({m: [] for m in MATERIALS})
        S = build()
        out = os.path.join(here, slug + '.glb')
        write_glb(out, name)
        print(f"{name:15s} {S['length']:4.0f} m x {S['beam']:4.1f} m  {sum(len(v) for v in tris.values()):5d} triangles  {os.path.getsize(out)//1024} KB")
