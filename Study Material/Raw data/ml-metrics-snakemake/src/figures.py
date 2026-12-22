"""Step 3: draw one figure. One function per figure, sizes in mm.

Usage: figures.py LANG NAME VALUES OUTPUT
"""
import json
import re
import sys
from math import log
from pathlib import Path

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

import common
from common import ROOT, number
from texts import read

NUM, DEN, OUT = "#0072B2", "#BBD9EA", "#F0F1F3"  # numerator, rest of denominator, unused
BASE = "#C3C8CE"  # baseline model in bar charts
INK, QUIET = "#1B1F24", "#59616B"

for f in sorted((ROOT / "fonts").glob("*.otf")):
    font_manager.fontManager.addfont(f)
plt.rcParams.update({
    "font.family": "Inter", "font.size": 9, "svg.fonttype": "path",
    "svg.hashsalt": "ml-metrics-cheatsheet", "text.color": INK,
})


TEXTS = None  # Portuguese to English table, set by save(); None keeps Portuguese


def translate(text):
    """Look the text up with its numbers replaced by "#", then put them back."""
    if TEXTS is None or not re.search(r"[^\W\d_]", text):
        return text
    numbers = iter(re.findall(r"\d[\d.,]*", text))
    found = TEXTS[re.sub(r"\d[\d.,]*", "#", text)]  # a missing entry stops the build
    return re.sub("#", lambda _: next(numbers), found)


def canvas(w, h):
    """Axes measured in mm, so 1 data unit = 1 mm on the page."""
    fig = plt.figure(figsize=(w / 25.4, h / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, w), ylim=(0, h))
    ax.axis("off")
    draw = ax.text
    ax.text = lambda x, y, text, **kw: draw(x, y, translate(text), **kw)
    return fig, ax


def cell(ax, x, y, w, h, color, **kw):
    ax.add_patch(FancyBboxPatch((x + 0.4, y + 0.4), w - 0.8, h - 0.8, linewidth=0, facecolor=color,
                                boxstyle="round,pad=0,rounding_size=1", **kw))


def ink_on(color):
    return "white" if color == NUM else INK


def matrix(v, colors):
    """Small confusion matrix. `colors` follows TP, FN, FP, TN."""
    fig, ax = canvas(88, 27)
    x0, w, h = 25, 27, 10.5
    for j, t in enumerate(("Previsto +", "Previsto −")):
        ax.text(x0 + w * (j + 0.5), 24, t, ha="center", va="center", color=QUIET, size=8.5)
    for i, t in enumerate(("Doente", "Saudável")):
        ax.text(x0 - 2, h * (1.5 - i), t, ha="right", va="center", color=QUIET, size=8.5)
    names = ("VP", "FN", "FP", "VN")
    for n, (name, key, c) in enumerate(zip(names, ("tp", "fn", "fp", "tn"), colors)):
        i, j = divmod(n, 2)
        cell(ax, x0 + w * j, h * (1 - i), w, h, c)
        ax.text(x0 + w * (j + 0.5), h * (1.5 - i), f"{name}  {v[key]}", ha="center", va="center",
                color=ink_on(c), weight="semibold", size=10)
    return fig


def precision(v):
    return matrix(v, (NUM, OUT, DEN, OUT))


def recall(v):
    return matrix(v, (NUM, DEN, OUT, OUT))


def specificity(v):
    return matrix(v, (OUT, OUT, DEN, NUM))


def bars(rows, line=None, x0=27, full=42):
    """Horizontal bars from 0 to 1: rows = (label, value, printed value, color, note)."""
    fig, ax = canvas(88, 27)
    step, h = (11, 6.4) if len(rows) == 2 else (7.8, 5.6)
    base = 15 if len(rows) == 2 else 16.6
    for i, (label, val, txt, color, note) in enumerate(rows):
        y = base - i * step
        ax.text(x0 - 2, y + h / 2, label, ha="right", va="center", size=9)
        cell(ax, x0, y, full, h, OUT)
        cell(ax, x0, y, full * val, h, color)
        ax.text(x0 + 2.2, y + h / 2, txt, va="center", color=ink_on(color), weight="semibold", size=9.5)
        if note:
            ax.text(x0 + full + 2, y + h / 2, note, va="center", color=QUIET, size=8)
    if line:
        val, txt = line
        x = x0 + full * val
        ax.plot([x, x], [1, 23], color=INK, lw=1.2, ls=(0, (3, 2)))
        ax.text(x, 25, txt, ha="center", va="center", size=8.5, weight="semibold")
    return fig


def accuracy(v):
    return bars([
        ("Modelo", v["raw"]["accuracy"], v["accuracy"], NUM, f"acha {v['tp']}\nde {v['ill']}"),
        ("Diz sempre\n“saudável”", v["raw"]["never_accuracy"], v["never_accuracy"], BASE, f"acha 0\nde {v['ill']}"),
    ])


