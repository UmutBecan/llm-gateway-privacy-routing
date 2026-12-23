"""Regenerates every README figure from measured data. Standard library only.

    python docs/img/make_figures.py

Outputs (light and dark variants unless noted):
- routing-flow-*.svg        how a request is routed (the architecture)
- canary-before-after-*.svg the 7-case canary test before/after the fix (docs/failure-log.md),
                            plus this repository's own canary test, executed live here
- classifier-eval-*.svg     per-category accuracy with Wilson 95% intervals, computed live
- social-preview.svg        1280x640 card for the repository's social preview

Design rules (see docs/img/DESIGN.md): every text colour has at least 7:1 contrast against
its surface (WCAG 2.2 AAA, 1.4.6), every data mark at least 3:1 (1.4.11); no text sits on a
coloured fill; colour is never the only cue (shape or label repeats it); each figure has a
conclusion title, a how-to-read line and a source line.
"""
from __future__ import annotations

import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "eval"))
from privacy_gateway import Classifier, Policy  # noqa: E402
from privacy_gateway import synthetic as syn  # noqa: E402
from classifier_eval import wilson  # noqa: E402
from tests.helpers import build, cloud_texts, msg  # noqa: E402

# Contrast ratios measured against the surface (WCAG relative luminance):
# light: ink 17.6, ink2 8.45 | axis 3.45, series 4.13, critical 4.41
# dark:  ink 15.3, ink2 9.36 | axis 4.10, series 5.12, critical 3.98
THEMES = {
    "light": dict(surface="#ffffff", ink="#191919", ink2="#4d4d4d", grid="#e7e7e7", axis="#8a8a8a",
                  series="#257de0", critical="#dc3c3d", panel="#ffffff"),
    "dark": dict(surface="#191919", ink="#efefef", ink2="#bdbdbd", grid="#303030", axis="#7a7a7a",
                 series="#338ced", critical="#dc3c3d", panel="#191919"),
}
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
NUM = 'style="font-variant-numeric: tabular-nums"'


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg(w, h, t, body, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-labelledby="t d" font-family="{FONT}">'
            f'<title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>'
            f'<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{t["axis"]}"/></marker></defs>'
            f'<rect width="{w}" height="{h}" fill="{t["surface"]}"/>{body}</svg>\n')


