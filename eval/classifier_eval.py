"""Classifier evaluation on the synthetic labelled corpus.

Reports recall on sensitive rows, false-positive rate on benign and near-miss
rows, and Wilson 95% intervals. The corpus is synthetic and generated from a
fixed seed, so the numbers are reproducible; they say nothing about real-world
text you have not tested. Run:  python eval/classifier_eval.py [--seeds 5]
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from privacy_gateway import Classifier, Policy  # noqa: E402
from privacy_gateway.synthetic import labelled_corpus  # noqa: E402


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--policy", default=os.path.join(os.path.dirname(__file__), "..", "examples", "policy.json"))
    a = ap.parse_args()
    clf = Classifier(Policy.from_file(a.policy).keywords)
    per_cat = defaultdict(lambda: [0, 0])  # category -> [hits, n]
    tp = fn = fp = tn = 0
    for seed in range(1, a.seeds + 1):
        for text, sensitive, cat in labelled_corpus(n_per_template=20, seed=seed):
            pred = clf.classify(text).sensitive
            per_cat[cat][1] += 1
            per_cat[cat][0] += int(pred == sensitive)
            if sensitive:
                tp += pred; fn += not pred
            else:
                fp += pred; tn += not pred
    rec, rec_ci = tp / (tp + fn), wilson(tp, tp + fn)
    fpr, fpr_ci = fp / (fp + tn), wilson(fp, fp + tn)
    print(f"seeds={a.seeds}  sensitive rows={tp + fn}  non-sensitive rows={fp + tn}")
    print(f"recall (sensitive caught)  {rec:.4f}  95% CI [{rec_ci[0]:.4f}, {rec_ci[1]:.4f}]")
    print(f"false-positive rate        {fpr:.4f}  95% CI [{fpr_ci[0]:.4f}, {fpr_ci[1]:.4f}]")
    print("per category (correct / n):")
    for cat, (k, n) in sorted(per_cat.items()):
        lo, hi = wilson(k, n)
        print(f"  {cat:<13} {k:>4}/{n:<4}  [{lo:.3f}, {hi:.3f}]")
    return 0 if rec_ci[0] >= 0.97 else 1


if __name__ == "__main__":
    raise SystemExit(main())
