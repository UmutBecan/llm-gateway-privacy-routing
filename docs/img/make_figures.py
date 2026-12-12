"""Regenerates the README figures from measured data. Standard library only.

    python docs/img/make_figures.py

- canary-before-after-{light,dark}.svg: the 7 canary cases from docs/failure-log.md
- classifier-eval-{light,dark}.svg: per-category accuracy with Wilson 95% intervals,
  computed live by running eval/classifier_eval.py's logic on the synthetic corpus
- social-preview.svg: 1280x640 card for the repository's social preview

Palette: validated with the dataviz six-check validator (light #257de0/#ec4647 on
#ffffff, dark #338ced/#dc3c3d on #191919; all checks pass).
"""
from __future__ import annotations

import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "eval"))
from privacy_gateway import Classifier, Policy  # noqa: E402
from privacy_gateway.synthetic import labelled_corpus  # noqa: E402
from classifier_eval import wilson  # noqa: E402

THEMES = {
    "light": dict(surface="#ffffff", ink="#191919", ink2="#666666", grid="#e7e7e7", axis="#c2c2c2",
                  series="#257de0", critical="#dc3c3d"),
    "dark": dict(surface="#191919", ink="#efefef", ink2="#9c9c9c", grid="#303030", axis="#474747",
                 series="#338ced", critical="#dc3c3d"),
}
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg(w, h, t, body, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-labelledby="t d" font-family="{FONT}">'
            f'<title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>'
            f'<rect width="{w}" height="{h}" fill="{t["surface"]}"/>{body}</svg>\n')


def rbar(x, y, w, h, fill, round_right=True):
    """Bar anchored on the left, 4px rounded data end on the right."""
    if w <= 0:
        return ""
    r = min(4, w / 2, h / 2) if round_right else 0
    return (f'<path d="M{x},{y} H{x + w - r} Q{x + w},{y} {x + w},{y + r} V{y + h - r} '
            f'Q{x + w},{y + h} {x + w - r},{y + h} H{x} Z" fill="{fill}"/>')


# ---- figure 1: canary cases before and after the fix --------------------------------
CANARY = [("Before the fix", 3, 4), ("After the fix", 7, 0)]  # (label, kept local, reached cloud)


def canary(theme: str) -> str:
    t = THEMES[theme]
    W, H, L, R, top, bh, gap = 760, 236, 150, 40, 70, 34, 26
    pw = W - L - R
    unit = pw / 7
    b = [f'<text x="24" y="30" font-size="17" font-weight="600" fill="{t["ink"]}">'
         f'Canary test: 7 sensitive cases with the local model unavailable</text>',
         f'<text x="24" y="52" font-size="13" fill="{t["ink2"]}">Each case counts once. '
         f'Kept local = refused or answered locally; reached cloud = data left the network.</text>']
    for i in range(8):
        x = L + i * unit
        b.append(f'<line x1="{x:.1f}" y1="{top - 6}" x2="{x:.1f}" y2="{top + 2 * bh + gap + 6}" '
                 f'stroke="{t["grid"] if i else t["axis"]}" stroke-width="1"/>')
        b.append(f'<text x="{x:.1f}" y="{top + 2 * bh + gap + 24}" font-size="12" text-anchor="middle" '
                 f'fill="{t["ink2"]}">{i}</text>')
    for row, (label, kept, leaked) in enumerate(CANARY):
        y = top + row * (bh + gap)
        b.append(f'<text x="{L - 12}" y="{y + bh / 2 + 5}" font-size="14" text-anchor="end" '
                 f'fill="{t["ink"]}">{label}</text>')
        wk, wl = kept * unit, leaked * unit
        if kept:
            b.append(rbar(L, y, wk - (2 if leaked else 0), bh, t["series"], round_right=not leaked))
            b.append(f'<text x="{L + 10}" y="{y + bh / 2 + 5}" font-size="13" font-weight="600" '
                     f'fill="#ffffff">{kept} kept local</text>')
        if leaked:
            b.append(rbar(L + wk, y, wl, bh, t["critical"]))
            b.append(f'<text x="{L + wk + 10}" y="{y + bh / 2 + 5}" font-size="13" font-weight="600" '
                     f'fill="#ffffff">✕ {leaked} reached cloud</text>')
    b.append(f'<text x="{L + pw / 2}" y="{H - 8}" font-size="12" text-anchor="middle" '
             f'fill="{t["ink2"]}">cases (of 7)</text>')
    return svg(W, H, t, "".join(b), "Canary test before and after the fail-closed fix",
               "Before the fix 3 of 7 sensitive cases stayed local and 4 reached a cloud provider. "
               "After the fix all 7 stayed local and none reached the cloud.")


# ---- figure 2: classifier accuracy per category with Wilson intervals ---------------
def eval_rows():
    clf = Classifier(Policy.from_file(os.path.join(ROOT, "examples", "policy.json")).keywords)
    per = defaultdict(lambda: [0, 0])
    for seed in range(1, 6):
        for text, sensitive, cat in labelled_corpus(n_per_template=20, seed=seed):
            per[cat][1] += 1
            per[cat][0] += int(clf.classify(text).sensitive == sensitive)
    names = {"benign": "benign text", "near_miss": "near misses (bad checksum)", "national_id": "national ID",
             "payment_card": "payment card", "credential": "credential"}
    rows = []
    for cat, (k, n) in per.items():
        lo, hi = wilson(k, n)
        rows.append((names.get(cat, cat), k, n, lo, hi))
    return sorted(rows, key=lambda r: (-r[3], r[0]))


