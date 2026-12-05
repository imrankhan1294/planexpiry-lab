"""Render a small, dependency-free SVG of held-out Brier skill."""
import sys
from pathlib import Path

from compare_calibration import read


def chart(files):
    bits = ['<svg xmlns="http://www.w3.org/2000/svg" width="740" height="480" '
            'viewBox="0 0 740 480" role="img" aria-labelledby="title desc">',
            '<title id="title">Calibration under a changing base rate</title>',
            '<desc id="desc">Brier improvement versus the calibration-period positive rate, '
            'by model, context, and calibration method. Positive is better.</desc>',
            '<rect width="740" height="480" rx="16" fill="#102030"/>',
            '<g font-family="system-ui,sans-serif" fill="#f8fafc">']
    def t(x, y, s, size=14, fill="#f8fafc"):
        bits.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}">{s}</text>')

    t(26, 37, "Did calibration beat the previous rate?", 23)
    t(26, 60, "Brier improvement on 3,188 unseen rows. Positive is better.", 14, "#bdd1df")
    for i, data in enumerate(map(read, map(Path, files))):
        rows = [r for r in data.values() if r["gap"] == 0]
        top = 102 + i * 177
        t(26, top, "Logistic regression" if rows[0]["model"] == "logistic" else "TabICLv2", 19)
        for j, name in enumerate(("Recent", "Seed 17", "Seed 23", "Seed 47", "Seed 89")):
            t(181 + 110*j, top + 23, name, 13, "#bdd1df")
        for k, (method, label) in enumerate(
                (("raw", "Raw"), ("prior_odds", "Prior odds"), ("fitted_intercept", "Fitted intercept"))):
            y = top + 31 + 34 * k
            t(26, y + 20, label)
            for j, r in enumerate(rows):
                gain = r["methods"][method]["brier_gain_vs_constant"]
                fill = "#176548" if gain > 0 else "#842f4c" if gain < 0 else "#40586b"
                x = 170 + 110*j
                bits.append(f'<rect x="{x}" y="{y}" width="100" height="28" rx="5" fill="{fill}"/>')
                t(x + 18, y + 20, f"{gain:+.3f}")
    t(26, 459, "Five training contexts, one final period. Repeated runs do not create new datasets.", 13, "#bdd1df")
    bits.append("</g></svg>")
    return "\n".join(bits)


if __name__ == "__main__":
    print(chart(sys.argv[1:]))
