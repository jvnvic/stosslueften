"""Prints every number in writeup.tex that is computed rather than quoted from a document.

Run from anywhere, with the environment of ml/requirements.txt (pandas, numpy, scikit-learn):
    python docs/writeup/fakten.py

Sources: results/dataset_550/dataset_550.csv, ml/results/*.csv, and the runner branches
origin/hpc-status (run times) and origin/hpc-results (room air speed of the same-wall cases),
read with `git show` without checking anything out.
"""
import json
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[2]
LN10 = np.log(10)
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


def git_show(ref_path):
    return subprocess.run(["git", "-C", str(ROOT), "show", ref_path], capture_output=True, text=True, check=True).stdout


def head(title):
    print(f"\n=== {title} ===")


df_all = pd.read_csv(ROOT / "results/dataset_550/dataset_550.csv").set_index("case_id")
ok = df_all[df_all["status"] == "ok"]

# --- dataset ---------------------------------------------------------------------------------
head("Datensatz: Zeilen nach Layout und Status")
print(pd.crosstab(df_all["layout"], df_all["status"], margins=True))

head("Läufe: Fälle je Layout und Laufzeit (hpc-status)")
print(pd.crosstab(df_all["run_id"], df_all["layout"], margins=True))
status = json.loads(git_show("origin/hpc-status:status.json"))
for run in status["runs"]:
    start, end = (datetime.fromtimestamp(run[k]) for k in ("started", "finished"))
    print(f"{run['run_id']:16s} {start:%Y-%m-%d %H:%M} -> {end:%Y-%m-%d %H:%M} (local time of this PC), "
          f"{(run['finished'] - run['started']) / 3600:.1f} h, {run['total']} cases, "
          f"{run['slots']} cases at a time x {run['procs']} cores")
print("Note: train-a-v1 and train-a-turn-v1 were registered together and ran one after the other.")

head("Rechenzeit pro Fall in Minuten (runtime_s, B enthält die A-Stufen)")
print((ok.groupby("method")["runtime_s"].describe()[["count", "mean", "50%", "min", "max"]] / [1, 60, 60, 60, 60]).round(1))
median_min = ok.groupby("method")["runtime_s"].median() / 60
print("Faktor B/A (Median):", round(median_min["B"] / median_min["A"], 1))
v2_run = next(r for r in status["runs"] if r["run_id"] == "train-a-v2")
slot_minutes = (v2_run["finished"] - v2_run["started"]) / 60 * v2_run["slots"]
print(f"In der Zeit von train-a-v2 ({slot_minutes / 60 / v2_run['slots']:.1f} h, {v2_run['slots']} Fälle gleichzeitig) "
      f"wären bei der Median-Rechenzeit etwa {slot_minutes / median_min['B']:.0f} Gleichwand-Fälle (B) möglich gewesen")
n_per_layout = (df_all["layout"] == "opposite_walls").sum()
hours = n_per_layout * median_min["B"] / v2_run["slots"] / 60
print(f"{n_per_layout} Gleichwand-Fälle (so viele wie je anderes Layout) bräuchten bei der Median-Rechenzeit und "
      f"{v2_run['slots']} Fällen gleichzeitig etwa {hours:.0f} h = {hours / 24:.1f} Tage "
      f"(Methode A: {n_per_layout * median_min['A'] / v2_run['slots'] / 60:.0f} h)")

head("Gitterzellen (n_cells)")
print(ok["n_cells"].describe()[["mean", "min", "max"]].round(0))

head("Fenster in den ok-Zeilen")
print(pd.concat([ok["window1_mode"], ok["window2_mode"]]).value_counts())

head("Je Layout (ok-Zeilen): t90 erreicht, tau, Frischluft nach 600 s, Luftdurchsatz")
by_layout = ok.groupby("layout").agg(
    n=("tau_s", "size"),
    t90_reached=("t90_s", lambda s: s.notna().sum()),
    tau_median=("tau_s", "median"),
    fresh_600_mean=("fresh_frac_600s", "mean"),
    airflow_median=("airflow_m3h", "median"),
)
by_layout["t90_reached_share"] = by_layout["t90_reached"] / by_layout["n"]
print(by_layout.round(3))
other = ok[ok["layout"] != "same_wall"]
print("verschiedene Wände zusammen: tau median", round(other["tau_s"].median(), 1),
      "| Frischluft 600 s mean", round(other["fresh_frac_600s"].mean(), 3))
print("ok-Zeilen ohne t90:", ok["t90_s"].isna().sum())

head("t90 / tau in den ok-Zeilen mit t90")
ratio = (ok["t90_s"] / ok["tau_s"]).dropna()
print(f"min {ratio.min():.2f}, median {ratio.median():.2f}, max {ratio.max():.2f}, ln(10) = {LN10:.3f}")

head("Wind-Exponent: Steigung von log(tau) über log(Windgeschwindigkeit) je Layout")
for layout, g in ok.groupby("layout"):
    print(f"{layout:15s} {np.polyfit(np.log(g['wind_speed_ms']), np.log(g['tau_s']), 1)[0]:.2f}")

