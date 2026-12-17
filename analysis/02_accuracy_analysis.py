#!/usr/bin/env python3
"""
02_accuracy_analysis.py
-----------------------
Produce Figure 2: Bland-Altman bias and limits of agreement by reference
standard (studies reporting both; groups are not compared).

Outputs:
  ../figures/fig2_accuracy.pdf
  ../figures/fig2_accuracy.png
"""

import os, pathlib
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
from matplotlib.patches import FancyBboxPatch
matplotlib.rcParams["font.family"] = "DejaVu Sans"
matplotlib.rcParams["pdf.fonttype"] = 42  # TrueType for journal submission

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FIGURES = ROOT / "figures"
FIGURES.mkdir(exist_ok=True)

# ── Load data ────────────────────────────────────────────────────────
acc = pd.read_csv(DATA / "accuracy_studies.csv")
dev = pd.read_csv(DATA / "device_characteristics.csv")

# Merge device names and categories
acc_full = acc.merge(dev[["device_id", "device_name", "category"]], on="device_id", how="left")

# ══════════════════════════════════════════════════════════════════════
# Figure 2: Bland-Altman forest-style plot
# ══════════════════════════════════════════════════════════════════════

fig, ax1 = plt.subplots(1, 1, figsize=(8, 6))

# ─────────────────────────────────────────────────────────────────────
# Panel A: Forest-style Bland-Altman plot
# ─────────────────────────────────────────────────────────────────────
# Include all studies that have at least a bias value
ba_data = acc_full.copy()
ba_data["bias_bpm"] = pd.to_numeric(ba_data["bias_bpm"], errors="coerce")
ba_data["loa_lower_bpm"] = pd.to_numeric(ba_data["loa_lower_bpm"], errors="coerce")
ba_data["loa_upper_bpm"] = pd.to_numeric(ba_data["loa_upper_bpm"], errors="coerce")
# Keep rows with at least bias
ba_data = ba_data.dropna(subset=["bias_bpm"]).copy()

# Device-name fallback map for accuracy studies whose device_id is a placeholder
# or NA (i.e., devices not represented as a row in device_characteristics.csv).
# Keys correspond to (study_id) → (device_name, category).
fallback_map = {
    "ACC03": ("Nellcor CNRRS",                "Pulse oximetry derived"),  # Bergese 2017 — Medtronic Nellcor pulse-ox-derived RR (not Masimo Rad-G)
    "ACC10": ("IPG (impedance pneumography)", "Bedside monitor (impedance)"),  # van Loon 2018 — generic IPG, not specifically PVM-4000
    "ACC11": ("Telemetry impedance (generic)", "Bedside monitor (impedance)"),  # Lee 2024 — ED telemetry monitor
}
for sid, (devname, cat) in fallback_map.items():
    mask = ba_data["study_id"] == sid
    ba_data.loc[mask, "device_name"] = devname
    ba_data.loc[mask, "category"] = cat

ba_data["device_name"] = ba_data["device_name"].fillna("Unspecified device")
ba_data["category"] = ba_data["category"].fillna("Bedside monitor (impedance)")
ba_data["label"] = (ba_data["device_name"].str.replace(r"\s*\(.*?\)", "", regex=True)
                    + "\n" + ba_data["first_author"] + " " + ba_data["year"].astype(str))

# R2: plot only studies reporting both bias and limits of agreement. Subbe
# et al. (ACC07) reported limits inconsistent with the bias; it stays in
# Table 2 but is not plotted. Rows are grouped by reference standard and LoA
# level and are not sorted by accuracy; the groups are not to be compared.
ba_data = ba_data.dropna(subset=["loa_lower_bpm", "loa_upper_bpm"]).copy()


def reference_group(ref):
    ref = str(ref).lower()
    if "capnograph" in ref:
        return "capnography"
    if "inductance" in ref:
        return "respiratory inductance plethysmography"
    if "ecg" in ref:
        return "ECG-derived RR"
    raise ValueError(f"Unmapped reference standard: {ref}")


