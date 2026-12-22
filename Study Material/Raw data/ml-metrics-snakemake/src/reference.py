"""Compute every metric twice: from its formula and with scikit-learn.

`compute()` returns {name: (by_formula, by_sklearn_or_None)}.
None means scikit-learn has no function for that metric.
"""
from math import comb, log, log2, sqrt

import numpy as np
import sklearn.metrics as skm
import yaml

from common import ROOT


def load_examples():
    return yaml.safe_load((ROOT / "data/examples.yaml").read_text(encoding="utf-8"))


def binary(d):
    tp, fn, fp, tn = d["tp"], d["fn"], d["fp"], d["tn"]
    n = tp + fn + fp + tn
    y = np.repeat([1, 1, 0, 0], [tp, fn, fp, tn])
    p = np.repeat([1, 0, 1, 0], [tp, fn, fp, tn])
    prec, rec, spec = tp / (tp + fp), tp / (tp + fn), tn / (tn + fp)

    def fbeta(b):
        return (1 + b * b) * prec * rec / (b * b * prec + rec)

    po = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / n**2
    never = np.zeros(n, dtype=int)  # baseline that always answers "negative"
    return {
        "accuracy": (po, skm.accuracy_score(y, p)),
        "balanced_accuracy": ((rec + spec) / 2, skm.balanced_accuracy_score(y, p)),
        "precision": (prec, skm.precision_score(y, p)),
        "recall": (rec, skm.recall_score(y, p)),
        "specificity": (spec, skm.recall_score(y, p, pos_label=0)),
        "npv": (tn / (tn + fn), skm.precision_score(y, p, pos_label=0)),
        "f1": (fbeta(1), skm.f1_score(y, p)),
        "f2": (fbeta(2), skm.fbeta_score(y, p, beta=2)),
        "f05": (fbeta(0.5), skm.fbeta_score(y, p, beta=0.5)),
        "mcc": (
            (tp * tn - fp * fn) / sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)),
            skm.matthews_corrcoef(y, p),
        ),
        "kappa": ((po - pe) / (1 - pe), skm.cohen_kappa_score(y, p)),
        "never_accuracy": ((fp + tn) / n, skm.accuracy_score(y, never)),
    }


def average_precision(rel):
    hits, total = 0, 0.0
    for i, r in enumerate(rel, 1):
        if r:
            hits += 1
            total += hits / i
    return total / hits


def scores(d):
    y, p = np.array(d["y"]), np.array(d["p"])  # already sorted by score
    pairs = [(a > b) + 0.5 * (a == b) for a in p[y == 1] for b in p[y == 0]]
    # Equal-width bins, closed on the left; rounding avoids 0.6 * 5 = 2.999...
    bins = np.minimum((p * d["bins"]).round(9).astype(int), d["bins"] - 1)
    ece = sum((bins == b).mean() * abs(y[bins == b].mean() - p[bins == b].mean()) for b in set(bins))
    return {
        "roc_auc": (np.mean(pairs), skm.roc_auc_score(y, p)),
        "average_precision": (average_precision(y), skm.average_precision_score(y, p)),
        "log_loss": (-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)), skm.log_loss(y, p)),
        "brier": (np.mean((p - y) ** 2), skm.brier_score_loss(y, p)),
        "ece": (ece, None),
    }


def multiclass(d):
    m = np.array(d["matrix"])
    support, hit = m.sum(1), np.diag(m)
    f1 = 2 * hit / (support + m.sum(0))
    y = np.repeat(range(len(m)), support)
    p = np.concatenate([np.repeat(range(len(m)), row) for row in m])
    return {
        "f1_macro": (f1.mean(), skm.f1_score(y, p, average="macro")),
        "f1_micro": (hit.sum() / m.sum(), skm.f1_score(y, p, average="micro")),
        "f1_weighted": ((f1 * support).sum() / m.sum(), skm.f1_score(y, p, average="weighted")),
    }


def regression(d):
    y, h, k = np.array(d["y"], float), np.array(d["yhat"], float), d["k"]
    e, n = y - h, len(y)
    r2 = 1 - (e**2).sum() / ((y - y.mean()) ** 2).sum()
    return {
        "mae": (abs(e).mean(), skm.mean_absolute_error(y, h)),
        "mse": ((e**2).mean(), skm.mean_squared_error(y, h)),
        "rmse": (sqrt((e**2).mean()), skm.root_mean_squared_error(y, h)),
        "mape": ((abs(e) / abs(y)).mean(), skm.mean_absolute_percentage_error(y, h)),
        "r2": (r2, skm.r2_score(y, h)),
        "r2_adjusted": (1 - (1 - r2) * (n - 1) / (n - k - 1), None),
    }