def balanced_accuracy(v):
    r = v["raw"]
    return bars(
        [("Recall", r["recall"], v["recall"], NUM, ""),
         ("Especificidade", r["specificity"], v["specificity"], NUM, "")],
        line=(r["balanced_accuracy"], f"média {v['balanced_accuracy']}"),
    )


def confusion_panel(v):
    fig, ax = canvas(88, 50)
    x0, w, h, y0 = 16.5, 27, 15.5, 9
    ax.text(x0 + w, 48, "O que o modelo previu", ha="center", va="center", color=QUIET, size=8.5)
    for j, t in enumerate(("Previsto +", "Previsto −")):
        ax.text(x0 + w * (j + 0.5), 43.2, t, ha="center", va="center", size=9, weight="semibold")
    for i, t in enumerate(("Doente", "Saudável")):
        ax.text(x0 - 1.5, y0 + h * (1.5 - i), t, ha="right", va="center", size=9, weight="semibold")
    cells = [("VP", "tp", "doente achado", "✓"), ("FN", "fn", "doente perdido", "✗"),
             ("FP", "fp", "alarme falso", "✗"), ("VN", "tn", "alarme evitado", "✓")]
    for n, (name, key, txt, mark) in enumerate(cells):
        i, j = divmod(n, 2)
        cx, cy = x0 + w * (j + 0.5), y0 + h * (1.5 - i)
        cell(ax, x0 + w * j, y0 + h * (1 - i), w, h, OUT)
        ax.text(cx, cy + 2.2, f"{name}  {v[key]}", ha="center", va="center", weight="bold", size=12)
        ax.text(cx, cy - 3.4, f"{mark} {txt}", ha="center", va="center", size=7.8)
    for i, (t, k) in enumerate((("recall", "recall"), ("especif.", "specificity"))):
        ax.text(x0 + 2 * w + 1.5, y0 + h * (1.5 - i), f"→ {t}\n    {v[k]}", va="center", size=8.5, color=INK)
    for j, (t, k) in enumerate((("precisão", "precision"), ("VPN", "npv"))):
        ax.text(x0 + w * (j + 0.5), 5.5, f"↓ {t} {v[k]}", ha="center", va="center", size=8.5, color=INK)
    return fig


def label(ax, x, y, text, size=8.5, color=INK, ha="center", **kw):
    ax.text(x, y, text, size=size, color=color, ha=ha, va="center", **kw)


def frame(ax, x0, y0, w, h):
    """Left and bottom axis lines; returns a function from 0-1 data to mm."""
    ax.plot([x0, x0, x0 + w], [y0 + h, y0, y0], color=BASE, lw=0.8)
    return lambda x, y: (x0 + w * x, y0 + h * y)


# Page 3 ---------------------------------------------------------------------

def npv(v):
    return matrix(v, (OUT, DEN, OUT, NUM))


def f1(v):
    r = v["raw"]
    mean = number((r['precision'] + r['recall']) / 2)
    return bars([
        ("Precisão", r["precision"], v["precision"], BASE, ""),
        ("Recall", r["recall"], v["recall"], BASE, ""),
        ("F1", r["f1"], v["f1"], NUM, f"média: {mean}"),
    ])


def fbeta(v):
    r = v["raw"]
    return bars([
        (f"β = {number(0.5, 1)}", r["f05"], v["f05"], NUM, "puxa p/\nprecisão"),
        ("β = 1 (F1)", r["f1"], v["f1"], NUM, ""),
        ("β = 2", r["f2"], v["f2"], NUM, "puxa p/\nrecall"),
    ])


def mcc(v):
    fig, ax = canvas(88, 27)
    x0, w, y = 9, 70, 11
    ax.plot([x0, x0 + w], [y, y], color=BASE, lw=3, solid_capstyle="round")
    for val, t in ((-1, "−1\ntudo trocado"), (0, "0\nacaso"), (1, "1\nperfeito")):
        x = x0 + w * (val + 1) / 2
        ax.plot([x, x], [y - 1.6, y + 1.6], color=QUIET, lw=1)
        label(ax, x, y - 6, t, color=QUIET, size=8)
    for val, t, c in ((0, "diz sempre “saudável”", QUIET), (v["raw"]["mcc"], f"modelo {v['mcc']}", NUM)):
        x = x0 + w * (val + 1) / 2
        ax.plot([x], [y], "o", ms=8, color=c, mec="white", mew=1)
        label(ax, x + (3 if c == QUIET else 0), y + 6, t, ha="right" if c == QUIET else "center", weight="semibold" if c == NUM else "regular", size=9 if c == NUM else 8.5)
    return fig


