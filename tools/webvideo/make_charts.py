"""Redraw an episode's report charts in the video's dark palette (docs/video-web.md「每集的配方」step 3).

Report charts are drawn for a light page; pasted into the dark paper theme they glare. So charts are redrawn from the
report's own numbers into 1600x440 PNGs on the page colour. The player shows any figure named chart-*.png without the
white frame it puts around captured report screenshots.

  python3 tools/webvideo/make_charts.py episodes/<ep>     # reads video/charts.json, writes video/visuals/<file>

video/charts.json: {"charts": [{"file": "chart-x.png", "kind": "hbars|stacked|lines|table", "title": "...", "sub": "...", ...}]}
  hbars   : rows [[label, value, colour]], unit, fmt ("{:.2f}"), labelw (px), vmax
  stacked : parts [[label, value, colour]], total_label
  lines   : xs [...], series [[name, [values or null], colour]], points [[name, x_index, value, colour]]
  table   : rows [[claim, origin, ok (bool), note]]; optional 5th item [tag, colour] shows a coloured tag instead of ✓/✗
  hbars also takes negatives (bars grow left of a zero line), "log": true, and an optional 4th row item = the text shown
  lines   : also ymin, ymax, yticks, ysuf (tick suffix), vsuf / vfmt (end label), and a 4th series item = label dy (px)
  steps   : boxes [[kicker, head, line1, line2, colour]] left to right with arrows, optional note under them;
            "arrows": false for side-by-side options that are not a sequence (scenarios)
colour: "acc" (highlight), "red" (the point of the chart), "dim" (the rest), "blue", "green", or any CSS colour.
Every number must come from the report (or script.json); write the report section in "from" so a reviewer can check.
Needs Node + Playwright and fonts-noto-cjk.
"""
import json, os, subprocess, sys
W, H = 1600, 440
BG, FG, MUTED, GRID, ACC, RED, DIMBAR = '#111318', '#ece6da', '#8a8478', '#2a2d35', '#f2b36f', '#ff7a6b', '#4a4f5a'
FONT = "font-family:'Noto Sans CJK TC',sans-serif"
COL = {'acc': ACC, 'red': RED, 'dim': DIMBAR, 'blue': '#8fb7d9', 'acc2': '#e8c08a', 'acc3': '#d48a4a', 'green': '#7fd18b'}

def wrap(svg):
    return f'<!doctype html><meta charset=utf-8><style>html,body{{margin:0;background:{BG}}}</style><svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" style="{FONT}">{svg}</svg>'

def title(t, sub=''):
    s = f'<text x="0" y="44" fill="{FG}" font-size="40" font-weight="700">{t}</text>'
    if sub: s += f'<text x="0" y="84" fill="{MUTED}" font-size="26">{sub}</text>'
    return s

def textw(txt, size=34):
    return sum(size if ord(ch) > 0x2e80 else size * 0.58 for ch in txt)


def hbars(t, sub, rows, unit='', fmt='{:g}', labelw=330, top=120, vmax=None, log=False):
    """Horizontal bars. Negative values grow left from a zero line; log=True puts the values on a log10 axis."""
    import math
    f = (lambda v: math.log10(v)) if log else (lambda v: v)
    shown = [r[3] if len(r) > 3 else fmt.format(r[1]) + unit for r in rows]
    n = len(rows); pitch = min(70, (H - top - 10) / n)
    bh = min(56, pitch * 0.62) if n > 5 else min(56, (H - top - 10) / n - 14)
    gap = pitch - bh if n > 5 else (min(30, (H - top - 10 - n * bh) / max(1, n - 1)) if n > 1 else 0)
    fs = min(32, pitch * 0.72)
    y_start = top + (H - top - 10 - (n * bh + (n - 1) * gap)) / 2
    s = title(t, sub); x0 = labelw
    right = max(220, max(textw(x) for x, r in zip(shown, rows) if r[1] >= 0 or log) + 40) if any(r[1] >= 0 for r in rows) or log else 60
    aw = W - x0 - right
    lo = min(0, min(v for _, v, *_ in rows)) if not log else math.floor(min(f(v) for _, v, *_ in rows)) - 0.3
    hi = f(vmax) if vmax else max(0, max(f(v) for _, v, *_ in rows))
    if log:
        scale, zx = aw / (hi - lo), x0
    elif lo < 0:
        neg = max(textw(x) for x, r in zip(shown, rows) if r[1] < 0) + 40
        scale = (aw - neg) / (hi - lo); zx = x0 + neg + (-lo) * scale
        s += f'<line x1="{zx}" x2="{zx}" y1="{top-6}" y2="{H-10}" stroke="{MUTED}" stroke-width="2"/>'
    else:
        scale, zx = aw / hi, x0
    for i, row in enumerate(rows):
        lab, v, col = row[:3]; txt = shown[i]
        y = y_start + i * (bh + gap)
        tc = col if col != DIMBAR else FG
        s += f'<text x="{x0-24}" y="{y+bh/2+fs*0.36}" fill="{FG}" font-size="{fs}" text-anchor="end">{lab}</text>'
        if log:
            w = max(4, (f(v) - lo) * scale)
            s += f'<rect x="{x0}" y="{y}" width="{w}" height="{bh}" rx="6" fill="{col}"/>'
            s += f'<text x="{x0+w+18}" y="{y+bh/2+fs*0.4}" fill="{tc}" font-size="{fs+2}" font-weight="700">{txt}</text>'
        elif v >= 0:
            w = max(4, scale * v)
            s += f'<rect x="{zx}" y="{y}" width="{w}" height="{bh}" rx="6" fill="{col}"/>'
            s += f'<text x="{zx+w+18}" y="{y+bh/2+fs*0.4}" fill="{tc}" font-size="{fs+2}" font-weight="700">{txt}</text>'
        else:
            w = max(4, scale * -v)
            s += f'<rect x="{zx-w}" y="{y}" width="{w}" height="{bh}" rx="6" fill="{col}"/>'
            s += f'<text x="{zx-w-18}" y="{y+bh/2+fs*0.4}" fill="{tc}" font-size="{fs+2}" font-weight="700" text-anchor="end">{txt}</text>'
    return s