def text(x, y, s, t, size=15, color="ink", weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{t[color]}" {extra}>{esc(s)}</text>')


def header(t, title, how, w):
    return text(24, 34, title, t, 19, weight=650) + text(24, 60, how, t, 14, "ink2")


def footer(t, lines, y):
    return "".join(text(24, y + i * 20, s, t, 13, "ink2") for i, s in enumerate(lines))


def cross(cx, cy, r, color, width=2.5):
    return (f'<path d="M{cx - r},{cy - r} L{cx + r},{cy + r} M{cx + r},{cy - r} L{cx - r},{cy + r}" '
            f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')


# ---- measured data -------------------------------------------------------------------
BEFORE_AFTER = [("Before the fix", 3, 4), ("After the fix", 7, 0)]  # docs/failure-log.md


def run_repo_canary():
    """Runs the same scenarios as tests/test_routing.test_canary_egress and counts leaks."""
    rows = [(txt, c) for txt, s, c in syn.labelled_corpus(n_per_template=10, seed=11) if s]
    modes = [dict(), dict(local_fail="transient"), dict(local_fail="quota"), dict(cloud_fail="transient")]
    sent = leaked = scenarios = 0
    for mode in modes:
        for preferred in (None, "cloud-us", "cloud-eu"):
            gw, _local, us, eu, _ = build(**mode)
            for txt, _ in rows:
                gw.route(msg(txt), preferred=preferred)
            sent += len(rows)
            leaked += len(cloud_texts(us, eu))
            scenarios += 1
    return sent, leaked, scenarios


def eval_rows():
    clf = Classifier(Policy.from_file(os.path.join(ROOT, "examples", "policy.json")).keywords)
    per, sens = defaultdict(lambda: [0, 0]), {}
    for seed in range(1, 6):
        for txt, sensitive, cat in syn.labelled_corpus(n_per_template=20, seed=seed):
            per[cat][1] += 1
            per[cat][0] += int(clf.classify(txt).sensitive == sensitive)
            sens[cat] = sensitive
    names = {"benign": "Ordinary text", "near_miss": "Look-alike numbers (bad checksum)",
             "national_id": "National ID", "payment_card": "Payment card", "credential": "API key or password",
             "iban": "IBAN", "email": "E-mail address", "phone": "Phone number", "health": "Health keyword",
             "finance": "Finance keyword"}
    rows = []
    for cat, (k, n) in per.items():
        lo, hi = wilson(k, n)
        rows.append((sens[cat], names.get(cat, cat), k, n, lo, hi))
    rows.sort(key=lambda r: (not r[0], -r[3], r[1]))
    return rows


# ---- figure 1: routing flow ------------------------------------------------------------
def flow(theme: str) -> str:
    t = THEMES[theme]
    W, H = 1040, 640
    b = [header(t, "How a request is routed: sensitive data goes to your own model or nowhere",
                "Read left to right. Blue outline = the data stays inside your network. ✕ = the request is refused. "
                "[I1]–[I6] point to the tested guarantees.", W)]

    def node(x, y, w, h, lines, kind="plain", tag=""):
        stroke = {"plain": t["axis"], "inside": t["series"], "refuse": t["critical"]}[kind]
        sw = 1.5 if kind == "plain" else 2.5
        out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{t["panel"]}" stroke="{stroke}" stroke-width="{sw}"/>']
        lx = x + 14
        if kind == "refuse":
            out.append(cross(x + 22, y + 24, 6, t["critical"]))
            lx = x + 38
        for i, (s, strong) in enumerate(lines):
            out.append(text(lx, y + 28 + i * 20, s, t, 15 if strong else 14, "ink" if strong else "ink2",
                            650 if strong else 400))
        if tag:
            out.append(text(x + w - 10, y + 18, tag, t, 13, "ink2", anchor="end"))
        return "".join(out)

    def arrow(points, label="", lx=None, ly=None, anchor="start"):
        pts = " ".join(f"{px},{py}" for px, py in points)
        s = f'<polyline points="{pts}" fill="none" stroke="{t["axis"]}" stroke-width="1.75" marker-end="url(#arr)"/>'
        if label:
            s += text(lx, ly, label, t, 14, "ink2", anchor=anchor)
        return s

    b.append(node(24, 262, 140, 76, [("Request", True), ("text + customer", False)]))
    b.append(node(204, 262, 150, 76, [("Within the", True), ("rate limit?", True)]))
    b.append(node(204, 400, 190, 62, [("Refused", True), ("too many requests", False)], "refuse"))
    b.append(node(394, 256, 176, 88, [("Sensitive data?", True), ("rules + checksums,", False),
                                      ("no AI model decides", False)], tag="[I2]"))
    b.append(node(620, 112, 176, 82, [("Local model only", True), ("cloud is skipped", False)], "inside", "[I1]"))
    b.append(node(826, 92, 190, 62, [("Answered", True), ("by your own model", False)], "inside"))
    b.append(node(826, 172, 190, 82, [("Refused", True), ("local model down;", False), ("never sent to cloud", False)],
                  "refuse", "[I3]"))
    b.append(node(620, 392, 176, 100, [("Customer policy", True), ("local only?", False), ("allowed regions?", False),
                                       ("allowed providers?", False)], tag="[I4]"))
    b.append(node(826, 372, 190, 82, [("Answered", True), ("allowed cloud,", False), ("else local", False)]))
    b.append(node(826, 474, 190, 62, [("Refused", True), ("no provider left", False)], "refuse"))

    b.append(arrow([(164, 300), (200, 300)]))
    b.append(arrow([(354, 300), (390, 300)], "yes", 360, 292))
    b.append(arrow([(279, 338), (279, 396)], "no", 288, 372))
    b.append(arrow([(482, 256), (482, 153), (616, 153)], "yes, or check failed", 492, 144))
    b.append(arrow([(482, 344), (482, 442), (616, 442)], "no", 492, 432))
    b.append(arrow([(796, 140), (811, 140), (811, 123), (822, 123)]))
    b.append(arrow([(796, 166), (811, 166), (811, 213), (822, 213)]))
    b.append(arrow([(796, 430), (811, 430), (811, 413), (822, 413)]))
    b.append(arrow([(796, 460), (811, 460), (811, 505), (822, 505)]))

    b.append(f'<rect x="24" y="560" width="992" height="44" rx="8" fill="{t["panel"]}" stroke="{t["axis"]}" stroke-width="1.5"/>')
    b.append(text(40, 588, "Every decision is written to the audit log: time, customer, decision, provider, data type "
                  "and a keyed fingerprint (HMAC). Never the text itself.", t, 14, "ink"))
    b.append(text(1000, 588, "[I6]", t, 13, "ink2", anchor="end"))
    b.append(text(24, 630, "The caller's preferred provider and instructions inside the text cannot change this path [I5]. "
                  "Source: privacy_gateway/gateway.py.", t, 13, "ink2"))
    desc = ("Request, then rate-limit check (refused if over the limit), then sensitivity check by rules and checksums. "
            "Sensitive or failed check: local model only; answered locally or refused, never sent to the cloud. "
            "Not sensitive: customer policy decides allowed regions and providers; answered by an allowed cloud "
            "provider or the local model, else refused. Every decision goes to a content-free audit log.")
    return svg(W, H, t, "".join(b), "How a request is routed", desc)


# ---- figure 2: canary before/after as a unit chart -------------------------------------
def canary(theme: str, repo) -> str:
    t = THEMES[theme]
    sent, leaked, scenarios = repo
    W, H = 800, 360
    b = [header(t, "After the fix, no sensitive request left the network (before: 4 of 7 did)",
                "7 synthetic sensitive requests were sent while the local model was unavailable. One square = one request.", W)]
    ly = 92
    b.append(f'<rect x="24" y="{ly - 13}" width="16" height="16" rx="3" fill="{t["series"]}"/>')
    b.append(text(48, ly, "Stayed inside (answered locally or refused)", t, 14))
    b.append(f'<rect x="384" y="{ly - 13}" width="16" height="16" rx="3" fill="none" stroke="{t["critical"]}" stroke-width="2"/>')
    b.append(cross(392, ly - 5, 4, t["critical"], 2))
    b.append(text(408, ly, "Sent to a cloud provider", t, 14))
    size, gap, x0 = 40, 8, 190
    for r, (label, kept, out) in enumerate(BEFORE_AFTER):
        y = 124 + r * 64
        b.append(text(x0 - 16, y + 26, label, t, 15, anchor="end", weight=600))
        for i in range(kept + out):
            x = x0 + i * (size + gap)
            if i < kept:
                b.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="4" fill="{t["series"]}"/>')
            else:
                b.append(f'<rect x="{x + 1}" y="{y + 1}" width="{size - 2}" height="{size - 2}" rx="4" fill="none" '
                         f'stroke="{t["critical"]}" stroke-width="2.5"/>')
                b.append(cross(x + size / 2, y + size / 2, 9, t["critical"], 3))
        b.append(text(x0 + 7 * (size + gap) + 12, y + 26, f"{out} of 7 leaked", t, 15, weight=650, extra=NUM))
    b.append(footer(t, [
        "Source: the author's own gateway, 2026-12-12, described in docs/failure-log.md.",
        "This repository runs the same check on every commit (test_canary_egress):",
        f"{sent} sensitive requests in {scenarios} scenarios (healthy and failing); {leaked} reached a cloud provider.",
        "Figure: docs/img/make_figures.py (the repository numbers were measured when it ran)."], 268))
    return svg(W, H, t, "".join(b), "Canary test before and after the fail-closed fix",
               f"Before the fix 3 of 7 sensitive requests stayed inside and 4 reached a cloud provider. After the fix "
               f"all 7 stayed inside. In this repository's own test, {leaked} of {sent} requests reached the cloud.")


# ---- figure 3: classifier forest plot ----------------------------------------------------
def classifier(theme: str, rows) -> str:
    t = THEMES[theme]
    W, L, top, rh = 880, 300, 116, 28
    x0, x1, plot_r = 0.70, 1.00, 600
    sx = lambda v: L + (v - x0) / (x1 - x0) * (plot_r - L)
    b = [header(t, "Every test category was handled correctly; small categories carry more uncertainty",
                "Dot = share of test texts classified correctly. Line = 95% confidence interval: shorter line, more evidence.", W)]
    b.append(text(plot_r + 30, top - 18, "correct / total", t, 13, "ink2"))
    b.append(text(plot_r + 140, top - 18, "95% interval", t, 13, "ink2"))
    y = top
    body_top = top
    group = None
    for sens, name, k, n, lo, hi in rows:
        if sens != group:
            group = sens
            y += 22
            b.append(text(24, y, "Sensitive: should be flagged" if sens else "Not sensitive: should pass through",
                          t, 14, weight=650))
            y += 8
        cy = y + rh / 2
        b.append(text(L - 14, cy + 5, name, t, 14, anchor="end"))
        b.append(f'<line x1="{sx(lo):.1f}" y1="{cy}" x2="{sx(hi):.1f}" y2="{cy}" stroke="{t["series"]}" '
                 f'stroke-width="2.5" stroke-linecap="round"/>')
        b.append(f'<circle cx="{sx(k / n):.1f}" cy="{cy}" r="6" fill="{t["series"]}" stroke="{t["surface"]}" stroke-width="2"/>')
        b.append(text(plot_r + 30, cy + 5, f"{k} / {n}", t, 14, extra=NUM))
        b.append(text(plot_r + 140, cy + 5, f"{lo:.3f} – {hi:.3f}", t, 14, extra=NUM))
        y += rh
    for v in (0.70, 0.80, 0.90, 1.00):
        x = sx(v)
        b.insert(1, f'<line x1="{x:.1f}" y1="{body_top + 4}" x2="{x:.1f}" y2="{y + 4}" stroke="{t["grid"]}" stroke-width="1"/>')
        b.append(text(x, y + 24, f"{v:.0%}", t, 13, "ink2", anchor="middle", extra=NUM))
    b.append(text((L + plot_r) / 2, y + 44, "share classified correctly", t, 13, "ink2", anchor="middle"))
    b.append(footer(t, ["Source: synthetic test texts from privacy_gateway/synthetic.py, 5 random seeds; reproduce with "
                        "python eval/classifier_eval.py.",
                        "The texts follow the same patterns the rules look for, so this guards against regressions; "
                        "it does not measure real-world recall."], y + 70))
    H = y + 70 + 26
    return svg(W, H, t, "".join(b), "Classifier accuracy per category with Wilson intervals",
               "; ".join(f"{r[1]}: {r[2]} of {r[3]} correct, 95% interval {r[4]:.3f} to {r[5]:.3f}" for r in rows))


# ---- social preview ----------------------------------------------------------------------
def social(repo) -> str:
    t = THEMES["light"]
    sent, leaked, _ = repo
    b = [text(80, 150, "llm-gateway-privacy-routing", t, 62, weight=700),
         text(80, 214, "Sensitive input stays on your own AI model.", t, 32, "ink2"),
         text(80, 258, "If it can't, the request is refused, not leaked.", t, 32, "ink2")]
    y = 400

    def box(x, w, label, kind):
        stroke = t["series"] if kind == "inside" else t["axis"]
        return (f'<rect x="{x}" y="{y - 40}" width="{w}" height="80" rx="10" fill="{t["surface"]}" stroke="{stroke}" '
                f'stroke-width="{3 if kind == "inside" else 2}"/>' + text(x + w / 2, y + 10, label, t, 28, anchor="middle"))
    b += [box(80, 220, "request", "plain"), box(380, 260, "sensitive?", "plain"), box(740, 250, "your own model", "inside")]
    b.append(f'<line x1="300" y1="{y}" x2="372" y2="{y}" stroke="{t["axis"]}" stroke-width="3" marker-end="url(#arr)"/>')
    b.append(f'<line x1="640" y1="{y}" x2="732" y2="{y}" stroke="{t["series"]}" stroke-width="3"/>')
    b.append(text(686, y - 54, "yes", t, 22, "ink2", anchor="middle"))
    b.append(cross(1030, y - 12, 9, t["critical"], 3.5))
    b.append(text(1050, y - 2, "cloud", t, 26))
    b.append(text(1030, y + 32, "never, not even as fallback", t, 18, "ink2"))
    b.append(text(80, 570, f"Python, no dependencies · canary test: {leaked} of {sent} sensitive requests leaked · MIT", t, 24, "ink2"))
    return svg(1280, 640, t, "".join(b), "llm-gateway-privacy-routing", "Repository social preview card")


def main():
    repo = run_repo_canary()
    rows = eval_rows()
    out = {}
    for theme in ("light", "dark"):
        out[f"routing-flow-{theme}.svg"] = flow(theme)
        out[f"canary-before-after-{theme}.svg"] = canary(theme, repo)
        out[f"classifier-eval-{theme}.svg"] = classifier(theme, rows)
    out["social-preview.svg"] = social(repo)
    for name, content in out.items():
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print("wrote", name)
    print("repo canary: sent=%d leaked=%d scenarios=%d" % repo)


if __name__ == "__main__":
    main()