def kappa(v):
    r = v["raw"]
    fig, ax = canvas(88, 27)
    x0, w, pe, po = 6, 76, r["chance_agreement"], r["accuracy"]
    cell(ax, x0, 17, w, 6.5, OUT)
    cell(ax, x0, 17, w * po, 6.5, NUM)
    cell(ax, x0, 17, w * pe, 6.5, BASE)
    label(ax, x0 + w * pe / 2, 20.2, f"acaso {v['chance_agreement_3']}", size=9, weight="semibold")
    a, b = x0 + w * pe, x0 + w
    for p, q in ((a, x0), (b, x0 + w)):
        ax.plot([p, q], [16.6, 11.6], color=QUIET, lw=0.7, ls=(0, (2, 2)))
    k = r["kappa"]
    cell(ax, x0, 4.6, w, 6.5, DEN)
    cell(ax, x0, 4.6, w * k, 6.5, NUM)
    label(ax, x0 + w * k / 2, 7.8, f"ganho real: {v['kappa']}", color="white", size=9, weight="semibold")
    label(ax, x0 + w * (1 + k) / 2, 7.8, "o que faltou", size=9)
    label(ax, x0 + w / 2, 1.8, "o que sobra depois do acaso, ampliado", color=QUIET, size=8)
    return fig


def threshold_panel(v):
    s, r = v["ex"]["scores"], v["raw"]
    fig, ax = canvas(88, 50)
    x0, w = 17, 66
    for y, t in ((35, "Doente"), (28, "Saudável")):
        label(ax, x0 - 2, y, t, ha="right", weight="semibold", size=9)
        ax.plot([x0, x0 + w], [y, y], color=OUT, lw=5, solid_capstyle="round", zorder=0)
    for y, p in zip(s["y"], s["p"]):
        ax.plot([x0 + w * p], [35 if y else 28], "o", ms=8, color=NUM if y else "white",
                mec=NUM if y else QUIET, mew=1.3)
    for val in (0, 0.5, 1):
        label(ax, x0 + w * val, 22, number(val, 1) if val == 0.5 else str(val), color=QUIET, size=8)
    label(ax, x0 + w * 0.25, 22, "probabilidade", color=QUIET, size=8)
    fmt = number
    for i, (t, prec, rec) in enumerate(r["thresholds"]):
        x = x0 + w * t
        ax.plot([x, x], [25, 41], color=INK, lw=1.2, ls=(0, (3, 2)))
        label(ax, x, 44, f"corte {fmt(t)}", weight="semibold", size=8.5)
        cx = x0 + w * (0.77 if i == 0 else 0.13)
        cell(ax, cx - 17.5, 3, 35, 14.5, OUT)
        label(ax, cx, 14, f"corte {fmt(t)}", size=8.5, color=QUIET)
        label(ax, cx, 9.8, f"precisão {fmt(prec)}", size=9, weight="semibold")
        label(ax, cx, 5.8, f"recall {fmt(rec)}", size=9, weight="semibold")
    return fig


# Page 4 ---------------------------------------------------------------------

def curve_points(s):
    """Cumulative (TP, FP) after each person, from the highest score down."""
    tp = fp = 0
    pts = [(0, 0)]
    for y in s["y"]:
        tp, fp = tp + y, fp + 1 - y
        pts.append((tp, fp))
    return pts


def roc_auc(v):
    pts, r = curve_points(v["ex"]["scores"]), v["raw"]
    pos, neg = pts[-1]
    fig, ax = canvas(88, 27)
    to = frame(ax, 9, 4.5, 30, 21)
    xy = [to(f / neg, t / pos) for t, f in pts]
    ax.fill([p[0] for p in xy] + [to(1, 0)[0]], [p[1] for p in xy] + [to(1, 0)[1]], color=DEN, lw=0)
    ax.plot(*zip(*xy), color=NUM, lw=2)
    ax.plot(*zip(to(0, 0), to(1, 1)), color=QUIET, lw=0.9, ls=(0, (3, 2)))
    label(ax, 6.2, 15, "recall", rotation=90, color=QUIET, size=8)
    label(ax, 24, 1.8, "alarmes falsos", color=QUIET, size=8)
    label(ax, *to(0.68, 0.22), f"área {v['roc_auc']}", weight="semibold", size=8.5)
    x0, c = 53, 4.1
    for i, row in enumerate(r["pairs"]):
        for j, good in enumerate(row):
            cell(ax, x0 + j * c, 20.4 - i * c, c, c, NUM if good else OUT)
    label(ax, x0 - 2, 14.2, "doentes", rotation=90, color=QUIET, size=8)
    label(ax, x0 + 2.5 * c, 1.8, "saudáveis", color=QUIET, size=8)
    label(ax, x0 + 5 * c + 1.5, 14.2, f"{v['pairs_ok']}\npares\ncertos", ha="left", size=8.5)
    return fig