def clustering(d):
    x, t, c = np.array(d["points"], float), np.array(d["truth"]), np.array(d["pred"])
    n, ks = len(x), sorted(set(c))
    dist = np.linalg.norm(x[:, None] - x[None], axis=2)
    sil = []
    for i in range(n):
        a = dist[i][c == c[i]].sum() / ((c == c[i]).sum() - 1)
        b = min(dist[i][c == k].mean() for k in ks if k != c[i])
        sil.append((b - a) / max(a, b))
    cen = np.array([x[c == k].mean(0) for k in ks])
    s = [np.linalg.norm(x[c == k] - cen[j], axis=1).mean() for j, k in enumerate(ks)]
    db = np.mean([
        max((s[i] + s[j]) / np.linalg.norm(cen[i] - cen[j]) for j in range(len(ks)) if j != i)
        for i in range(len(ks))
    ])
    between = sum((c == k).sum() * ((cen[j] - x.mean(0)) ** 2).sum() for j, k in enumerate(ks))
    within = sum(((x[c == k] - cen[j]) ** 2).sum() for j, k in enumerate(ks))
    table = np.array([[((t == a) & (c == b)).sum() for b in ks] for a in sorted(set(t))])
    rows, cols = table.sum(1), table.sum(0)
    same = sum(comb(int(v), 2) for v in table.flat)
    pr, pc = sum(comb(int(v), 2) for v in rows), sum(comb(int(v), 2) for v in cols)
    chance = pr * pc / comb(n, 2)
    mutual = sum(
        v / n * log(n * v / (rows[i] * cols[j])) for (i, j), v in np.ndenumerate(table) if v
    )
    entropy = [-sum(v / n * log(v / n) for v in m) for m in (rows, cols)]
    return {
        "silhouette": (np.mean(sil), skm.silhouette_score(x, c)),
        "davies_bouldin": (db, skm.davies_bouldin_score(x, c)),
        "calinski_harabasz": (
            (between / (len(ks) - 1)) / (within / (n - len(ks))),
            skm.calinski_harabasz_score(x, c),
        ),
        "ari": ((same - chance) / ((pr + pc) / 2 - chance), skm.adjusted_rand_score(t, c)),
        "nmi": (mutual / np.mean(entropy), skm.normalized_mutual_info_score(t, c)),
    }


def ranking(d):
    qs, k, g = d["queries"], d["k"], d["gains"]

    def dcg(v):
        return sum(x / log2(i + 1) for i, x in enumerate(v, 1))

    order = list(range(len(g), 0, -1))
    return {
        "precision_at_k_1": (sum(qs[0][:k]) / k, None),
        "precision_at_k_2": (sum(qs[1][:k]) / k, None),
        "mrr": (np.mean([1 / (q.index(1) + 1) for q in qs]), None),
        "map": (
            np.mean([average_precision(q) for q in qs]),
            np.mean([skm.average_precision_score(q, order) for q in qs]),
        ),
        "ndcg": (dcg(g) / dcg(sorted(g, reverse=True)), skm.ndcg_score([g], [order])),
    }


def areas(d):
    side, s = d["side"], d["shift"]
    a = np.zeros((side + s, side + s), int)
    b = a.copy()
    a[:side, :side] = 1
    b[s:, s:] = 1
    inter = (side - s) ** 2
    return {
        "iou": (inter / (2 * side**2 - inter), skm.jaccard_score(a.ravel(), b.ravel())),
        "dice": (2 * inter / (2 * side**2), skm.f1_score(a.ravel(), b.ravel())),
    }


