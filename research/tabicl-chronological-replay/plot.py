"""Render a dependency-free chart of recent-minus-uniform AP."""
import statistics as stats
import sys

from summarize import BOUNDARIES, MODELS, SEEDS, load

rows=load(sys.argv[1:])
mid=485
deltas={}
for b in BOUNDARIES:
    for m in MODELS:
        a,*u=[rows[m,b,0,s]["average_precision"] for s in SEEDS]
        deltas[b,m]=100*(a-stats.mean(u))
limit=max(1,max(abs(z) for z in deltas.values()))
out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 950 385" role="img" aria-labelledby="title desc">',
    '<title id="title">Does the newest labeled context improve ranking?</title>',
    '<desc id="desc">Each bar compares the recent context against the mean of four uniform draws on the same held-out block. Exact results are in the companion table.</desc>',
    '<rect width="950" height="385" rx="14" fill="#f7f8fa"/>',
    '<g font-family="sans-serif" fill="#172436">',
    '<text x="35" y="43" font-size="28" font-weight="700">Does the newest labeled context improve ranking?</text>',
    '<text x="35" y="72" font-size="17">Average precision: recent minus uniform, percentage points. No gap.</text>',
    f'<line x1="{mid}" y1="108" x2="{mid}" y2="316" stroke="#83919f"/>',
    '<text x="225" y="103" text-anchor="middle" font-size="14">Uniform ahead</text>',
    '<text x="745" y="103" text-anchor="middle" font-size="14">Recent ahead</text>']
for idx,b in enumerate(BOUNDARIES):
    y=133+idx*65
    out.append(f'<text x="35" y="{y+18}" font-size="16">Block {idx+1}</text>')
    for off,m,c in ((0,"logistic","#2e72a8"),(1,"tabicl","#a25524")):
        v=deltas[b,m]
        px=round(315*abs(v)/limit)
        x=mid-px if v<0 else mid
        yy=y+off*22
        lx=x-10 if v<0 else x+px+10
        anchor="end" if v<0 else "start"
        out.append(f'<rect x="{x}" y="{yy}" width="{max(1,px)}" height="15" rx="3" fill="{c}"/>')
        out.append(f'<text x="{lx}" y="{yy+12}" font-size="14" text-anchor="{anchor}">{v:+.2f}</text>')
out.extend(['<circle cx="40" cy="350" r="6" fill="#2e72a8"/><text x="53" y="355" font-size="15">Logistic regression</text>',
    '<circle cx="235" cy="350" r="6" fill="#a25524"/><text x="249" y="355" font-size="15">TabICLv2</text>',
    '</g></svg>'])
print("\n".join(out))