def average_precision(v):
    pts = curve_points(v["ex"]["scores"])
    pos = pts[-1][0]
    fig, ax = canvas(88, 27)
    to = frame(ax, 12, 4.5, 52, 21)
    prev = 0
    for t, f in pts[1:]:
        if t > prev:  # one step per positive found
            p = t / (t + f)
            (x1, y0), (x2, y1) = to(prev / pos, 0), to(t / pos, p)
            cell(ax, x1, y0, x2 - x1, y1 - y0, DEN)
            ax.plot([x1 + 0.4, x2 - 0.4], [y1, y1], color=NUM, lw=2)
            label(ax, (x1 + x2) / 2, y0 + 5, number(p), size=8.5, weight="semibold")
            prev = t
    base = v["raw"]["prevalence"]
    ax.plot(*zip(to(0, base), to(1, base)), color=QUIET, lw=0.9, ls=(0, (3, 2)))
    label(ax, to(1, base)[0] + 1.5, to(1, base)[1], f"acaso {v['prevalence']}", ha="left", color=QUIET, size=8)
    label(ax, 9, 15, "precisão", rotation=90, color=QUIET, size=8)
    label(ax, 38, 1.8, "recall: um degrau por doente achado", color=QUIET, size=8)
    return fig


def log_loss(v):
    fig, ax = canvas(88, 27)
    to = frame(ax, 14, 5, 60, 20)
    top_loss = 3
    ps = [0.05 + 0.95 * i / 120 for i in range(121)]
    ax.plot(*zip(*[to(p, -log(p) / top_loss) for p in ps]), color=NUM, lw=2)
    for p, t, dx in ((0.1, "certo de que estava saudável", 1.8), (0.5, "em dúvida", 1.8), (0.9, "acertou", -4)):
        x, y = to(p, -log(p) / top_loss)
        ax.plot([x], [y], "o", ms=6, color=NUM, mec="white", mew=1)
        label(ax, x + dx, y + (1 if p < 0.2 else 4.5), f"{number(-log(p))} {t}", ha="left" if dx > 0 else "center", size=8.5)
    label(ax, 11, 15, "penalidade", rotation=90, color=QUIET, size=8)
    label(ax, 44, 2, "p dada a uma pessoa doente", color=QUIET, size=8)
    label(ax, 14, 2, "0", color=QUIET, size=8)
    label(ax, 74, 2, "1", color=QUIET, size=8)
    return fig


def brier(v):
    s = v["ex"]["scores"]
    fig, ax = canvas(88, 27)
    x0, w, y0, h = 20, 48, 4, 19
    for val, t in ((0, "0 saudável"), (1, "1 doente")):
        ax.plot([x0, x0 + w], [y0 + h * val] * 2, color=BASE, lw=0.8)
        label(ax, x0 - 1.5, y0 + h * val, t, ha="right", color=QUIET, size=8)
    for i, (y, p) in enumerate(zip(s["y"], s["p"])):
        x = x0 + w * (i + 0.5) / 10
        ax.plot([x, x], [y0 + h * y, y0 + h * p], color=DEN, lw=5, solid_capstyle="butt")
        ax.plot([x], [y0 + h * y], "o", ms=5, color="white", mec=QUIET, mew=1.2)
        ax.plot([x], [y0 + h * p], "o", ms=5.5, color=NUM)
    ax.plot([72], [17], "o", ms=5.5, color=NUM)
    label(ax, 74, 17, "previsto", ha="left", size=8)
    ax.plot([72], [11], "o", ms=5, color="white", mec=QUIET, mew=1.2)
    label(ax, 74, 11, "real", ha="left", size=8)
    return fig


def ece(v):
    fig, ax = canvas(88, 27)
    to = frame(ax, 12, 4.5, 46, 21)
    for i, (freq, mean) in enumerate(v["raw"]["bins"]):
        (x1, y0), (x2, yf) = to(i / 5, 0), to((i + 1) / 5, freq)
        if freq:
            cell(ax, x1, y0, x2 - x1, yf - y0, DEN)
        ym, xm = to(0, mean)[1], (x1 + x2) / 2
        ax.plot([xm, xm], [yf, ym], color=QUIET, lw=1)
        ax.plot([x1 + 1, x2 - 1], [ym, ym], color=NUM, lw=2.4)
    label(ax, 9, 15, "frequência", rotation=90, color=QUIET, size=8)
    label(ax, 35, 1.8, "5 faixas de probabilidade", color=QUIET, size=8)
    ax.plot([62, 66], [19, 19], color=NUM, lw=2.4)
    label(ax, 67.5, 19, "previsto", ha="left", size=8.5)
    cell(ax, 62, 11.4, 4, 4, DEN)
    label(ax, 67.5, 13.4, "aconteceu", ha="left", size=8.5)
    ax.plot([64, 64], [6, 9.6], color=QUIET, lw=1)
    label(ax, 67.5, 7.8, "diferença", ha="left", size=8.5)
    return fig


