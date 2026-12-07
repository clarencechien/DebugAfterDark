"""Video-version audio: shorter pauses + 10% faster (Clarence 12/7, docs/video-web.md「影片版的節奏」).

Viewers of the EP41 video said the narration sounded hesitant with odd breaks. The podcast keeps its
pace; the video version gets a tighter cut made from the finished episode mp3:

1. every pause longer than PAUSE_KEEP (silence under -40 dB) is shortened to
   PAUSE_KEEP + (d - PAUSE_KEEP) * PAUSE_SQUEEZE, at most PAUSE_MAX; the middle of the pause is
   removed with a 5 ms crossfade, so room tone (B12) stays continuous. Nothing is cut before the
   trimmed intro sting or inside the ident.
2. the whole file is sped up with ffmpeg atempo (pitch unchanged).

Every time make_video.py measured (subtitles, cards, chapters, segment boundaries) is mapped through
the same cut list, so nothing is re-timed by ASR. The result is a shadow episode folder that
build_timeline.py / render.js read like the original:

    python3 tools/webvideo/tighten.py episodes/<ep> /tmp/vb [--src dewhistled.mp3] [--tempo 1.1]
    python3 tools/webvideo/build_timeline.py /tmp/vb/<ep> -o /tmp/vb/tl.json
    node tools/webvideo/render.js /tmp/vb/tl.json out.mp4 --theme opening ...

Writes /tmp/vb/<ep>/<ep>.mp3, video/<ep>.srt, video/render_log.json (with a `tighten` block),
video/chapters.txt; visuals.json, visuals/ and episode.json are symlinked from the episode.
"""
import argparse, json, os, re, subprocess

import numpy as np

SR = 44100
PAUSE_KEEP, PAUSE_SQUEEZE, PAUSE_MAX = 0.3, 0.25, 0.45
SIL_DB, SIL_MIN = -40, 0.25
XF = int(0.005 * SR)