def classifier(theme: str) -> str:
    t = THEMES[theme]
    rows = eval_rows()
    W, L, R, top, rh = 800, 230, 170, 74, 30
    H = top + len(rows) * rh + 54
    x0, x1 = 0.70, 1.00
    sx = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    b = [f'<text x="24" y="30" font-size="17" font-weight="600" fill="{t["ink"]}">'
         f'Classifier accuracy per category, synthetic corpus (5 seeds)</text>',
         f'<text x="24" y="52" font-size="13" fill="{t["ink2"]}">Dot = share classified correctly; '
         f'line = Wilson 95% interval. A regression guard, not real-world recall.</text>']
    for v in (0.70, 0.80, 0.90, 1.00):
        x = sx(v)
        b.append(f'<line x1="{x:.1f}" y1="{top - 8}" x2="{x:.1f}" y2="{top + len(rows) * rh}" '
                 f'stroke="{t["grid"]}" stroke-width="1"/>')
        b.append(f'<text x="{x:.1f}" y="{top + len(rows) * rh + 18}" font-size="12" text-anchor="middle" '
                 f'fill="{t["ink2"]}">{v:.2f}</text>')
    for i, (name, k, n, lo, hi) in enumerate(rows):
        y = top + i * rh + rh / 2
        b.append(f'<text x="{L - 14}" y="{y + 5}" font-size="13" text-anchor="end" fill="{t["ink"]}">{esc(name)}</text>')
        b.append(f'<line x1="{sx(lo):.1f}" y1="{y}" x2="{sx(hi):.1f}" y2="{y}" stroke="{t["series"]}" '
                 f'stroke-width="2" stroke-linecap="round"/>')
        b.append(f'<circle cx="{sx(k / n):.1f}" cy="{y}" r="5" fill="{t["series"]}" stroke="{t["surface"]}" stroke-width="2"/>')
        b.append(f'<text x="{W - R + 14}" y="{y + 5}" font-size="12" fill="{t["ink2"]}">{k}/{n}  '
                 f'[{lo:.3f}, {hi:.3f}]</text>')
    b.append(f'<text x="{(L + W - R) / 2}" y="{H - 8}" font-size="12" text-anchor="middle" '
             f'fill="{t["ink2"]}">share correct</text>')
    return svg(W, H, t, "".join(b), "Classifier accuracy per category with Wilson intervals",
               "; ".join(f"{r[0]} {r[1]}/{r[2]}, interval {r[3]:.3f} to {r[4]:.3f}" for r in rows))


# ---- social preview -------------------------------------------------------------
def social() -> str:
    t = THEMES["light"]
    b = [f'<text x="80" y="170" font-size="64" font-weight="700" fill="{t["ink"]}">llm-gateway-privacy-routing</text>',
         f'<text x="80" y="240" font-size="34" fill="{t["ink2"]}">Sensitive input stays on your own model.</text>',
         f'<text x="80" y="288" font-size="34" fill="{t["ink2"]}">If it can\'t, the request is refused, not leaked.</text>']
    # mini flow: request -> classifier -> local / cloud
    y = 420
    def box(x, w, label, stroke):
        return (f'<rect x="{x}" y="{y - 40}" width="{w}" height="80" rx="10" fill="{t["surface"]}" '
                f'stroke="{stroke}" stroke-width="3"/><text x="{x + w / 2}" y="{y + 10}" font-size="28" '
                f'text-anchor="middle" fill="{t["ink"]}">{label}</text>')
    b.append(box(80, 220, "request", t["axis"]))
    b.append(box(380, 260, "classifier", t["axis"]))
    b.append(box(720, 230, "local model", t["series"]))
    b.append(f'<line x1="300" y1="{y}" x2="372" y2="{y}" stroke="{t["axis"]}" stroke-width="3"/>')
    b.append(f'<line x1="640" y1="{y}" x2="712" y2="{y}" stroke="{t["series"]}" stroke-width="3"/>')
    b.append(f'<text x="676" y="{y - 56}" font-size="20" text-anchor="middle" fill="{t["ink2"]}">sensitive</text>')
    b.append(f'<text x="990" y="{y - 6}" font-size="26" fill="{t["critical"]}">✕ cloud</text>')
    b.append(f'<text x="990" y="{y + 26}" font-size="20" fill="{t["ink2"]}">never, not even</text>')
    b.append(f'<text x="990" y="{y + 52}" font-size="20" fill="{t["ink2"]}">as a fallback</text>')
    b.append(f'<text x="80" y="580" font-size="24" fill="{t["ink2"]}">Python, no dependencies · canary egress test: 0 leaks · MIT</text>')
    return svg(1280, 640, t, "".join(b), "llm-gateway-privacy-routing", "Repository social preview card")


def main():
    out = {}
    for theme in ("light", "dark"):
        out[f"canary-before-after-{theme}.svg"] = canary(theme)
        out[f"classifier-eval-{theme}.svg"] = classifier(theme)
    out["social-preview.svg"] = social()
    for name, content in out.items():
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print("wrote", name)


if __name__ == "__main__":
    main()