ba_data["ref_group"] = ba_data["reference_standard"].map(reference_group)
ba_data["loa_level"] = np.where(
    ba_data["notes"].astype(str).str.contains("98.9% LoA"), "98.9%", "95%")
BLOCKS = [("capnography", "95%"), ("capnography", "98.9%"),
          ("respiratory inductance plethysmography", "95%"),
          ("ECG-derived RR", "95%")]
blocks = []
for grp, lvl in BLOCKS:
    sub = ba_data[(ba_data["ref_group"] == grp) & (ba_data["loa_level"] == lvl)]
    if len(sub):
        blocks.append((grp, lvl, sub.sort_values("year", kind="stable")))
assert sum(len(b[2]) for b in blocks) == len(ba_data), "unassigned study"

colors = {
    "Pulse oximetry derived": "#2196F3",
    "Pulse oximetry derived + notification system": "#1565C0",
    "Bedside monitor (impedance)": "#FF9800",
    "Capnography": "#4CAF50",
    "Non-contact (under-mattress)": "#9C27B0",
    "Non-contact (radar)": "#E91E63",
    "Wearable patch": "#00BCD4",
    "Wearable chest belt": "#795548",
}

# Layout from the top: a header row for each block, then its studies.
y = 0.0
ticks, ticklabels = [], []
prev_grp = None
for grp, lvl, sub in blocks:
    if prev_grp is not None:
        y -= 0.5  # extra space between blocks
        ax1.axhline(y + 0.25, color="black" if grp != prev_grp else "gray",
                    linewidth=0.8 if grp != prev_grp else 0.5,
                    linestyle="-" if grp != prev_grp else ":", alpha=0.6)
    ax1.text(-14.8, y, f"Reference: {grp} ({lvl} LoA)", va="center",
             ha="left", fontsize=8, fontweight="bold", zorder=6,
             bbox=dict(facecolor="white", edgecolor="none", pad=1.0))
    y -= 1.0
    for _, row in sub.iterrows():
        color = colors.get(row["category"], "#666666")
        ax1.barh(y, row["loa_upper_bpm"] - row["loa_lower_bpm"],
                 left=row["loa_lower_bpm"], height=0.55,
                 color=color, alpha=0.25, edgecolor=color, linewidth=1.0)
        ax1.plot(row["bias_bpm"], y, "o", color=color, markersize=9, zorder=5)
        annotation = (f'Bias {row["bias_bpm"]:.1f}, {lvl} LoA '
                      f'[{row["loa_lower_bpm"]:.1f}, {row["loa_upper_bpm"]:.1f}]')
        ax1.text(row["loa_upper_bpm"] + 0.3, y, annotation,
                 va="center", fontsize=7, color=color)
        ticks.append(y)
        ticklabels.append(row["label"])
        y -= 1.0
    prev_grp = grp

ax1.set_yticks(ticks)
ax1.set_yticklabels(ticklabels, fontsize=8)
ax1.set_ylim(y + 0.4, 0.6)
ax1.axvline(0, color="black", linestyle="--", linewidth=0.8, alpha=0.5)
ax1.set_xlabel("Bias and limits of agreement (breaths/min)", fontsize=9)
# Title removed per JCMC requirements (no chart titles inside figures)
ax1.set_xlim(-15, 13)  # include the full reported LoA of every study
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)


plt.tight_layout(rect=[0, 0, 1, 0.95])
fig.savefig(FIGURES / "fig2_accuracy.pdf", dpi=300, bbox_inches="tight")
fig.savefig(FIGURES / "fig2_accuracy.png", dpi=300, bbox_inches="tight")
plt.close()
print(f"Figure 2 saved to {FIGURES}")
print(f"  {len(ba_data)} studies with bias and limits of agreement plotted")

if __name__ == "__main__":
    print("\n=== 02_accuracy_analysis.py complete ===")
