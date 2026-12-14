"""Draws tools/models/turret-arcs.pdf: a top-down plan of every ship class with the arc each turret can train through.

Run:  python3 tools/models/make_arc_sheet.py      (needs ReportLab, as the rulebook build does)
The plans are drawn straight from the same geometry make_ships.py builds, and the arcs are the ones it works out
(see README.md), so rebuild this sheet whenever the models change.
"""
import math, os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as pdfcanvas
import make_ships as M

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'turret-arcs.pdf')
PAGE_W, PAGE_H = letter
INK = colors.HexColor('#16202a'); DIM = colors.HexColor('#5b6873'); RULE = colors.HexColor('#c9d1d8')
SEA = colors.HexColor('#eef3f7')
MAIN_COLS = {'A': '#e8742a', 'B': '#c9a227', 'X': '#2a9d8f', 'Y': '#7b5ea7'}
SEC_COLS = ['#2f6fb0', '#3f9a4f', '#b8476a', '#8a6d3b']

def short(name):
    if name.endswith(' turret'): return name.split()[0]
    side, _, n = name.split()
    return ('P' if side == 'Port' else 'S') + n

def turret_colour(P):
    s = short(P['name'])
    if s in MAIN_COLS: return colors.HexColor(MAIN_COLS[s])
    return colors.HexColor(SEC_COLS[(int(s[1:]) - 1) % len(SEC_COLS)])

def build(cls):
    slug, name, fn = cls
    M.reset_ship(name); S = fn(); M.clear_arcs()
    turrets = [P for P in M.parts if P['extras'] and P['extras'].get('kind') in ('main', 'secondary')]
    tris = [(m, t) for P in M.parts for m, T in P['tris'].items() for t in T]
    return S, turrets, tris

# ---------------------------------------------------------------- drawing
def draw_plan(c, tris, cx, cy, sc):
    """Top-down plan: bow up, starboard to the right. Upward-facing triangles, lowest first."""
    faces = []
    for m, t in tris:
        n = M.normal(*t)
        if not n or n[1] <= 0.05: continue
        faces.append((max(p[1] for p in t), sum(p[1] for p in t)/3, m, t, n[1]))
    faces.sort(key=lambda f: (f[0], f[1]))
    for _, _, m, t, ny in faces:
        r, g, b = M.MATERIALS[m][0][:3]
        k = 0.78 + 0.22*ny
        col = colors.Color(min(1, r*k), min(1, g*k), min(1, b*k))
        c.setFillColor(col); c.setStrokeColor(col); c.setLineWidth(0.15)
        p = c.beginPath()
        for i, q in enumerate(t):
            X, Y = cx - q[0]*sc, cy + q[2]*sc
            p.moveTo(X, Y) if i == 0 else p.lineTo(X, Y)
        p.close(); c.drawPath(p, fill=1, stroke=1)

def page_xy(cx, cy, sc, x, z): return cx - x*sc, cy + z*sc
def dir_xy(bearing): return math.sin(math.radians(bearing)), math.cos(math.radians(bearing))

def draw_arcs(c, turrets, cx, cy, sc, radius, labels_out):
    """Sectors under the ship; returns the label jobs to draw on top of it."""
    jobs = []
    for P in turrets:
        e = P['extras']; a, b = e['arc']; col = turret_colour(P)
        X, Y = page_xy(cx, cy, sc, P['pivot'][0], P['pivot'][2])
        R = radius*sc
        c.saveState()
        c.setFillColor(col); c.setFillAlpha(0.16); c.setStrokeColor(col); c.setStrokeAlpha(0.9); c.setLineWidth(0.8)
        if e.get('allRound'):
            c.circle(X, Y, R, stroke=1, fill=1)
        else:
            c.wedge(X-R, Y-R, X+R, Y+R, 90 - b, b - a, stroke=0, fill=1)
            c.arc(X-R, Y-R, X+R, Y+R, 90 - b, b - a)
            for brg in (a, b):
                dx, dy = dir_xy(brg); c.line(X, Y, X + dx*R, Y + dy*R)
        # rest bearing, dashed
        c.setDash(2, 2); c.setLineWidth(0.5); dx, dy = dir_xy(e['restBearing'])
        c.line(X, Y, X + dx*R*0.92, Y + dy*R*0.92)
        c.restoreState()
        jobs.append((P, X, Y, R, col))
    return jobs