# --- same-wall cases -------------------------------------------------------------------------
head("Gleichwand: Methode A gegen B (tau), 41 ok-Fälle")
same = ok[ok["layout"] == "same_wall"]
a_vs_b = 100 * (same["steady_tau_s"] / same["tau_s"] - 1)
print(f"A relativ zu B: min {a_vs_b.min():+.1f} %, median {a_vs_b.median():+.1f} %, max {a_vs_b.max():+.1f} %; "
      f"innerhalb -10...+15 %: {a_vs_b.between(-10, 15).sum()} von {len(a_vs_b)}; A langsamer: {(a_vs_b > 0).sum()}")

head("Gleichwand: mittlere Luftgeschwindigkeit im Raum (stationäre Strömung), hpc-results")
speeds = {}
for case_id in df_all.index[df_all["layout"] == "same_wall"]:
    run = case_id.rsplit("_", 1)[0]
    summary = json.loads(git_show(f"origin/hpc-results:results/{run}/{case_id}/summary.json"))
    speeds[case_id] = summary["room_mean_speed_ms"]
speeds = pd.Series(speeds)
failed = df_all.loc[speeds.index, "status"] == "failed"
print(f"failed (n={failed.sum()}): {speeds[failed].min():.3f} ... {speeds[failed].max():.3f} m/s")
print(f"ok     (n={(~failed).sum()}): {speeds[~failed].min():.3f} ... {speeds[~failed].max():.3f} m/s")
print("Die 9 langsamsten sind genau die 9 failed:", set(speeds.nsmallest(9).index) == set(speeds.index[failed]))
print("failed: Windgeschwindigkeit", df_all.loc[failed[failed].index, "wind_speed_ms"].min(), "...",
      df_all.loc[failed[failed].index, "wind_speed_ms"].max(), "m/s; mit mind. einem gekippten Fenster:",
      ((df_all.loc[failed[failed].index, ["window1_mode", "window2_mode"]] == "tilt").any(axis=1)).sum())

# --- ML ----------------------------------------------------------------------------------------
head("ML: gemeinsamer Split (wie in ml/v0_base.ipynb, Abschnitt 3)")
strata = ok["layout"] + " / " + np.where(ok["t90_s"].notna(), "reached", "not reached")
train_df, test_df = train_test_split(ok, test_size=0.2, random_state=42, stratify=strata)
for name, d in [("Training", train_df), ("Test", test_df)]:
    print(f"{name}: {len(d)} Fälle, davon mit t90 {d['t90_s'].notna().sum()}, Gleichwand {(d['layout'] == 'same_wall').sum()}")
both = train_df[train_df["t90_s"].notna()]
print(f"t90 aus simuliertem tau (Trainingsfälle mit t90): MAE {mean_absolute_error(both['t90_s'], LN10 * both['tau_s']):.1f} s")

head("ML: Versionen, t90 auf den Testfällen mit t90 (ml/results/<version>.csv)")
versions = ["v0_base", "v1_tau", "v2_log_wind", "v3_cv_tuning", "v4_ensembles", "v5_no_same_wall"]
scores = pd.concat([pd.read_csv(ROOT / f"ml/results/{v}.csv") for v in versions])
print(scores[["version", "model", "MAE [s]", "RMSE [s]", "R²", "n_train", "n_test"]].round(3).to_string(index=False))

head("ML: Kreuzvalidierung v4 und v5 (MAE von log(tau))")
for v in ["v4_ensembles", "v5_no_same_wall"]:
    cv = pd.read_csv(ROOT / f"ml/results/{v}_cv.csv")
    cv["typischer tau-Fehler"] = (np.exp(cv["CV MAE"]) - 1).map("{:.0%}".format)
    print(v); print(cv[["model", "training MAE", "CV MAE", "CV MAE std", "CV R²", "typischer tau-Fehler"]].round(3).to_string(index=False))

head("ML: v4 Residuen von log(tau) je Layout (alle 109 Testfälle)")
v4 = pd.read_csv(ROOT / "ml/results/v4_ensembles_test_predictions.csv", index_col="case_id")
residual = np.log(v4["tau_s simulated"]) - np.log(v4["tau GradientBoosting"])
print(residual.groupby(df_all.loc[residual.index, "layout"]).agg(["mean", "std", "size"]).round(2))
print("größte |Residuen|:", residual.abs().nlargest(3).round(2).to_dict())

head("ML: v4 und v5 auf denselben 101 Testfällen (verschiedene Wände)")
v5 = pd.read_csv(ROOT / "ml/results/v5_no_same_wall_test_predictions.csv", index_col="case_id")
v4s = v4.loc[v5.index]
has_t90 = v5["t90_s simulated"].notna()
for name, tau, t90 in [("v4", v4s["tau GradientBoosting"], v4s["t90 GradientBoosting"]),
                       ("v5", v5["tau GradientBoosting"], v5["t90 GradientBoosting"])]:
    log_true = np.log(v5["tau_s simulated"])
    print(f"{name}: MAE log(tau) {mean_absolute_error(log_true, np.log(tau)):.3f}, "
          f"t90 MAE {mean_absolute_error(v5['t90_s simulated'][has_t90], t90[has_t90]):.1f} s, "
          f"t90 R² {r2_score(v5['t90_s simulated'][has_t90], t90[has_t90]):.3f}, "
          f"langsame gefunden {(t90[~has_t90] > 600).sum()} von {(~has_t90).sum()}, "
          f"Fehlalarme {(t90[has_t90] > 600).sum()} von {has_t90.sum()}")