def averaging_panel(v):
    r = v["raw"]
    fig, ax = canvas(88, 50)
    fmt = number
    x0, full = 36, 40
    label(ax, 2, 47.5, "Classe (casos)", ha="left", color=QUIET, size=8.5)
    label(ax, x0 + 0.5, 47.5, "F1 da classe", ha="left", color=QUIET, size=8.5)
    for i, (name, size, val) in enumerate(zip("ABC", r["class_size"], r["class_f1"])):
        y = 38.5 - i * 7
        label(ax, 2, y + 2.8, name, ha="left", weight="semibold", size=9.5)
        for d in range(size // 10):
            ax.plot([9 + d * 3.4], [y + 2.8], "o", ms=5, color=BASE)
        cell(ax, x0, y, full, 5.6, OUT)
        cell(ax, x0, y, full * val, 5.6, DEN)
        label(ax, x0 + 2.2, y + 2.8, fmt(val), ha="left", weight="semibold", size=9)
    ax.plot([2, 86], [21.6, 21.6], color=BASE, lw=0.8)
    for i, (name, key, txt) in enumerate((("Macro", "f1_macro", "cada classe pesa igual"),
                                          ("Micro", "f1_micro", "cada caso pesa igual"),
                                          ("Ponderada", "f1_weighted", "classe pesa pelo tamanho"))):
        y = 16.5 - i * 6.4
        label(ax, 2, y, name, ha="left", weight="semibold", size=9.5)
        label(ax, 25, y, v[key], ha="left", weight="semibold", size=9.5, color=NUM)
        label(ax, x0 + 0.5, y, txt, ha="left", size=9)
    return fig


# Page 5 ---------------------------------------------------------------------

def points(ax, v, x0, y0, w, h, ref, size=6):
    """True values, a reference line or prediction, and the gap between them."""
    y = v["ex"]["regression"]["y"]
    lo, hi = 9, 26
    yy = lambda val: y0 + h * (val - lo) / (hi - lo)
    xs = [x0 + w * (i + 0.5) / len(y) for i in range(len(y))]
    for x, a, b in zip(xs, y, ref):
        ax.plot([x, x], [yy(a), yy(b)], color=DEN, lw=4.5, solid_capstyle="butt")
        ax.plot([x], [yy(b)], "_", ms=9, mew=2.2, color=NUM)
        ax.plot([x], [yy(a)], "o", ms=size, color=INK, mec="white", mew=0.8)
    return xs, yy


def mae(v):
    d = v["ex"]["regression"]
    fig, ax = canvas(88, 27)
    xs, yy = points(ax, v, 6, 2, 58, 23, d["yhat"])
    for x, a, b in zip(xs, d["y"], d["yhat"]):
        label(ax, x + 2.4, yy((a + b) / 2), str(abs(a - b)), ha="left", weight="semibold", size=9)
    ax.plot([69], [17], "o", ms=6, color=INK)
    label(ax, 72.5, 17, "real", ha="left")
    ax.plot([69], [11.5], "_", ms=9, mew=2.2, color=NUM)
    label(ax, 72.5, 11.5, "previsto", ha="left")
    ax.plot([69, 69], [4, 8], color=DEN, lw=4.5, solid_capstyle="butt")
    label(ax, 72.5, 6, "erro", ha="left")
    return fig


def mse(v):
    d = v["ex"]["regression"]
    errors = [abs(a - b) for a, b in zip(d["y"], d["yhat"])]
    fig, ax = canvas(88, 27)
    unit, gap = 3.4, 6
    x = (88 - sum(errors) * unit - gap * (len(errors) - 1)) / 2
    for e in errors:
        s = e * unit
        c = NUM if e == max(errors) else DEN
        ax.add_patch(plt.Rectangle((x, 5.4), s, s, facecolor=c, linewidth=0))
        label(ax, x + s / 2, 2.4, str(e * e), weight="semibold", size=9)
        x += s + gap
    label(ax, 6, 23, "Área = erro²", ha="left", color=QUIET, size=8.5)
    return fig


def rmse(v):
    r = v["raw"]
    fig, ax = canvas(88, 27)
    x0, unit = 20, 20
    ax.plot([x0, x0 + 3 * unit], [4.8, 4.8], color=BASE, lw=0.8)
    for t in range(4):
        label(ax, x0 + t * unit, 2, str(t), color=QUIET, size=8)
    for y, name, a, b in ((16.5, "MAE", "mae_clean", "mae"), (8.5, "RMSE", "rmse_clean", "rmse")):
        xa, xb = x0 + unit * r[a], x0 + unit * r[b]
        label(ax, x0 - 3, y, name, ha="right", weight="semibold", size=9.5)
        ax.plot([xa, xb], [y, y], color=DEN, lw=4)
        ax.plot([xa], [y], "o", ms=7.5, color="white", mec=QUIET, mew=1.4)
        ax.plot([xb], [y], "o", ms=8, color=NUM)
        label(ax, xa - 2.5, y, v[a], ha="right", size=9)
        label(ax, xb + 2.5, y, v[b], ha="left", weight="semibold", size=9)
    ax.plot([25], [23.8], "o", ms=6, color="white", mec=QUIET, mew=1.4)
    label(ax, 27.5, 23.8, "sem o erro grande", ha="left", size=8.5)
    ax.plot([58], [23.8], "o", ms=6.5, color=NUM)
    label(ax, 60.5, 23.8, "com ele", ha="left", size=8.5)
    return fig


def mape(v):
    d = v["ex"]["regression"]
    fig, ax = canvas(88, 27)
    x0, unit = 18, 2.5
    label(ax, 44, 24, "O mesmo erro de 1 pesa diferente", color=QUIET, size=8.5)
    for i, y in ((0, 13), (3, 4)):
        real, e = d["y"][i], abs(d["y"][i] - d["yhat"][i])
        label(ax, x0 - 2, y + 3.2, f"y = {real}", ha="right", weight="semibold", size=9.5)
        cell(ax, x0, y, unit * real, 6.4, DEN)
        cell(ax, x0, y, unit * e, 6.4, NUM)
        label(ax, x0 + unit * real + 2, y + 3.2, f"{number(e / real * 100, 1)}%", ha="left", weight="semibold", size=9.5)
    return fig


def r2(v):
    d, r = v["ex"]["regression"], v["raw"]
    fig, ax = canvas(88, 27)
    for x0, ref, name, key in ((2, [r["y_mean"]] * 6, "Prever a média", "sq_total_1"), (47, d["yhat"], "Modelo", "sq_sum")):
        points(ax, v, x0, 1, 38, 19, ref, size=5)
        label(ax, x0 + 19, 24.5, f"{name}: {v[key]}", weight="semibold", size=9)
    ax.plot([44, 44], [2, 25], color=BASE, lw=0.8)
    return fig


def r2_adjusted(v):
    r = v["raw"]
    fmt = number
    names = ("1 variável", "2 variáveis", "3 variáveis")
    return bars([(n, a, fmt(a), NUM, "") for n, a in zip(names, r["adjusted_by_k"])], line=(r["r2"], f"R² {v['r2']}"))


# Page 6 ---------------------------------------------------------------------

GROUPS = (("#0072B2", "o"), ("#E69F00", "s"), ("#009E73", "^"))  # shape repeats the color


def scatter(ax, v, x0, y0, unit, color=True, odd_ring=False, truth=False, ms=6):
    d = v["ex"]["clustering"]
    at = lambda p: (x0 + unit * (p[0] - 1), y0 + unit * (p[1] - 1))
    for i, p in enumerate(d["points"]):
        c, m = GROUPS[d["truth" if truth else "pred"][i]]
        ax.plot(*at(p), m if color else "o", ms=ms, color=c if color else QUIET, mec="white", mew=0.7, zorder=3)
    if odd_ring:
        ax.plot(*at(d["points"][v["raw"]["odd"]]), "o", ms=ms + 5, mfc="none", mec=INK, mew=1.1, zorder=4)
    return at


def silhouette(v):
    d, r = v["ex"]["clustering"], v["raw"]
    fig, ax = canvas(88, 27)
    unit, x0, y0 = 3.3, 12, 2
    at = lambda p: (x0 + unit * (p[0] - 1), y0 + unit * (p[1] - 1))
    odd = d["points"][r["odd"]]
    for p, g in zip(d["points"], d["pred"]):
        if p != odd and g in (1, 2):
            ax.plot(*zip(at(odd), at(p)), color=GROUPS[g][0], lw=0.9)
    scatter(ax, v, x0, y0, unit, odd_ring=True)
    label(ax, at(odd)[0], at(odd)[1] + 4.2, "P", weight="bold", size=9.5)
    for y, g, t in ((18, 1, f"a = {v['sil_a']} até o próprio grupo"), (11.5, 2, f"b = {v['sil_b']} até o vizinho")):
        ax.plot([41], [y], GROUPS[g][1], ms=6, color=GROUPS[g][0])
        label(ax, 43.5, y, t, ha="left", size=8.5)
    label(ax, 43.5, 5, "quase igual: P está na divisa", ha="left", color=QUIET, size=8.5)
    return fig


def davies_bouldin(v):
    r = v["raw"]
    fig, ax = canvas(88, 27)
    unit = 3.3
    at = scatter(ax, v, 12, 2, unit, ms=4)
    centers = [at(c) for c in r["centers"]]
    for (cx, cy), s, (c, _) in zip(centers, r["spread"], GROUPS):
        ax.add_patch(plt.Circle((cx, cy), s * unit, fill=False, ec=c, lw=1.3))
    for i, j in ((0, 1), (1, 2), (0, 2)):
        ax.plot(*zip(centers[i], centers[j]), color=QUIET, lw=0.9, ls=(0, (3, 2)), zorder=0)
    ax.add_patch(plt.Circle((43, 18), 2, fill=False, ec=INK, lw=1.3))
    label(ax, 47, 18, "s pequeno: compactos", ha="left", size=8.5)
    ax.plot([41, 45], [10, 10], color=QUIET, lw=1, ls=(0, (3, 2)))
    label(ax, 47, 10, "d grande: afastados", ha="left", size=8.5)
    return fig


def calinski_harabasz(v):
    d, r = v["ex"]["clustering"], v["raw"]
    fig, ax = canvas(88, 27)
    at = scatter(ax, v, 12, 2, 3.3, ms=4)
    n = len(d["points"])
    middle = at([sum(p[0] for p in d["points"]) / n, sum(p[1] for p in d["points"]) / n])
    for p, g in zip(d["points"], d["pred"]):
        ax.plot(*zip(at(p), at(r["centers"][g])), color=GROUPS[g][0], lw=0.9)
    for c in r["centers"]:
        ax.plot(*zip(middle, at(c)), color=INK, lw=1.5, zorder=2)
    ax.plot(*middle, "o", ms=5, color=INK)
    ax.plot([40, 45], [18, 18], color=INK, lw=1.5)
    label(ax, 47, 18, f"entre grupos: {v['between']}", ha="left", size=9)
    ax.plot([40, 45], [10, 10], color=GROUPS[0][0], lw=0.9)
    label(ax, 47, 10, f"dentro dos grupos: {v['within']}", ha="left", size=9)
    return fig


def ari(v):
    r = v["raw"]
    fig, ax = canvas(88, 27)
    x0, w, y, top = 8, 72, 11, 20
    at = lambda val: x0 + w * val / top
    chance, same, best = r["pairs_chance"], r["pairs_same"], r["pairs_max"]
    cell(ax, x0, y, at(chance) - x0, 6, BASE)
    cell(ax, at(chance), y, at(same) - at(chance), 6, NUM)
    cell(ax, at(same), y, at(best) - at(same), 6, DEN)
    label(ax, (at(chance) + at(same)) / 2, y + 3, "além do acaso", color="white", weight="semibold", size=9)
    for val, t in ((chance, f"acaso\n{v['pairs_chance_1']}"), (same, f"obtido\n{v['pairs_same']}"), (best, f"máximo\n{v['pairs_max_1']}")):
        ax.plot([at(val)] * 2, [y - 1.2, y + 6], color=INK, lw=1)
        label(ax, at(val), y - 5, t, size=8.5)
    label(ax, 44, 23, "Pares de pontos que ficaram no mesmo grupo", color=QUIET, size=8.5)
    return fig


def nmi(v):
    fig, ax = canvas(88, 27)
    x0, w, h = 33, 15, 6
    for j, (c, m) in enumerate(GROUPS):
        ax.plot([x0 + w * (j + 0.5) - 6], [23.5], m, ms=5.5, color=c)
        label(ax, x0 + w * (j + 0.5) + 1.2, 23.5, f"grupo {j + 1}", color=QUIET, size=8.5)
    for i, row in enumerate(v["raw"]["table"]):
        label(ax, x0 - 2, 17 - i * h, f"rótulo {i + 1}", ha="right", color=QUIET, size=8.5)
        for j, n in enumerate(row):
            c = OUT if n == 0 else DEN if n < 3 else NUM
            cell(ax, x0 + w * j, 14 - i * h, w, h, c)
            label(ax, x0 + w * (j + 0.5), 17 - i * h, str(n), color=ink_on(c), weight="semibold", size=9.5)
    return fig


def clustering_panel(v):
    fig, ax = canvas(88, 50)
    for x, t, names in ((22, "Não: só os pontos", "Silhueta\nDavies-Bouldin\nCalinski-Harabasz"),
                        (66, "Sim: grupo × rótulo", "ARI\nNMI")):
        label(ax, x, 47.5, t, weight="semibold", size=9.5)
        label(ax, x, 6 if "\nD" in names else 7.8, names, size=9)
    scatter(ax, v, 12, 16.5, 3.5)
    at = scatter(ax, v, 56, 16.5, 3.5, truth=True, odd_ring=True)
    x, y = at(v["ex"]["clustering"]["points"][v["raw"]["odd"]])
    label(ax, x, y - 4.6, "P", weight="bold", size=9.5)
    ax.plot([44, 44], [2, 49], color=BASE, lw=0.8)
    return fig


# Page 7 ---------------------------------------------------------------------

def result_list(ax, x0, y, items, colors, w=9.5, h=8):
    for i, (t, c) in enumerate(zip(items, colors)):
        cell(ax, x0 + w * i, y, w, h, c)
        label(ax, x0 + w * (i + 0.5), y + h / 2, t, color=ink_on(c), weight="semibold", size=9.5)


def positions(ax, x0, y, w=9.5, n=5):
    for i in range(n):
        label(ax, x0 + w * (i + 0.5), y, f"{i + 1}º", color=QUIET, size=8.5)


def precision_at_k(v):
    q, k = v["ex"]["ranking"]["queries"][0], v["ex"]["ranking"]["k"]
    fig, ax = canvas(88, 27)
    x0, w = 14, 12
    positions(ax, x0, 21.5, w)
    colors = [OUT if i >= k else NUM if r else DEN for i, r in enumerate(q)]
    result_list(ax, x0, 8.5, ["✓" if r else "✗" for r in q], colors, w, 10)
    x = x0 + w * k
    ax.plot([x, x], [6.5, 24.5], color=INK, lw=1.3, ls=(0, (3, 2)))
    label(ax, x, 3.5, f"corte em k = {k}", weight="semibold", size=8.5)
    return fig


def mrr(v):
    fig, ax = canvas(88, 27)
    x0 = 17
    positions(ax, x0, 24)
    for i, q in enumerate(v["ex"]["ranking"]["queries"]):
        y, first = 12.5 - i * 10.5, q.index(1)
        label(ax, x0 - 2, y + 4, f"Busca {i + 1}", ha="right", size=9)
        result_list(ax, x0, y, ["✓" if r else "✗" for r in q], [NUM if j == first else OUT for j in range(5)])
        label(ax, x0 + 50, y + 4, f"1/{first + 1} = {number(1 / (first + 1))}", ha="left", weight="semibold", size=9)
    return fig


def map(v):
    fig, ax = canvas(88, 27)
    x0 = 17
    positions(ax, x0, 24)
    for i, q in enumerate(v["ex"]["ranking"]["queries"]):
        y, hits, items = 12.5 - i * 10.5, 0, []
        for j, r in enumerate(q, 1):
            hits += r
            items.append(number(hits / j) if r else "✗")
        label(ax, x0 - 2, y + 4, f"Busca {i + 1}", ha="right", size=9)
        result_list(ax, x0, y, items, [NUM if r else OUT for r in q])
        label(ax, x0 + 50, y + 4, f"AP {v[f'ap_{i + 1}']}", ha="left", weight="semibold", size=9)
    return fig


def ndcg(v):
    g, r = v["ex"]["ranking"]["gains"], v["raw"]
    fig, ax = canvas(88, 27)
    x0 = 17
    label(ax, x0 - 2, 24, "Peso", ha="right", color=QUIET, size=8.5)
    for i, d in enumerate(r["discount"]):
        label(ax, x0 + 9.5 * (i + 0.5), 24, number(d), color=QUIET, size=8.5)
    for i, (name, items, key) in enumerate((("Obtida", g, "dcg"), ("Ideal", sorted(g, reverse=True), "idcg"))):
        y = 12.5 - i * 10.5
        label(ax, x0 - 2, y + 4, name, ha="right", size=9)
        result_list(ax, x0, y, [str(n) for n in items], [NUM if name == "Obtida" else DEN] * 5)
        label(ax, x0 + 50, y + 4, f"DCG {v[key]}", ha="left", weight="semibold", size=9)
    return fig


def squares(ax, v, x0, y0, unit, shift):
    """Real area A and predicted area B with their overlap; `shift` moves B away."""
    d = v["ex"]["areas"]
    side, s = d["side"] * unit, d["shift"] * unit
    inner = side - s
    a, b = (x0, y0), (x0 + s + shift, y0 + s)
    for x, y in (a, b):
        ax.add_patch(plt.Rectangle((x, y), side, side, facecolor=DEN, linewidth=0))
    ax.add_patch(plt.Rectangle((a[0] + s, a[1] + s), inner, inner, facecolor=NUM, linewidth=0))
    ax.add_patch(plt.Rectangle(b, inner, inner, facecolor=NUM, linewidth=0))
    for x, y in (a, b):
        ax.add_patch(plt.Rectangle((x, y), side, side, fill=False, ec=INK, lw=0.9))
    return a, b, side, s, inner


def iou(v):
    fig, ax = canvas(88, 27)
    a, b, side, s, inner = squares(ax, v, 17, 1.5, 2.4, 0)
    label(ax, a[0] + s + inner / 2, a[1] + s + inner / 2, v["inter"], color="white", weight="bold", size=11)
    label(ax, a[0] - 2, a[1] + side / 2, "A", ha="right", weight="semibold", size=9.5)
    label(ax, b[0] + side + 2, b[1] + side / 2, "B", ha="left", weight="semibold", size=9.5)
    label(ax, 52, 17, f"em comum: {v['inter']}", ha="left", size=9)
    label(ax, 52, 10.5, f"total coberto: {v['union']}", ha="left", size=9)
    return fig


def dice(v):
    fig, ax = canvas(88, 27)
    a, b, side, s, inner = squares(ax, v, 17, 1.5, 2.4, 26)
    label(ax, a[0] + s + inner / 2, a[1] + s + inner / 2, v["inter"], color="white", weight="bold", size=11)
    label(ax, b[0] + inner / 2, b[1] + inner / 2, v["inter"], color="white", weight="bold", size=11)
    label(ax, a[0] - 2, a[1] + side / 2, f"A = {v['area']}", ha="right", weight="semibold", size=9)
    label(ax, b[0] + side + 2, b[1] + side / 2, f"B = {v['area']}", ha="left", weight="semibold", size=9)
    return fig


def save(lang, name, values, output):
    global TEXTS
    common.LANGUAGE = lang
    TEXTS = read("metrics.en.yaml")["figures"] if lang == "en" else None
    fig = globals()[name](values)
    fig.savefig(output, metadata={"Date": None}, transparent=True)
    plt.close(fig)


if __name__ == "__main__":
    lang, name, values, output = sys.argv[1:]
    save(lang, name, json.loads(Path(values).read_text(encoding="utf-8")), output)