def stacked(t, sub, parts, total_label):
    s = title(t, sub); x0, y, h = 0, 170, 110; tot = sum(v for _, v, _ in parts); aw = W - 40
    x = x0
    for lab, v, col in parts:
        w = aw * v / tot
        s += f'<rect x="{x}" y="{y}" width="{w-4}" height="{h}" rx="6" fill="{col}"/>'
        if w > 150:
            s += f'<text x="{x+18}" y="{y+48}" fill="{BG}" font-size="30" font-weight="700">{lab}</text><text x="{x+18}" y="{y+88}" fill="{BG}" font-size="30">{v:,} 元</text>'
        x += w
    # small parts: one legend line under the bar, right-aligned
    small = [(lab, v, col) for lab, v, col in parts if aw * v / tot <= 150]
    lx = W - 40; ly = y + h + 60
    for lab, v, col in reversed(small):
        txt = f'{lab} {v:,}'
        s += f'<text x="{lx}" y="{ly}" fill="{col}" font-size="30" font-weight="700" text-anchor="end">{txt}</text>'
        lx -= 30 * len(txt) * 0.72 + 40
    s += f'<text x="{W-40}" y="{y-24}" fill="{ACC}" font-size="36" font-weight="700" text-anchor="end">{total_label}</text>'
    return s

def lines(t, sub, xs, series, extra_points, ymin=0, ymax=100, yticks=(0, 25, 50, 75, 100), ysuf='%', vsuf='%', vfmt='{}'):
    """Line chart. A series is [name, values (null = no data), colour, optional label dy in px]."""
    s = title(t, sub); x0, x1, y0, y1 = 120, W - 360, 120, H - 50
    X = lambda i: x0 + (x1 - x0) * i / (len(xs) - 1); Y = lambda v: y1 - (y1 - y0) * (v - ymin) / (ymax - ymin)
    for g in yticks:
        s += f'<line x1="{x0}" x2="{x1}" y1="{Y(g)}" y2="{Y(g)}" stroke="{GRID}"/><text x="{x0-16}" y="{Y(g)+9}" fill="{MUTED}" font-size="24" text-anchor="end">{g:,}{ysuf}</text>'
    for i, xl in enumerate(xs):
        s += f'<text x="{X(i)}" y="{y1+38}" fill="{MUTED}" font-size="26" text-anchor="middle">{xl}</text>'
    for ser in series:
        name, vals, col = ser[:3]
        pts = [(X(i), Y(v)) for i, v in enumerate(vals) if v is not None]
        last = [v for v in vals if v is not None][-1]
        s += f'<polyline points="{" ".join(f"{a},{b}" for a,b in pts)}" fill="none" stroke="{col}" stroke-width="5"/>'
        for a, b in pts: s += f'<circle cx="{a}" cy="{b}" r="9" fill="{col}"/>'
        dy = ser[3] if len(ser) > 3 else (-14 if last >= 45 else 22)
        a, b = pts[-1]; b += dy
        s += f'<text x="{a+24}" y="{b+10}" fill="{col}" font-size="30" font-weight="700">{vfmt.format(last)}{vsuf}  {name}</text>'
    for name, i, v, col in extra_points:
        a, b = X(i), Y(v); s += f'<circle cx="{a}" cy="{b}" r="9" fill="{col}"/><text x="{a+24}" y="{b+10}" fill="{col}" font-size="30" font-weight="700">{vfmt.format(v)}{vsuf}  {name}</text>'
    return s

