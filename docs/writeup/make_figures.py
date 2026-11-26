"""Makes the figures in docs/writeup/figures/ that are not taken directly from docs/images or ml/images.

Run with the environment of ml/requirements.txt:   python docs/writeup/make_figures.py

- tau_layout.png: new plot of τ per layout from results/dataset_550/dataset_550.csv (ok rows).
- v4_cv.png, v4_residuals.png: copied from the saved outputs of ml/v4_ensembles.ipynb, unchanged
  (no new calculation).
"""
import base64
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figures"

# Colours and markers per layout, as in the model notebooks (ml/v0_base.ipynb)
LAYOUTS = [
    ("opposite_walls", "gegenüberliegend", "#2a78d6", "o"),
    ("adjacent_walls", "übereck", "#eb6834", "s"),
    ("same_wall", "gleiche Wand", "#1baf7a", "^"),
]
INK_2, MUTED, GRID = "#52514e", "#898781", "#e1e0d9"


def tau_by_layout():
    df = pd.read_csv(ROOT / "results/dataset_550/dataset_550.csv")
    ok = df[df["status"] == "ok"]
    rng = np.random.default_rng(0)  # only for the horizontal jitter of the points

    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    for i, (layout, label, color, marker) in enumerate(LAYOUTS):
        tau = ok.loc[ok["layout"] == layout, "tau_s"]
        ax.boxplot(tau, positions=[i], widths=0.5, showfliers=False, whis=(0, 100),
                   medianprops=dict(color="#0b0b0b", linewidth=1.5),
                   boxprops=dict(color=MUTED), whiskerprops=dict(color=MUTED), capprops=dict(color=MUTED))
        ax.scatter(i + rng.uniform(-0.18, 0.18, len(tau)), tau, s=12, color=color, marker=marker,
                   alpha=0.55, edgecolor="none", zorder=3)
        reached = ok.loc[ok["layout"] == layout, "t90_s"].notna().mean()
        ax.text(i, 4200, f"Median {tau.median():.0f} s\n{100 * reached:.0f} % erreichen t90", ha="center", va="top",
                fontsize=8, color=INK_2)

    tau_600 = 600 / np.log(10)  # τ at which t90 = 600 s
    ax.axhline(tau_600, color=MUTED, linewidth=0.9, linestyle="--", zorder=1)
    ax.text(1.5, tau_600 * 1.07, f"τ ≈ {tau_600:.0f} s\n≙ t90 = 600 s", ha="center", va="bottom",
            fontsize=7.5, color=INK_2, linespacing=1.1)

    ax.set_yscale("log")
    ax.set_ylim(10, 4500)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}"))
    ax.set_xlim(-0.6, 2.6)
    ax.set_xticks(range(len(LAYOUTS)), [f"{label}\n(n = {(ok['layout'] == layout).sum()})"
                                        for layout, label, _, _ in LAYOUTS])
    ax.set_ylabel("Zeitkonstante τ [s] (log. Skala)")
    ax.grid(axis="y", color=GRID, linewidth=0.6, which="major")
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "tau_layout.png", dpi=200)
    plt.close(fig)
    print("wrote", OUT / "tau_layout.png")


def notebook_figure(notebook, cell_start, name):
    """Saves the PNG output of the code cell whose source starts with `cell_start`."""
    nb = json.loads((ROOT / notebook).read_text())
    cells = [c for c in nb["cells"] if c["cell_type"] == "code" and "".join(c["source"]).startswith(cell_start)]
    assert len(cells) == 1, cell_start
    images = [o["data"]["image/png"] for o in cells[0]["outputs"] if "image/png" in o.get("data", {})]
    assert len(images) == 1, cell_start
    (OUT / name).write_bytes(base64.b64decode(images[0]))
    print("wrote", OUT / name, "from", notebook)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    tau_by_layout()
    notebook_figure("ml/v4_ensembles.ipynb", "tuned = comparison", "v4_cv.png")
    notebook_figure("ml/v4_ensembles.ipynb", "residuals = y_test - y_pred", "v4_residuals.png")
    notebook_figure("ml/v5_no_same_wall.ipynb", "residuals = y_test - y_pred", "v5_residuals.png")