def read(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def sil_db(path):
    """-40 dB for a dry master; with B12 room tone + reverb (EP66 on) the floor is about -46 dB after loudnorm,
    so -40 misses most pauses (EP67: 37 vs 162 over 0.3 s). Use floor + 12 dB, never below -40 or above -30."""
    log = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', 'astats=metadata=0', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    m = re.search(r'Noise floor dB: (-?[\d.]+|-inf)', log)
    floor = float(m.group(1)) if m and m.group(1) != '-inf' else -120.0
    return min(-30.0, max(SIL_DB, round(floor + 12)))


def silences(path, db):
    log = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', f'silencedetect=n={db}dB:d={SIL_MIN}',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    st = [float(m) for m in re.findall(r'silence_start: (-?[\d.]+)', log)]
    en = [float(m) for m in re.findall(r'silence_end: ([\d.]+)', log)]
    return list(zip(st, en))


def new_len(d):
    return d if d <= PAUSE_KEEP else min(PAUSE_KEEP + (d - PAUSE_KEEP) * PAUSE_SQUEEZE, PAUSE_MAX)


def plan_cuts(sil, protect):
    cuts = []  # (a, b): remove [a, b) in source seconds
    for s, e in sil:
        d = e - s
        nd = new_len(d)
        if nd >= d - 0.01:
            continue
        a, b = s + nd / 2, s + nd / 2 + (d - nd)
        if any(a < p1 and b > p0 for p0, p1 in protect):
            continue
        cuts.append((a, b))
    return cuts


def apply_cuts(x, cuts):
    out, pos = [], 0
    for a, b in cuts:
        ia, ib = int(a * SR), int(b * SR)
        head = x[pos:ia]
        if out and len(head) > XF and len(out[-1]) > XF:
            ramp = np.linspace(0, 1, XF, dtype=np.float32)
            prev = out[-1]
            prev[-XF:] = prev[-XF:] * (1 - ramp) + head[:XF] * ramp
            head = head[XF:]
        out.append(head.copy())
        pos = ib
    out.append(x[pos:].copy())
    return np.concatenate(out)


class Map:
    """source mp3 seconds -> output mp3 seconds"""
    def __init__(self, cuts, tempo):
        self.cuts, self.tempo = cuts, tempo

    def __call__(self, t):
        removed = 0.0
        for a, b in self.cuts:
            if t >= b:
                removed += b - a + XF / SR  # the crossfade overlaps XF samples
            elif t > a:
                removed += t - a
            else:
                break
        return (t - removed) / self.tempo


def fmt_srt(t):
    ms = int(round(t * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def fmt_ch(t):
    s = int(t)
    return f'{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}' if s >= 3600 else f'{s // 60:02d}:{s % 60:02d}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ep_dir')
    ap.add_argument('out_root')
    ap.add_argument('--src', help='audio to use instead of episodes/<ep>/<ep>.mp3 (e.g. a dewhistled copy)')
    ap.add_argument('--tempo', type=float, default=1.1)
    a = ap.parse_args()
    ep_dir = os.path.abspath(a.ep_dir.rstrip('/'))
    ep = os.path.basename(ep_dir)
    vdir = os.path.join(ep_dir, 'video')
    log = json.load(open(os.path.join(vdir, 'render_log.json'), encoding='utf-8'))
    trim = log.get('trim_start_s', 3.6)
    src = a.src or os.path.join(ep_dir, f'{ep}.mp3')

    protect = [(0, trim + 0.05)] + [(b['start'], b['end']) for b in log['boundaries'] if b['id'] == 'ident']
    amb = os.path.join(ep_dir, 'qa', 'ambience.json')  # keyboard / cup sounds sit in pauses: leave those pauses whole
    if os.path.exists(amb):
        protect += [(e['at'] - 0.2, e['at'] + 1.2) for e in json.load(open(amb)).get('events', [])]
    x = read(src)
    db = sil_db(src)
    cuts = plan_cuts(silences(src, db), protect)
    y = apply_cuts(x, cuts)
    out_ep = os.path.join(os.path.abspath(a.out_root), ep)
    out_v = os.path.join(out_ep, 'video')
    os.makedirs(out_v, exist_ok=True)
    mp3 = os.path.join(out_ep, f'{ep}.mp3')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-',
                    '-af', f'atempo={a.tempo}', '-c:a', 'libmp3lame', '-b:a', '192k', mp3],
                   input=y.tobytes(), check=True)
    # map with the tempo measured from the decoded output, in case atempo is not exact
    m = Map(cuts, (len(y) / SR) / (len(read(mp3)) / SR))
    new_trim = round(m(trim), 3)

    def v(t):  # video time -> video time
        return round(m(t + trim) - new_trim, 3)

    # subtitles
    blocks = re.split(r'\n\s*\n', open(os.path.join(vdir, f'{ep}.srt'), encoding='utf-8').read().strip())
    srt = []
    for blk in blocks:
        lines = blk.strip().split('\n')
        if len(lines) >= 3 and '-->' in lines[1]:
            t0, t1 = [s.strip() for s in lines[1].split('-->')]
            sec = lambda s: (lambda h, mi, r: int(h) * 3600 + int(mi) * 60 + float(r.replace(',', '.')))(*s.split(':'))
            lines[1] = f'{fmt_srt(v(sec(t0)))} --> {fmt_srt(v(sec(t1)))}'
        srt.append('\n'.join(lines))
    open(os.path.join(out_v, f'{ep}.srt'), 'w', encoding='utf-8').write('\n\n'.join(srt) + '\n')

    # render_log: boundaries are mp3 times, cards/chapters video times
    log2 = json.loads(json.dumps(log))
    log2['trim_start_s'] = new_trim
    for b in log2['boundaries']:
        for k in ('start', 'fit', 'end'):
            if k in b:
                b[k] = round(m(b[k]), 3)
        if b.get('gap_silence'):
            b['gap_silence'] = [round(m(t), 3) for t in b['gap_silence']]
    for c in log2.get('cards', []):
        c['t'] = v(c['t'])
    for c in log2.get('chapters', []):
        c['t'] = v(c['t'])
    dur_in = len(x) / SR
    dur_out = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp3],
                                   capture_output=True, text=True).stdout)
    log2['tighten'] = {'tool': 'tools/webvideo/tighten.py', 'src': os.path.basename(src), 'tempo': a.tempo, 'tempo_measured': round(m.tempo, 5),
                       'pause_rule': f'>{PAUSE_KEEP}s -> {PAUSE_KEEP}+(d-{PAUSE_KEEP})*{PAUSE_SQUEEZE}, max {PAUSE_MAX}s',
                       'silence_db': db, 'cuts': len(cuts), 'removed_s': round(sum(b - a for a, b in cuts), 2),
                       'duration_in_s': round(dur_in, 2), 'duration_out_s': round(dur_out, 2),
                       'note': 'times in this file are mapped from the original render_log through the cut list'}
    json.dump(log2, open(os.path.join(out_v, 'render_log.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    # chapters.txt (YouTube description)
    ch = [f"{fmt_ch(c['t'])} {c['name']}" for c in log2.get('chapters', [])]
    open(os.path.join(out_v, 'chapters.txt'), 'w', encoding='utf-8').write('\n'.join(ch) + '\n')

    for name in ('visuals.json', 'visuals', 'charts.json'):
        s, d = os.path.join(vdir, name), os.path.join(out_v, name)
        if os.path.exists(s) and not os.path.lexists(d):
            os.symlink(s, d)
    for name in ('episode.json',):
        s, d = os.path.join(ep_dir, name), os.path.join(out_ep, name)
        if os.path.exists(s) and not os.path.lexists(d):
            os.symlink(s, d)
    print(json.dumps({'episode': ep, **log2['tighten'], 'trim_start_s': new_trim}, ensure_ascii=False))


if __name__ == '__main__':
    main()
