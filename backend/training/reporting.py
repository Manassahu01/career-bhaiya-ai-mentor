"""Charts saved to assets/ for the README and the notebook."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import auc as area_under, roc_curve

PALETTE = {"Logistic Regression": "#1b9e77", "Decision Tree": "#d95f02",
           "Random Forest": "#7570b3", "Gradient Boosting": "#e7298a"}
TITLES = {"full": "Full model (with exam score)", "early": "Early-warning model (no exam score)"}


def _style():
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.alpha": .25, "font.size": 10})


def plot_model_comparison(tables: dict, path: Path):
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharex=True)
    for ax, (variant, table) in zip(axes, tables.items()):
        order = table.sort_values("cv_roc_auc")
        ax.barh(order["model"], order["cv_roc_auc"], xerr=order["cv_roc_auc_std"],
                color=[PALETTE[m] for m in order["model"]], alpha=.9)
        for y, v in enumerate(order["cv_roc_auc"]):
            ax.text(v + .003, y, f"{v:.3f}", va="center", fontsize=9)
        ax.set_xlim(.75, .97)
        ax.set_title(TITLES[variant], fontsize=11)
        ax.set_xlabel("Cross-validated ROC-AUC (higher is better)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_roc(y_test, probas: dict, path: Path):
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, (variant, curves) in zip(axes, probas.items()):
        for name, proba in curves.items():
            fpr, tpr, _ = roc_curve(y_test, proba)
            auc = area_under(fpr, tpr)
            ax.plot(fpr, tpr, color=PALETTE[name], lw=2, label=f"{name} ({auc:.3f})")
        ax.plot([0, 1], [0, 1], "--", color="grey", lw=1)
        ax.set_title(TITLES[variant], fontsize=11)
        ax.set_xlabel("False positive rate")
        ax.legend(loc="lower right", fontsize=8.5)
    axes[0].set_ylabel("True positive rate")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_confusion(matrices: dict, path: Path):
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    for ax, (variant, cm) in zip(axes, matrices.items()):
        cm = np.array(cm)
        ax.imshow(cm, cmap="Blues")
        ax.grid(False)
        for (i, j), v in np.ndenumerate(cm):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=14,
                    color="white" if v > cm.max() / 2 else "black")
        ax.set_xticks([0, 1], ["Not placed", "Placed"])
        ax.set_yticks([0, 1], ["Not placed", "Placed"])
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
        ax.set_title(TITLES[variant], fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_importance(importances: dict, path: Path):
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharex=True)
    for ax, (variant, items) in zip(axes, importances.items()):
        items = sorted(items, key=lambda d: d["importance"])
        ax.barh([d["feature"] for d in items], [d["importance"] for d in items], color="#2a7f9e")
        ax.set_title(TITLES[variant], fontsize=11)
        ax.set_xlabel("Drop in ROC-AUC when the feature is shuffled")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ----------------------------------------------------------------- Phase 2 charts
def plot_model_comparison_ci(reports: dict, path: Path):
    """Top: selection metric (CV log loss, lower is better). Bottom: test ROC-AUC with 95% bootstrap CI."""
    _style()
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.4))
    for col, (variant, report) in enumerate(reports.items()):
        rows = sorted(report["selection"]["rows"], key=lambda r: r["cv_log_loss"], reverse=True)
        ax = axes[0, col]
        ax.barh([r["model"] for r in rows], [r["cv_log_loss"] for r in rows],
                xerr=[r["cv_log_loss_fold_sd"] for r in rows], color=[PALETTE[r["model"]] for r in rows], alpha=.9)
        for y, r in enumerate(rows):   # value label sits to the right of the whisker end, so they cannot collide
            ax.text(r["cv_log_loss"] + r["cv_log_loss_fold_sd"] + .006, y, f"{r['cv_log_loss']:.3f}", va="center", fontsize=9)
        ax.set_xlim(0, max(r["cv_log_loss"] + r["cv_log_loss_fold_sd"] for r in rows) + .07)
        ax.set_title(TITLES[variant], fontsize=11)
        ax.set_xlabel("CV log loss, training rows (lower is better)\nwhiskers = SD across folds (not a confidence interval)", fontsize=9)
        fam = report["test"]["families_at_default_threshold"]
        ax = axes[1, col]
        names = [r["model"] for r in rows]
        est = [fam[n]["roc_auc"]["estimate"] for n in names]
        lo = [fam[n]["roc_auc"]["estimate"] - fam[n]["roc_auc"]["ci95"][0] for n in names]
        hi = [fam[n]["roc_auc"]["ci95"][1] - fam[n]["roc_auc"]["estimate"] for n in names]
        ax.barh(names, est, xerr=[lo, hi], color=[PALETTE[n] for n in names], alpha=.9)
        ax.set_xlim(.8, 1.0)
        ax.set_xlabel("Test ROC-AUC with 95% bootstrap interval\n(synthetic demo data)", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_calibration(reports: dict, path: Path):
    """Reliability diagrams on the test set (equal-frequency bins) for the deployed model."""
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, (variant, report) in zip(axes, reports.items()):
        d = report["test"]["deployed"]
        bins = d["reliability_bins"]
        ax.plot([0, 1], [0, 1], "--", color="grey", lw=1, label="perfect calibration")
        ax.plot([b["mean_predicted"] for b in bins], [b["observed_rate"] for b in bins], "o-",
                color="#1b9e77", lw=2, label=f"{report['selection']['selected']} (deployed)")
        ax.set_title(f"{TITLES[variant]}\nECE {d['ece']['estimate']:.3f} (chance level about {d['ece_perfect_calibration']['mean']:.3f}), "
                     f"Brier {d['brier']['estimate']:.3f} vs {d['prevalence_reference']['brier']:.3f} baseline", fontsize=9.5)
        ax.set_xlabel("Mean predicted probability (10 equal-frequency bins)")
        ax.legend(loc="upper left", fontsize=8.5)
    axes[0].set_ylabel("Observed share placed")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_threshold_tradeoffs(reports: dict, path: Path):
    """Training out-of-fold trade-offs across thresholds (the data thresholds are chosen on)."""
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, (variant, report) in zip(axes, reports.items()):
        rows = report["threshold"]["oof_table"]
        t = [r["threshold"] for r in rows]
        for key, label, color in [("precision", "Precision (Placed)", "#d95f02"), ("recall", "Recall (Placed)", "#1b9e77"),
                                  ("specificity", "Specificity (Not placed caught)", "#7570b3"),
                                  ("flagged_placed", "Share predicted Placed", "#666666")]:
            ax.plot(t, [r[key] for r in rows], lw=2, label=label, color=color,
                    ls="--" if key == "flagged_placed" else "-")
        ax.axvline(report["threshold"]["value"], color="black", lw=1, ls=":")
        ax.set_title(TITLES[variant] + f"\nselected threshold {report['threshold']['value']:.2f} (dotted)", fontsize=10)
        ax.set_xlabel("Decision threshold (training out-of-fold predictions)")
        ax.legend(fontsize=8, loc="lower center")
    axes[0].set_ylabel("Rate")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_fairness_intervals(report: dict, path) -> None:
    """True- and false-positive rates by group with Wilson intervals, for both evidence sets.

    Filled markers: training out-of-fold rows (larger n). Hollow markers: held-out test rows.
    A trailing * marks a group with fewer than 100 students/positives/negatives on the test split.
    """
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(12, 7.2), sharey="row")
    for col, (variant, V) in enumerate(report["variants"].items()):
        for row, (metric, title) in enumerate((("true_positive_rate", "True-positive rate (placed students labelled Placed)"),
                                               ("false_positive_rate", "False-positive rate (not-placed students labelled Placed)"))):
            ax = axes[row][col]
            names = [g["group"] for g in V["held_out_test"]["gender"]["groups"]] + [g["group"] for g in V["held_out_test"]["branch"]["groups"]]
            dims = ["gender"] * len(V["held_out_test"]["gender"]["groups"]) + ["branch"] * len(V["held_out_test"]["branch"]["groups"])
            for k, (name, dim) in enumerate(zip(names, dims)):
                for key, off, filled, color in (("training_out_of_fold", 0.17, True, "#1b9e77"), ("held_out_test", -0.17, False, "#7570b3")):
                    g = next(x for x in V[key][dim]["groups"] if x["group"] == name)
                    b = g[metric]
                    if b["estimate"] is None:
                        continue
                    ax.errorbar(b["estimate"], k + off, xerr=[[b["estimate"] - b["ci95"][0]], [b["ci95"][1] - b["estimate"]]], fmt="o", ms=6,
                                mfc=color if filled else "white", mec=color, color=color, capsize=2, lw=1.2)
            small = {g["group"] for dim in ("gender", "branch") for g in V["held_out_test"][dim]["groups"] if g["status"] != "adequate"}
            ax.set_yticks(range(len(names)))
            ax.set_yticklabels([n + (" *" if n in small else "") for n in names], fontsize=9)
            ax.invert_yaxis()
            ax.axhline(len(V["held_out_test"]["gender"]["groups"]) - 0.5, color="#bbbbbb", lw=0.8)
            ax.set_xlim(0, 1 if metric == "true_positive_rate" else 0.7)
            ax.grid(axis="x", alpha=0.3)
            ax.set_title(("Full model" if variant == "full" else "Early-warning model") + "\n" + title, fontsize=10)
            if row == 1:
                ax.set_xlabel("rate with 95% Wilson interval", fontsize=9)
    axes[0][0].plot([], [], "o", mfc="#1b9e77", mec="#1b9e77", label="training out-of-fold rows")
    axes[0][0].plot([], [], "o", mfc="white", mec="#7570b3", label="held-out test rows")
    axes[0][0].legend(loc="lower left", fontsize=8)
    fig.suptitle("Synthetic demo data: wide intervals mean the groups cannot be told apart; * = small or too-small group on the test split", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(path, dpi=150)
    plt.close(fig)