def draw_labels(c, jobs, name_label=True):
    for P, X, Y, R, col in jobs:
        e = P['extras']; a, b = e['arc']
        if not e.get('allRound'):    # the limits again, over the ship, so the blind spot behind it shows
            c.saveState(); c.setStrokeColor(col); c.setLineWidth(0.9)
            for brg in (a, b):
                dx, dy = dir_xy(brg); c.line(X, Y, X + dx*R, Y + dy*R)
            c.restoreState()
        c.setFillColor(col); c.setStrokeColor(colors.white); c.setLineWidth(0.6)
        c.circle(X, Y, 2.2, stroke=1, fill=1)
        if name_label:
            c.setFillColor(INK); c.setFont('Helvetica-Bold', 7.5)
            mid = e['restBearing']; dx, dy = dir_xy(mid)
            c.drawCentredString(X + dx*(R + 7), Y + dy*(R + 7) - 2.5, short(P['name']))
        if not e.get('allRound'):
            c.setFont('Helvetica-Bold', 7); c.setFillColor(DIM)
            gap = 360 - (b - a); nudge = max(0, 14 - gap/2)
            for brg, lab in ((a + nudge, a), (b - nudge, b)):
                dx, dy = dir_xy(brg)
                c.drawCentredString(X + dx*(R + 11), Y + dy*(R + 11) - 2.4, f"{lab % 360:.0f}°")

def compass(c, x, y):
    c.setStrokeColor(DIM); c.setFillColor(DIM); c.setLineWidth(0.6)
    c.line(x, y - 9, x, y + 9); c.line(x - 9, y, x + 9, y)
    c.setFont('Helvetica-Bold', 6.5)
    for t, dx, dy in (('Bow 0°', 0, 12), ('Stern 180°', 0, -17), ('Stbd 90°', 22, -2), ('Port 270°', -24, -2)):
        c.drawCentredString(x + dx, y + dy, t)

def scale_bar(c, x, y, sc):
    m = 20 if sc*20 < 90 else 10
    c.setStrokeColor(INK); c.setLineWidth(0.8); c.line(x, y, x + m*sc, y)
    for t in (0, m): c.line(x + t*sc, y - 2, x + t*sc, y + 2)
    c.setFont('Helvetica', 6.5); c.setFillColor(DIM); c.drawString(x + m*sc + 4, y - 2.2, f'{m} m')

def why(text):
    return {'would hit the ship': 'hits ship', 'would aim at the ship': 'aims at ship', None: 'clear'}[text]

def table(c, x, y, rows, widths):
    c.setFont('Helvetica-Bold', 7.5); c.setFillColor(INK)
    heads = ['Turret', 'Rest', 'Arc (from → to)', 'Total', 'To port', 'To starboard']
    xx = x
    for h, w in zip(heads, widths): c.drawString(xx, y, h); xx += w
    y -= 4; c.setStrokeColor(RULE); c.setLineWidth(0.6); c.line(x, y, x + sum(widths), y); y -= 10
    c.setFont('Helvetica', 7.5)
    for col, cells in rows:
        xx = x
        c.setFillColor(col); c.rect(x - 7, y - 0.5, 4, 6, stroke=0, fill=1); c.setFillColor(INK)
        for t, w in zip(cells, widths): c.drawString(xx, y, t); xx += w
        y -= 11
    return y