def steps(t, sub, boxes, note='', arrows=True):
    """Boxes left to right with arrows: a protocol's rounds, or a scale's levels. box = [kicker, head, line1, line2, colour]."""
    s = title(t, sub); n = len(boxes); gap = 50; bw = (W - gap * (n - 1)) / n; y, h = 130, 250 if note else 290
    for i, (k, head, l1, l2, col) in enumerate(boxes):
        x = i * (bw + gap); col = COL.get(col, col)
        s += f'<rect x="{x}" y="{y}" width="{bw}" height="{h}" rx="12" fill="#1c1f26" stroke="{col}" stroke-width="3"/>'
        s += f'<text x="{x+24}" y="{y+44}" fill="{col}" font-size="24" font-weight="700">{k}</text>'
        s += f'<text x="{x+24}" y="{y+100}" fill="{FG}" font-size="38" font-weight="700">{head}</text>'
        s += f'<text x="{x+24}" y="{y+160}" fill="{MUTED}" font-size="27">{l1}</text>'
        s += f'<text x="{x+24}" y="{y+200}" fill="{MUTED}" font-size="27">{l2}</text>'
        if arrows and i < n - 1:
            ax = x + bw + 8; ay = y + h / 2
            s += f'<path d="M{ax},{ay} L{ax+gap-16},{ay}" stroke="{MUTED}" stroke-width="3"/><path d="M{ax+gap-16},{ay-9} L{ax+gap-4},{ay} L{ax+gap-16},{ay+9} z" fill="{MUTED}"/>'
    if note: s += f'<text x="0" y="{y+h+44}" fill="{ACC}" font-size="28">{note}</text>'
    return s

def table(t, sub, rows):
    s = title(t, sub); y = 130; rh = (H - y) / len(rows)
    for i, (a, b, ok, note, *tag) in enumerate(rows):
        yy = y + i * rh
        s += f'<text x="0" y="{yy+34}" fill="{FG}" font-size="28">{a}</text>'
        s += f'<text x="500" y="{yy+34}" fill="{MUTED}" font-size="28">→</text>'
        s += f'<text x="550" y="{yy+34}" fill="{FG}" font-size="28">{b}</text>'
        if tag:  # [text, colour]: a label in place of ✓/✗ (e.g. 門牌「內部」vs「外牆」)
            s += f'<text x="1080" y="{yy+34}" fill="{COL.get(tag[0][1], tag[0][1])}" font-size="28" font-weight="700">{tag[0][0]}</text>'
            s += f'<text x="1230" y="{yy+34}" fill="{MUTED}" font-size="28">{note}</text>'
        else:
            col = '#7fd18b' if ok else RED
            s += f'<text x="1080" y="{yy+34}" fill="{col}" font-size="28" font-weight="700">{"✓" if ok else "✗"} {note}</text>'
        if i < len(rows) - 1: s += f'<line x1="0" x2="{W}" y1="{yy+rh-6}" y2="{yy+rh-6}" stroke="{GRID}"/>'
    return s

c = lambda x: COL.get(x, x)


def draw(ch):
    k = ch['kind']
    if k == 'hbars':
        return hbars(ch['title'], ch.get('sub', ''), [[r[0], r[1], c(r[2])] + r[3:] for r in ch['rows']], unit=ch.get('unit', ''),
                     fmt=ch.get('fmt', '{:g}'), labelw=ch.get('labelw', 330), vmax=ch.get('vmax'), log=ch.get('log', False))
    if k == 'stacked':
        return stacked(ch['title'], ch.get('sub', ''), [(a, v, c(col)) for a, v, col in ch['parts']], ch['total_label'])
    if k == 'lines':
        return lines(ch['title'], ch.get('sub', ''), ch['xs'], [[r[0], r[1], c(r[2])] + r[3:] for r in ch['series']],
                     [(n, i, v, c(col)) for n, i, v, col in ch.get('points', [])],
                     **{k: (tuple(ch[k]) if k == 'yticks' else ch[k]) for k in ('ymin', 'ymax', 'yticks', 'ysuf', 'vsuf', 'vfmt') if k in ch})
    if k == 'steps':
        return steps(ch['title'], ch.get('sub', ''), ch['boxes'], ch.get('note', ''), ch.get('arrows', True))
    if k == 'table':
        return table(ch['title'], ch.get('sub', ''), ch['rows'])
    sys.exit(f'unknown chart kind {k}')


def main():
    ep_dir = os.path.abspath(sys.argv[1])
    vdir = os.path.join(ep_dir, 'video')
    spec = json.load(open(os.path.join(vdir, 'charts.json'), encoding='utf-8'))
    os.makedirs(os.path.join(vdir, 'visuals'), exist_ok=True)
    jobs = []
    for ch in spec['charts']:
        out = os.path.join(vdir, 'visuals', ch['file'])
        html = out[:-4] + '.html'
        open(html, 'w', encoding='utf-8').write(wrap(draw(ch)))
        jobs.append((html, out))
    js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
          "const p=await b.newPage({viewport:{width:%d,height:%d}});for(const [h,o] of %s){await p.goto('file://'+h);"
          "await p.screenshot({path:o});}await b.close();})()") % (W, H, json.dumps(jobs))
    try:
        subprocess.run(['node', '-e', js], check=True)
    finally:
        for h, _ in jobs:
            if os.path.exists(h): os.remove(h)
    for _, o in jobs: print(o)


if __name__ == '__main__':
    main()
