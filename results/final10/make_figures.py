"""Render self-contained SVG figures from Prompt 10 machine-readable tables."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "analysis.json").read_text())
CLASS = json.loads((ROOT / "classifier-summary.json").read_text())
ARMS = ("standard", "witness", "local", "dual")
COLORS = ("#235789", "#2a9d8f", "#e9a23b", "#8a5fbf")


def save(name, title, subtitle, labels, values, ylabel, ceiling):
    width, height = 860, 450
    left, top, plot_h = 100, 110, 260
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" fill="#fff"/>',
           f'<text x="{left}" y="38" font-family="Arial" font-size="23" font-weight="bold">{title}</text>',
           f'<text x="{left}" y="63" font-family="Arial" font-size="14" fill="#555">{subtitle}</text>',
           f'<text x="18" y="{top+plot_h//2}" transform="rotate(-90 18 {top+plot_h//2})" font-family="Arial" font-size="14">{ylabel}</text>']
    for tick in range(5):
        y = top+plot_h-tick*plot_h/4
        out += [f'<line x1="{left}" y1="{y}" x2="810" y2="{y}" stroke="#ddd"/>',
                f'<text x="{left-10}" y="{y+5}" text-anchor="end" font-family="Arial" font-size="12">{ceiling*tick/4:.1f}</text>']
    bar_w = 110
    gap = 60
    for i, (label, value) in enumerate(zip(labels, values)):
        x = left+35+i*(bar_w+gap)
        h = value/ceiling*plot_h
        out += [f'<rect x="{x}" y="{top+plot_h-h}" width="{bar_w}" height="{h}" fill="{COLORS[i]}"/>',
                f'<text x="{x+bar_w/2}" y="{top+plot_h-h-8}" text-anchor="middle" font-family="Arial" font-size="14">{value:.3f}</text>',
                f'<text x="{x+bar_w/2}" y="{top+plot_h+26}" text-anchor="middle" font-family="Arial" font-size="14">{label}</text>']
    out.append('</svg>')
    (ROOT / name).write_text('\n'.join(out), encoding='utf8')


def metric(case, metric):
    return [next(x['mean'] for x in DATA['groups'] if x['case'] == case
                 and x['arm'] == arm and x['metric'] == metric) for arm in ARMS]


if __name__ == '__main__':
    save('figure-live-leader-handovers.svg', 'Live-leader handovers under isolation',
         '30 independent simulation seeds; one leader isolation per seed', ARMS,
         metric('isolation', 'handovers'), 'Mean completed handovers per trial', 1.2)
    save('figure-crash-recovery.svg', 'Leader successor after crash',
         '30 independent simulation seeds; conditional on observed successor', ARMS,
         metric('crash', 'leader_successor_ms'), 'Mean fault-to-successor (virtual ms)', 300)
    save('figure-classifier-f1.svg', 'Held-out failure discrimination',
         'One independent synthetic cohort; support link=150, crash=45, healthy/slow=244',
         ('Majority', 'Local', 'Dual'), [x['macro_f1'] for x in CLASS], 'Macro-F1', .6)