def rows_for(turrets):
    out = []
    for P in turrets:
        e = P['extras']; a, b = e['arc']; r = e['restBearing']; L = e['limits']
        if e.get('allRound'):
            cells = [P['name'], f'{r:03d}°', 'all round', '360°', '180° (clear)', '180° (clear)']
        else:
            cells = [P['name'], f'{r:03d}°', f'{a % 360:03.0f}° → {b % 360:03.0f}°', f'{b - a:.0f}°',
                     f"{r - a:.0f}° ({why(L['toPort'])})", f"{b - r:.0f}° ({why(L['toStarboard'])})"]
        out.append((turret_colour(P), cells))
    return out

# ---------------------------------------------------------------- pages
def header(c, title, sub):
    c.setFillColor(INK); c.setFont('Helvetica-Bold', 20); c.drawString(18*mm, PAGE_H - 22*mm, title)
    c.setFont('Helvetica', 9); c.setFillColor(DIM); c.drawString(18*mm, PAGE_H - 28*mm, sub)

def footer(c, n):
    c.setFont('Helvetica', 7); c.setFillColor(DIM)
    c.drawString(18*mm, 10*mm, 'Cold Steel Squadron · 3D reference models · turret arcs (generated by tools/models/make_arc_sheet.py)')
    c.drawRightString(PAGE_W - 18*mm, 10*mm, str(n))

def cover(c, data):
    header(c, 'Turret arcs', 'How far each turret on the 3D reference models can train, ship by ship.')
    y = PAGE_H - 42*mm
    c.setFont('Helvetica', 9.5); c.setFillColor(INK)
    lines = [
        'Each page shows a ship from above, bow up and starboard to the right, once for every turret: main turrets on',
        'the left, secondaries on the right. The shaded sector is the arc that turret can train through; the dashed line',
        'is its resting direction. Bearings are measured clockwise from the bow: 090° is starboard, 270° is port.',
        '',
        'How the arcs are set (guns level; raising the guns is not taken into account). Turning each way from rest:',
        '  • if the gunhouse or guns would physically hit part of the ship, the turret stops 5° before that point;',
        '  • otherwise it stops 5° before its line of fire would point at part of its own ship.',
        'Other turrets count as the whole circle their gunhouse sweeps as it turns. Flagstaffs are ignored, as ships',
        'struck them before action. "Hits ship" and "aims at ship" in the tables say which rule ended each side.',
    ]
    for t in lines: c.drawString(18*mm, y, t); y -= 13
    y -= 8
    c.setFont('Helvetica-Bold', 12); c.drawString(18*mm, y, 'Main turrets at a glance'); y -= 16
    widths = [34*mm, 24*mm, 28*mm, 28*mm, 28*mm, 28*mm]
    c.setFont('Helvetica-Bold', 8); x = 18*mm
    for h, w in zip(['Class', 'Length', 'A', 'B', 'X', 'Y'], widths): c.drawString(x, y, h); x += w
    y -= 4; c.setStrokeColor(RULE); c.line(18*mm, y, 18*mm + sum(widths), y); y -= 11
    c.setFont('Helvetica', 8)
    for (slug, name, _), (S, turrets, _) in zip(M.CLASSES, data):
        tot = {short(P['name']): P['extras'] for P in turrets if P['extras']['kind'] == 'main'}
        cells = [name, f"{S['length']} m"] + [
            ('—' if k not in tot else ('360°' if tot[k].get('allRound') else f"{tot[k]['arc'][1] - tot[k]['arc'][0]:.0f}°"))
            for k in 'ABXY']
        x = 18*mm
        for t, w in zip(cells, widths): c.drawString(x, y, t); x += w
        y -= 12
    y -= 6
    c.setFont('Helvetica', 8); c.setFillColor(DIM)
    c.drawString(18*mm, y, 'A and B are the forward turrets (B raised to fire over A); X and Y the aft ones (X raised). Figures are total traverse.')
    footer(c, 1)

