"""Builds basic low-poly 3D models of every Cold Steel Squadron ship class as glTF binaries (.glb).

Reference models only (the game is 2D). Run:  python3 tools/models/make_ships.py
Writes tools/models/<class>.glb, e.g. battleship.glb. Units are metres; +Y is up, the bow points to +Z
(so, as glTF has it, +X is the ship's port side). Lengths follow the game's hull lengths (about 4.8 m per
hull unit). Needs only the Python standard library.

Every turret is its own node, so it can be trained: see tools/models/README.md for the node names and the
extras each one carries (kind, rest bearing and the arc it can turn through without hitting anything).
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
# A ship is built as parts: the hull (part 0, everything fixed) plus one part per turret and one per turret's
# guns (a child of the turret, for elevation). Geometry is written in ship coordinates; each part is moved
# into its own frame (origin at its pivot, turned to bearing 0) when the file is written.
parts = []        # {name, parent, pivot, yaw, tris: {material: [triangles]}, extras}
stack = []        # the part being built is stack[-1]
obstacles = []    # (aabb min, aabb max, part index, owner): solid things a turning turret must clear
obstacle_owner = None

def begin_part(name, pivot, yaw=0.0, parent=None, extras=None):
    parts.append({'name': name, 'parent': stack[-1] if parent is None else parent, 'pivot': tuple(pivot),
                  'yaw': yaw, 'tris': {}, 'extras': extras})
    stack.append(len(parts) - 1)
def end_part(): stack.pop()

def reset_ship(name):
    parts.clear(); stack.clear(); obstacles.clear()
    parts.append({'name': name + ' hull', 'parent': None, 'pivot': (0, 0, 0), 'yaw': 0.0, 'tris': {}, 'extras': None})
    stack.append(0)

def register(pts, obs=True):
    if not obs: return
    lo = tuple(min(p[k] for p in pts) for k in range(3)); hi = tuple(max(p[k] for p in pts) for k in range(3))
    obstacles.append((lo, hi, stack[-1], obstacle_owner))

# ---------------------------------------------------------------- primitives
def add_tri(m, a, b, c): parts[stack[-1]]['tris'].setdefault(m, []).append((a, b, c))
def add_quad(m, a, b, c, d): add_tri(m, a, b, c); add_tri(m, a, c, d)

def rot_y(p, ang, about):
    x, y, z = p[0]-about[0], p[1], p[2]-about[2]
    c, s = math.cos(ang), math.sin(ang)
    return (about[0] + c*x + s*z, y, about[2] - s*x + c*z)

def box(m, cx, cy, cz, sx, sy, sz, yaw=0.0, obs=True):
    hx, hy, hz = sx/2, sy/2, sz/2
    v = [(cx+dx*hx, cy+dy*hy, cz+dz*hz) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
    if yaw: v = [rot_y(p, yaw, (cx, cy, cz)) for p in v]
    register(v, obs)
    i = lambda dx, dy, dz: v[(dx > 0)*4 + (dy > 0)*2 + (dz > 0)]
    for f in [(i(1,-1,-1), i(1,1,-1), i(1,1,1), i(1,-1,1)), (i(-1,-1,1), i(-1,1,1), i(-1,1,-1), i(-1,-1,-1)),
              (i(-1,1,-1), i(-1,1,1), i(1,1,1), i(1,1,-1)), (i(-1,-1,1), i(-1,-1,-1), i(1,-1,-1), i(1,-1,1)),
              (i(-1,-1,1), i(1,-1,1), i(1,1,1), i(-1,1,1)), (i(1,-1,-1), i(-1,-1,-1), i(-1,1,-1), i(1,1,-1))]:
        add_quad(m, *f)

def cylinder(m, base, top, rx, rz, seg=16, rx_top=None, rz_top=None, cap_top=True, cap_bot=True, cap_m=None, obs=True):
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
    register(lo + hi, obs)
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
    # (flagstaffs are struck before action, so turrets may fire over them: not obstacles)
    cylinder('dark_grey', (0, deck_h(zb-1.5), zb-1.5), (0, deck_h(zb-1.5)+L*0.04, zb-1.5), 0.12, 0.12, seg=6, obs=False)
    cylinder('dark_grey', (0, D, -L/2+1.0), (0, D+L*0.05, -L/2+1.0), 0.12, 0.12, seg=6, obs=False)
    return deck_h

def gun_turret(name, y0, z, facing, k, guns=2, raised=0.0, x=0.0):
    """Main turret. k scales it (1 = battleship main gun); raised lifts a superfiring turret.
    The barbette stays with the hull; the gunhouse is the turret part and the barrels its guns part."""
    global obstacle_owner
    yb = y0 + raised
    yaw = 0.0 if facing > 0 else math.pi
    obstacle_owner = name
    cylinder('dark_grey', (x, y0, z), (x, yb + 2.2*k, z), 4.6*k, 4.6*k, seg=20)            # barbette
    obstacle_owner = None
    begin_part(name, (x, yb + 2.2*k, z), yaw, parent=0,
               extras={'kind': 'main', 'guns': guns, 'restBearing': 0 if facing > 0 else 180})
    w = 8.4*k*(0.75 if guns == 1 else 1)
    cylinder('dark_grey', (x, yb + 2.0*k, z), (x, yb + 2.3*k, z), 4.0*k, 4.0*k, seg=20)   # turntable ring
    box('upper_grey', x, yb + 3.6*k, z - facing*0.6*k, w, 3.0*k, 8.0*k)
    box('upper_grey', x, yb + 3.4*k, z + facing*3.6*k, w*0.9, 2.4*k, 1.2*k)
    begin_part(name + ' guns', (x, yb + 3.45*k, z + facing*3.8*k), yaw, extras={'kind': 'guns'})
    offs = [0.0] if guns == 1 else [-1.8*k, 1.8*k]
    for dx in offs:
        cylinder('dark_grey', (x+dx, yb+3.4*k, z+facing*3.4*k), (x+dx, yb+3.5*k, z+facing*16.0*k), 0.55*k, 0.55*k, seg=10, rx_top=0.42*k, rz_top=0.42*k)
    end_part(); end_part()

def secondary(name, y0, x, z, yaw, k=1.0):
    global obstacle_owner
    obstacle_owner = name
    cylinder('dark_grey', (x, y0, z), (x, y0+0.8*k, z), 1.8*k, 1.8*k, seg=12)
    obstacle_owner = None
    begin_part(name, (x, y0+0.8*k, z), yaw, parent=0,
               extras={'kind': 'secondary', 'guns': 1, 'restBearing': round((-math.degrees(yaw)) % 360)})
    box('upper_grey', x, y0+1.7*k, z, 3.0*k, 1.8*k, 3.4*k, yaw=yaw)
    dx, dz = math.sin(yaw), math.cos(yaw)
    begin_part(name + ' gun', (x+dx*1.3*k, y0+1.8*k, z+dz*1.3*k), yaw, extras={'kind': 'guns'})
    cylinder('dark_grey', (x+dx*1.2*k, y0+1.8*k, z+dz*1.2*k), (x+dx*7.5*k, y0+1.85*k, z+dz*7.5*k), 0.3*k, 0.3*k, seg=8)
    end_part(); end_part()

def secondaries(y0, x, zs, k=1.0):
    """Pairs of secondary turrets, fore to aft; +X is port in glTF, so x > 0 is the port side."""
    for i, z in enumerate(zs, 1):
        ang = 20 if z > 0.5 else (-20 if z < -0.5 else 0)
        secondary(f'Port secondary {i}', y0, x, z, math.radians(90 - ang), k)
        secondary(f'Starboard secondary {i}', y0, -x, z, math.radians(-90 + ang), k)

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
    box('funnel_band', 0.0 + 0.9*k, y + h - 0.7*k, z, 1.4*k, 0.9*k, 0.06, obs=False)    # pennant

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
    gun_turret('A turret', dh(17), 17, 1, 0.45, guns=1)
    gun_turret('Y turret', dh(-19), -19, -1, 0.45, guns=1)
    top = bridge(y, 7, [(5, 5, 2.0), (3.6, 3.4, 1.6)], 1.0)
    funnel(y, -1, 9, 1.4, 1.8)
    mast(y, 4.5, 20, 0.6, yards=2); mast(y, -10, 16, 0.55, yards=2)
    boats(y, [-2.4, 2.4], [-5], 0.7)
    torpedo_tube(y, 0, -13, math.radians(90), n=2)
    return S

def destroyer():
    S = dict(length=77, beam=9.5, deck=4.0, draft=4.5, sheer=2.0); dh = hull(S); y = S['deck']
    gun_turret('A turret', dh(26), 26, 1, 0.55)
    gun_turret('Y turret', dh(-28), -28, -1, 0.55)
    top = bridge(y, 13, [(7, 7, 2.4), (5.6, 5, 2.0), (4, 3.6, 1.8)], 1.0)
    funnel(y, 2, 11, 1.8, 2.3)
    mast(top, 12.5, 14, 0.7, yards=2); mast(y, -14, 18, 0.6, yards=2)
    secondaries(y, 3.6, [6.0, -6.0], 0.55)
    boats(y, [-3.0, 3.0], [-1], 0.8)
    for z in (-9, -19): torpedo_tube(y, 0, z, math.radians(90 if z == -9 else -90), n=3)
    return S

def light_cruiser():
    S = dict(length=101, beam=13, deck=5.0, draft=5.5); dh = hull(S); y = S['deck']
    box('upper_grey', 0, y+1.5, -2, 9.5, 3.0, 40)
    yc = y + 3.0
    gun_turret('A turret', dh(34), 34, 1, 0.6)
    gun_turret('B turret', dh(24), 24, 1, 0.6, raised=3.0)
    gun_turret('Y turret', dh(-36), -36, -1, 0.6)
    gun_turret('X turret', dh(-26), -26, -1, 0.6, raised=3.0)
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
    gun_turret('A turret', dh(36), 36, 1, 0.65)
    gun_turret('Y turret', dh(-38), -38, -1, 0.65)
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
    gun_turret('A turret', dh(37), 37, 1, 0.8)
    gun_turret('B turret', dh(26), 26, 1, 0.8, raised=3.4)
    gun_turret('Y turret', dh(-38), -38, -1, 0.8)
    secondaries(yc, 6.4, [5.0, -14.0], 0.8)
    top = bridge(yc, 13, [(11, 10, 3.0), (9, 8, 2.6), (7, 6, 2.4), (5, 4, 2.2)], 1.0)
    box('dark_grey', 0, yc + 2.0, 19.5, 3.4, 4.0, 2.8)                     # conning tower
    for z in (1, -8): funnel(yc, z, 12, 2.2, 2.9)
    mast(top, 12, 13, 0.9); mast(yc, -19, 19, 0.7, yards=2)
    boats(yc, [-2.2, 2.2], [-13, -16.5], 0.9)            # inboard, clear of the aft secondaries
    return S

def battleship():
    S = dict(length=120, beam=22, deck=6.0, draft=8.0, sheer=2.5); dh = hull(S); y = S['deck']
    box('upper_grey', 0, y+2.0, -2, 15.0, 4.0, 52)
    box('deck_wood', 0, y+4.05, -2, 14.6, 0.1, 51.6, obs=False)
    yc = y + 4.0
    gun_turret('A turret', dh(36), 36, 1, 1.0)
    gun_turret('Y turret', dh(-38), -38, -1, 1.0)
    secondaries(yc, 7.4, [9.0, -2.0, -13.0], 1.0)
    top = bridge(yc, 18, [(12, 12, 3.0), (10, 9, 2.6), (8, 7, 2.4), (6, 5, 2.2)], 1.0)
    box('dark_grey', 0, yc + 2.0, 24.5, 3.6, 4.0, 3.0)                     # conning tower
    for z in (4, -6): funnel(yc, z, 14.6, 2.2, 3.0)
    mast(top, 17, 14, 1.0)
    box('upper_grey', 0, yc + 1.5, -20, 9, 3.0, 8); box('dark_grey', 0, yc + 3.1, -20, 10, 0.2, 9)
    mast(yc + 3.0, -21, 17, 0.85, top=False)
    boats(yc, [-3.2, 3.2], [-8.5, -12.0], 1.0)
    return S

CLASSES = [('frigate', 'Frigate', frigate), ('destroyer', 'Destroyer', destroyer),
           ('light-cruiser', 'Light Cruiser', light_cruiser), ('medium-cruiser', 'Medium Cruiser', medium_cruiser),
           ('heavy-cruiser', 'Heavy Cruiser', heavy_cruiser), ('battleship', 'Battleship', battleship)]

# ---------------------------------------------------------------- turret arcs
# Arcs are worked out with the guns level. Turning each way from rest, a turret stops:
#   - 5 degrees short of where its gunhouse or guns would physically hit part of the ship, if they would; or else
#   - 5 degrees short of where its line of fire (along each barrel) would point at part of its own ship.
# Other turrets count as the whole circle their gunhouse sweeps (they turn too); their guns are ignored.
ARC_STEP = 1       # degrees
ARC_MARGIN = 5     # degrees

def _turret_parts():
    return [i for i, P in enumerate(parts) if P['extras'] and P['extras'].get('kind') in ('main', 'secondary')]

def _edge_points(tri_lists):
    pts = set()
    for T in tri_lists:
        for a, b, c in T:
            for u, v in ((a, b), (b, c), (c, a)):
                n = max(1, int(math.dist(u, v) / 0.8))
                for t in range(n + 1):
                    pts.add(tuple(round(u[k] + (v[k]-u[k])*t/n, 2) for k in range(3)))
    return pts

def _ray_hits(o, d, lo, hi):
    """Level ray from o along horizontal direction d (dx, dz): does it pass through the box?"""
    if not (lo[1] < o[1] < hi[1]): return False
    t0, t1 = 0.0, 1e9
    for k, dk in ((0, d[0]), (2, d[1])):
        if abs(dk) < 1e-12:
            if not (lo[k] < o[k] < hi[k]): return False
        else:
            ta, tb = (lo[k]-o[k])/dk, (hi[k]-o[k])/dk
            t0, t1 = max(t0, min(ta, tb)), min(t1, max(ta, tb))
    return t0 < t1

def clear_arcs():
    tps = _turret_parts()
    kids = {i: [j for j, Q in enumerate(parts) if Q['parent'] == i] for i in tps}
    # solid things: fixed hull obstacles, plus each turret's gunhouse swept round its axis
    solid = [(lo, hi, part, owner) for lo, hi, part, owner in obstacles
             if part == 0 or not (parts[part]['extras'] or {}).get('kind') in ('main', 'secondary', 'guns')]
    for i in tps:
        P = parts[i]; px, py, pz = P['pivot']
        house = [q for T in P['tris'].values() for t in T for q in t]
        r = max(math.hypot(q[0]-px, q[2]-pz) for q in house)
        solid.append(((px-r, min(q[1] for q in house), pz-r), (px+r, max(q[1] for q in house), pz+r), i, P['name']))
    for i in tps:
        P = parts[i]; px, py, pz = P['pivot']; mine = {i, *kids[i]}
        pts = _edge_points([T for j in mine for T in parts[j]['tris'].values()])
        obs = [(lo, hi) for lo, hi, part, owner in solid if part not in mine and owner != P['name']]
        # barrels: start and direction of each line of fire at rest, from the guns part's barrel cylinders
        g = parts[kids[i][0]]
        yaw0 = P['yaw']; fwd = (math.sin(yaw0), math.cos(yaw0)); side = (math.cos(yaw0), -math.sin(yaw0))
        gpts = [q for T in g['tris'].values() for t in T for q in t]
        offs = sorted({round((q[0]-g['pivot'][0])*side[0] + (q[2]-g['pivot'][2])*side[1], 1) for q in gpts})
        lanes = [0.0] if P['extras']['guns'] == 1 else [offs[0] + (offs[-1]-offs[0])*f for f in (0.25, 0.75)]
        muzzle_y = g['pivot'][1]
        def hits(deg):
            for q in pts:
                rq = rot_y(q, math.radians(deg), (px, 0, pz))
                for lo, hi in obs:
                    if all(lo[k]+0.05 < rq[k] < hi[k]-0.05 for k in range(3)): return True
            return False
        def points_at(deg):
            yaw = yaw0 + math.radians(deg)
            d = (math.sin(yaw), math.cos(yaw)); sd = (math.cos(yaw), -math.sin(yaw))
            gx, gz = rot_y(g['pivot'], math.radians(deg), (px, 0, pz))[0::2]
            for lane in lanes:
                o = (gx + sd[0]*lane, muzzle_y, gz + sd[1]*lane)
                if any(_ray_hits(o, d, lo, hi) for lo, hi in obs): return True
            return False
        lim, why = {}, {}
        for sgn in (1, -1):                 # +yaw turns the turret to port, i.e. bearing goes down
            hit = aim = None
            for dd in range(ARC_STEP, 181, ARC_STEP):
                if aim is None and points_at(sgn*dd): aim = dd
                if hits(sgn*dd): hit = dd; break
            if hit is not None: lim[sgn], why[sgn] = max(0, hit - ARC_MARGIN), 'would hit the ship'
            elif aim is not None: lim[sgn], why[sgn] = max(0, aim - ARC_MARGIN), 'would aim at the ship'
            else: lim[sgn], why[sgn] = 180, None
        rest = P['extras']['restBearing']
        P['extras'].pop('allRound', None)
        if lim[1] == 180 and lim[-1] == 180:
            P['extras']['arc'] = [rest - 180, rest + 180]; P['extras']['allRound'] = True
        else:
            P['extras']['arc'] = [rest - lim[1], rest + lim[-1]]   # bearings, clockwise from the bow; may run past 0/360
        P['extras']['limits'] = {'toPort': why[1], 'toStarboard': why[-1]}

# ---------------------------------------------------------------- write .glb
def normal(a, b, c):
    u = [b[k]-a[k] for k in range(3)]; v = [c[k]-a[k] for k in range(3)]
    n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
    l = math.sqrt(sum(x*x for x in n))
    return [x/l for x in n] if l > 1e-9 else None

def quat_y(ang): return [0.0, round(math.sin(ang/2), 6), 0.0, round(math.cos(ang/2), 6)]

def write_glb(path, name):
    buf = bytearray(); views = []; accessors = []; meshes = []; nodes = []; mats = []; mat_index = {}
    for name_m, (col, rough, metal) in MATERIALS.items():
        lin = [round(c ** 2.2, 4) for c in col[:3]] + [col[3]]          # glTF colours are linear
        mat_index[name_m] = len(mats)
        mats.append({'name': name_m, 'doubleSided': True,
                     'pbrMetallicRoughness': {'baseColorFactor': lin, 'roughnessFactor': rough, 'metallicFactor': metal}})
    def to_local(P, q):
        # into the part's frame: origin at its pivot, turned back to bearing 0
        return rot_y((q[0]-P['pivot'][0], q[1]-P['pivot'][1], q[2]-P['pivot'][2]), -P['yaw'], (0, 0, 0))
    for P in parts:
        prims = []
        for name_m, T in P['tris'].items():
            T = [(t, n) for t in T for n in [normal(*t)] if n]
            if not T: continue
            pos = [to_local(P, p) for t, n in T for p in t]
            nor = [list(rot_y(n, -P['yaw'], (0, 0, 0))) for t, n in T for _ in t]
            for data, attr in ((pos, 'POSITION'), (nor, 'NORMAL')):
                off = len(buf)
                for q in data: buf += struct.pack('<3f', *q)
                views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(buf)-off, 'target': 34962})
                acc = {'bufferView': len(views)-1, 'componentType': 5126, 'count': len(data), 'type': 'VEC3'}
                if attr == 'POSITION':
                    acc['min'] = [min(q[k] for q in data) for k in range(3)]
                    acc['max'] = [max(q[k] for q in data) for k in range(3)]
                accessors.append(acc)
            prims.append({'attributes': {'POSITION': len(accessors)-2, 'NORMAL': len(accessors)-1}, 'material': mat_index[name_m]})
        node = {'name': P['name']}
        if prims:
            meshes.append({'name': P['name'], 'primitives': prims}); node['mesh'] = len(meshes) - 1
        if P['parent'] is not None:
            Q = parts[P['parent']]
            node['translation'] = [round(v, 5) for v in to_local(Q, P['pivot'])]
            if abs(P['yaw'] - Q['yaw']) > 1e-9: node['rotation'] = quat_y(P['yaw'] - Q['yaw'])
        if P['extras']: node['extras'] = P['extras']
        nodes.append(node)
    for i, P in enumerate(parts):
        kids = [j for j, Q in enumerate(parts) if Q['parent'] == i]
        if kids: nodes[i]['children'] = kids
    nodes.append({'name': name, 'children': [0]})          # the ship's root
    gltf = {'asset': {'version': '2.0', 'generator': 'Cold Steel Squadron make_ships.py'},
            'scene': 0, 'scenes': [{'nodes': [len(nodes)-1]}], 'nodes': nodes,
            'meshes': meshes, 'materials': mats,
            'buffers': [{'byteLength': len(buf)}], 'bufferViews': views, 'accessors': accessors}
    js = json.dumps(gltf, separators=(',', ':')).encode()
    js += b' ' * ((4 - len(js) % 4) % 4); buf += b'\0' * ((4 - len(buf) % 4) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(buf)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II', len(buf), 0x004E4942)); f.write(buf)

def fmt_arc(e):
    if e.get('allRound'): return 'all round'
    a, b = e['arc']
    return f"{a % 360:.0f}-{b % 360:.0f}"

if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    for slug, name, build in CLASSES:
        reset_ship(name)
        S = build()
        clear_arcs()
        out = os.path.join(here, slug + '.glb')
        write_glb(out, name)
        ntri = sum(len(T) for P in parts for T in P['tris'].values())
        turrets = [P for P in parts if P['extras'] and P['extras'].get('kind') in ('main', 'secondary')]
        print(f"{name:15s} {S['length']:4.0f} m x {S['beam']:4.1f} m  {ntri:5d} triangles  {os.path.getsize(out)//1024} KB  {len(turrets)} turrets")
        for P in turrets: print(f"    {P['name']:24s} rest {P['extras']['restBearing']:3d}  arc {fmt_arc(P['extras'])}")