def details():
    """Intermediate numbers shown in worked examples and figures."""
    ex = load_examples()
    b, r, c, q, a = ex["binary"], ex["regression"], ex["clustering"], ex["ranking"], ex["areas"]
    out = {"n": sum(b.values()), "ill": b["tp"] + b["fn"]}
    pp, ap, pn, an = b["tp"] + b["fp"], b["tp"] + b["fn"], b["fn"] + b["tn"], b["fp"] + b["tn"]
    out["chance_agreement"] = (pp * ap + pn * an) / out["n"] ** 2
    out |= {"mcc_num": b["tp"] * b["tn"] - b["fp"] * b["fn"], "mcc_den": round(sqrt(pp * ap * pn * an))}

    y, p = np.array(ex["scores"]["y"]), np.array(ex["scores"]["p"])
    out["pairs"] = [[bool(i > j) for j in p[y == 0]] for i in p[y == 1]]
    out["pairs_ok"], out["pairs_all"] = int(np.sum(out["pairs"])), int(np.size(out["pairs"]))
    out["prevalence"] = float(y.mean())
    out["brier_sum"] = float(((p - y) ** 2).sum())
    k = ex["scores"]["bins"]
    bins = np.minimum((p * k).round(9).astype(int), k - 1)
    out["bins"] = [(float(y[bins == i].mean()), float(p[bins == i].mean())) for i in range(k)]
    out["thresholds"] = []
    for t in (0.75, 0.35):
        hit = p >= t
        out["thresholds"].append((t, float(y[hit].mean()), float(y[hit].sum() / y.sum())))

    m = np.array(ex["multiclass"]["matrix"])
    out["class_size"] = [int(v) for v in m.sum(1)]
    out["class_f1"] = [float(v) for v in 2 * np.diag(m) / (m.sum(1) + m.sum(0))]

    y, h = np.array(r["y"], float), np.array(r["yhat"], float)
    e, n = y - h, len(y)
    r2 = 1 - (e**2).sum() / ((y - y.mean()) ** 2).sum()
    out |= {"reg_n": n, "abs_sum": int(abs(e).sum()), "sq_sum": int((e**2).sum()),
            "sq_total": float(((y - y.mean()) ** 2).sum()), "y_mean": float(y.mean()),
            "ape_sum": float((abs(e) / y).sum()), "worst_share": float((e**2).max() / (e**2).sum() * 100),
            "mae_clean": float(abs(e[:-1]).mean()), "rmse_clean": float(sqrt((e[:-1] ** 2).mean())),
            "adjusted_by_k": [float(1 - (1 - r2) * (n - 1) / (n - j - 1)) for j in (1, 2, 3)],
            "reg_n1": n - 1, "reg_nk": n - r["k"] - 1}

    x, t, g = np.array(c["points"], float), np.array(c["truth"]), np.array(c["pred"])
    cen = np.array([x[g == j].mean(0) for j in range(3)])
    odd = int(np.flatnonzero(t != g)[0])  # the point placed in the wrong group
    dist = np.linalg.norm(x - x[odd], axis=1)
    mine = (g == g[odd]) & (np.arange(len(x)) != odd)
    out["odd"], out["sil_a"] = odd, float(dist[mine].mean())
    out["sil_b"] = float(min(dist[g == j].mean() for j in range(3) if j != g[odd]))
    out["sil_odd"] = (out["sil_b"] - out["sil_a"]) / max(out["sil_a"], out["sil_b"])
    out["centers"] = cen.tolist()
    out["spread"] = [float(np.linalg.norm(x[g == j] - cen[j], axis=1).mean()) for j in range(3)]
    out["between"] = float(sum((g == j).sum() * ((cen[j] - x.mean(0)) ** 2).sum() for j in range(3)))
    out["within"] = float(sum(((x[g == j] - cen[j]) ** 2).sum() for j in range(3)))
    out |= {"free_between": 2, "free_within": len(x) - 3}
    table = np.array([[int(((t == i) & (g == j)).sum()) for j in range(3)] for i in range(3)])
    rows, cols = table.sum(1), table.sum(0)
    pr, pc = sum(comb(int(v), 2) for v in rows), sum(comb(int(v), 2) for v in cols)
    out |= {"table": table.tolist(), "pairs_same": sum(comb(int(v), 2) for v in table.flat),
            "pairs_chance": pr * pc / comb(len(x), 2), "pairs_max": (pr + pc) / 2}
    out["mutual"] = float(sum(v / len(x) * log(len(x) * v / (rows[i] * cols[j]))
                              for (i, j), v in np.ndenumerate(table) if v))
    out["entropy"] = float(np.mean([-sum(v / len(x) * log(v / len(x)) for v in m) for m in (rows, cols)]))

    qs, gains = q["queries"], q["gains"]
    out |= {"topk": q["k"], "topk_hits": sum(qs[0][:q["k"]]), "first_1": qs[0].index(1) + 1,
            "first_2": qs[1].index(1) + 1, "ap_1": average_precision(qs[0]), "ap_2": average_precision(qs[1])}
    out["discount"] = [1 / log2(i + 1) for i in range(1, len(gains) + 1)]
    out["dcg"] = sum(v * w for v, w in zip(gains, out["discount"]))
    out["idcg"] = sum(v * w for v, w in zip(sorted(gains, reverse=True), out["discount"]))
    area, inter = a["side"] ** 2, (a["side"] - a["shift"]) ** 2
    out |= {"area": area, "inter": inter, "union": 2 * area - inter}
    return out


def compute():
    ex, out = load_examples(), {}
    for fn in (binary, scores, multiclass, regression, clustering, ranking, areas):
        out |= {k: (float(a), None if b is None else float(b)) for k, (a, b) in fn(ex[fn.__name__]).items()}
    return out