def grid(c, x0, top, panel_w, panel_h, title, note, group, rfac, S, tris, label, empty=None):
    """A panel of small plans, one per turret, each showing only that turret's arc. Returns the scale used."""
    L, B = S['length'], S['beam']
    c.setFillColor(SEA); c.roundRect(x0 + 2, top - panel_h, panel_w - 4, panel_h, 6, stroke=0, fill=1)
    c.setFillColor(INK); c.setFont('Helvetica-Bold', 10); c.drawString(x0 + 10, top - 13, title)
    head = 18
    if note:
        c.setFont('Helvetica', 7.5); c.setFillColor(DIM); c.drawString(x0 + 10, top - 24, note); head = 28
    if not group:
        c.setFont('Helvetica', 9); c.setFillColor(DIM)
        c.drawCentredString(x0 + panel_w/2, top - panel_h/2, empty or '')
        return None
    cols = 1 if len(group) == 1 else 2
    rows = math.ceil(len(group) / cols)
    cw, ch = (panel_w - 12) / cols, (panel_h - head - 6) / rows
    r = rfac*L
    sc = min((ch - 30) / (L + 2*r*0.75), (cw - 10) / (2*r + 26), 3.0)
    for i, P in enumerate(group):
        gx = x0 + 6 + (i % cols)*cw + cw/2
        gtop = top - head - (i // cols)*ch
        c.setFillColor(INK); c.setFont('Helvetica-Bold', 8.5); c.drawCentredString(gx, gtop - 9, label(P))
        gcy = gtop - 14 - (ch - 14)/2
        jobs = draw_arcs(c, [P], gx, gcy, sc, r, None)
        draw_plan(c, tris, gx, gcy, sc); draw_labels(c, jobs, name_label=False)
    return sc

def ship_page(c, cls, S, turrets, tris, n):
    slug, name, _ = cls
    mains = [P for P in turrets if P['extras']['kind'] == 'main']
    secs = [P for P in turrets if P['extras']['kind'] == 'secondary']
    L, B = S['length'], S['beam']
    header(c, name, f"{L} m long, {B} m in the beam · {len(mains)} main turret{'s' if len(mains) != 1 else ''}, "
                    f"{len(secs) or 'no'} secondary turret{'s' if len(secs) != 1 else ''}")
    panel_w, panel_h = (PAGE_W - 36*mm) / 2, 140*mm
    top = PAGE_H - 36*mm
    ports = [P for P in secs if P['name'].startswith('Port')]
    if ports:
        sc_main = grid(c, 18*mm, top, panel_w, panel_h, 'Main turrets', None, mains, 0.42, S, tris, lambda P: P['name'])
        grid(c, 18*mm + panel_w, top, panel_w, panel_h, 'Secondary turrets',
             'Port side shown; each starboard turret mirrors its port twin.', ports, 0.34, S, tris,
             lambda P: f"{short(P['name'])} (and S{short(P['name'])[1:]})")
    else:
        sc_main = grid(c, 18*mm, top, 2*panel_w, panel_h, 'Main turrets', f'The {name.lower()} has no secondary turrets.',
                       mains, 0.42, S, tris, lambda P: P['name'])
    scale_bar(c, 18*mm + 12, top - panel_h + 12, sc_main)
    compass(c, PAGE_W - 18*mm - 34, top - panel_h - 18)
    y = top - panel_h - 12*mm
    table(c, 24*mm, y, rows_for(mains + secs), [40*mm, 16*mm, 30*mm, 16*mm, 32*mm, 32*mm])
    footer(c, n)

def main():
    data = [build(cls) for cls in M.CLASSES]
    c = pdfcanvas.Canvas(OUT, pagesize=letter)
    c.setTitle('Cold Steel Squadron: turret arcs'); c.setAuthor('Cold Steel Squadron')
    cover(c, data); c.showPage()
    for i, (cls, (S, turrets, tris)) in enumerate(zip(M.CLASSES, data)):
        ship_page(c, cls, S, turrets, tris, i + 2); c.showPage()
    c.save()
    print('wrote', OUT, os.path.getsize(OUT)//1024, 'KB')

if __name__ == '__main__':
    main()
