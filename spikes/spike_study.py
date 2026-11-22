"""The spike study (part 3): what do the local PM10 spikes do to a next-day forecast?

Reads:
  data/pm10_spikes.csv          the spike list (made by data/find_spikes.py)
  data/model_table.csv          the table every model reads
  results/*_predictions.csv     one file per model, with the columns station_id, day and prediction

Three questions. Everything is saved in the results folder.

  1. When and where do the spikes happen?
       fig_spike_rule.png          every station-day against the two lines of the spike rule
       fig_spike_map.png           station by day, with the local spikes marked
       fig_spike_examples.png      the three biggest events: one station against all the others
       spike_runs.csv              every spike as a run of days, with the day before and the day after

  2. What do they do to the scores?
       spike_scores.csv            every model, scored on all rows, on each kind of row,
                                   and on all rows without the spike rows
       fig_spike_error_share.png   the share of the rows against the share of the squared error

  3. Does the day before give a warning?      printed below, numbers in spike_runs.csv

The three kinds of row in the model table:
  spike rows        today or tomorrow is a local spike at that station
  other high rows   no local spike, but PM10 is above 150 today or tomorrow
  normal rows       everything else

Tomorrow's spike flag is used here only to sort the rows AFTER the predictions are made.
It is never given to a model.

Run:   python spike_study.py     (needs pandas and matplotlib; run models/baseline.py first)
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")                            # draw into files, no window needed
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

HERE = Path(__file__).parent                     # the folder this script is in
DATA = HERE.parent / "data"
RESULTS = HERE.parent / "results"

HIGH = 150                                       # a high PM10 day: above this
SPIKE = 3                                        # the cut-off of the spike rule
ONE_DAY = pd.Timedelta(days=1)
KINDS = ["spike rows", "other high rows", "normal rows"]

# ---- colors and text sizes of the figures
INK, INK_2, MUTED = "#0b0b0b", "#52514e", "#898781"          # text: main, secondary, axis labels
GRID, AXIS, SURFACE = "#e1e0d9", "#c3c2b7", "#ffffff"
BLUE, GRAY, ORANGE = "#2a78d6", "#c3c2b7", "#eb6834"         # the point, the context, the marker on the map
LIGHT_BLUE, DARK_BLUE = "#86b6ef", "#0d366b"                 # with BLUE: three steps of one blue, light to dark
BLUES = ["#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7", "#3987e5",
         "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281", "#0d366b"]
plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK_2, "axes.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.facecolor": SURFACE,
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK_2, "ytick.labelcolor": INK_2,
    "grid.color": GRID, "grid.linewidth": 0.8, "figure.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "legend.frameon": False,
})


def short(station):
    """'E11+Road-380574' -> 'E11 Road'."""
    return station.split("-")[0].replace("+", " ")


def score(rows):
    """MAE, RMSE and the sum of the squared misses of some rows."""
    miss = rows["pm10_tomorrow"] - rows["prediction"]
    return miss.abs().mean(), (miss ** 2).mean() ** 0.5, (miss ** 2).sum()


def save(fig, name):
    fig.savefig(RESULTS / name, dpi=200, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print("saved", name)


# =====================================================================================================
# Read the data, and sort the rows of the model table into the three kinds
# =====================================================================================================
spikes = pd.read_csv(DATA / "pm10_spikes.csv", parse_dates=["day"])
table = pd.read_csv(DATA / "model_table.csv", parse_dates=["day"])
spikes["name"] = spikes["station"].map(short)
by_key = spikes.set_index(["station_id", "day"])             # look up one station on one day

local = spikes[spikes["local_spike"]]
spike_days = set(zip(local["station_id"], local["day"]))
table["spike_today"] = [(s, d) in spike_days for s, d in zip(table["station_id"], table["day"])]
table["spike_tomorrow"] = [(s, d + ONE_DAY) in spike_days for s, d in zip(table["station_id"], table["day"])]
table["kind"] = "normal rows"
table.loc[(table["pm10_today"] > HIGH) | (table["pm10_tomorrow"] > HIGH), "kind"] = "other high rows"
table.loc[table["spike_today"] | table["spike_tomorrow"], "kind"] = "spike rows"

print("QUESTION 1. When and where?")
high = spikes[spikes["high_day"]]
print(f"  station-days in the spike list: {len(spikes)} on {spikes['day'].nunique()} days")
print(f"  high days (above {HIGH}): {len(high)} ({len(high) / len(spikes) * 100:.1f}%)")
print(f"  local spikes: {len(local)} ({len(local) / len(spikes) * 100:.1f}%) at {local['station_id'].nunique()} stations")
print("  local spikes per station:", local.groupby("name").size().sort_values(ascending=False, kind="stable").to_dict())

# =====================================================================================================
# Every spike as a run of days, with the day before and the day after
# =====================================================================================================
runs = []
for station_id, days in local.sort_values("day").groupby("station_id")["day"]:
    days = list(days)
    start = 0
    for i in range(1, len(days) + 1):
        if i == len(days) or days[i] - days[i - 1] != ONE_DAY:       # the run ends here
            first, last = days[start], days[i - 1]
            inside = local[(local["station_id"] == station_id) & (local["day"] >= first) & (local["day"] <= last)]
            before, after = (station_id, first - ONE_DAY), (station_id, last + ONE_DAY)
            runs.append({
                "station": inside["name"].iloc[0], "first_day": first.date(), "last_day": last.date(), "days": len(inside),
                "peak_pm10": inside["pm10"].max(), "peak_times_usual": inside["times_usual"].max(),
                "pm10_day_before": by_key["pm10"].get(before), "times_usual_day_before": by_key["times_usual"].get(before),
                "pm10_day_after": by_key["pm10"].get(after), "times_usual_day_after": by_key["times_usual"].get(after),
            })
            start = i
runs = pd.DataFrame(runs).sort_values("first_day").reset_index(drop=True)
runs.to_csv(RESULTS / "spike_runs.csv", index=False)
print(f"  the {len(local)} spike days form {len(runs)} runs; days per run:", runs["days"].value_counts().sort_index().to_dict())
print("saved spike_runs.csv")

# =====================================================================================================
# Score every model: all rows, each kind of row, and all rows without the spike rows
# =====================================================================================================
print("\nQUESTION 2. What do the spikes do to the scores?")
print("  rows of the model table:", table["kind"].value_counts().reindex(KINDS).to_dict())
files = sorted(RESULTS.glob("*_predictions.csv"))
if not files:
    raise SystemExit("No predictions in the results folder yet. Run models/baseline.py first.")
lines = []
for file in files:
    model = file.name.replace("_predictions.csv", "")
    predictions = pd.read_csv(file, parse_dates=["day"])[["station_id", "day", "prediction"]]
    rows = table.merge(predictions, on=["station_id", "day"])
    for split in ["train", "validation", "test", "all"]:
        part = rows if split == "all" else rows[rows["split"] == split]
        if part.empty:
            continue
        total_squared = score(part)[2]
        groups = {"all rows": part}
        for kind in KINDS:
            groups[kind] = part[part["kind"] == kind]
        groups["all rows without spike rows"] = part[part["kind"] != "spike rows"]
        for name, group in groups.items():
            if group.empty:
                continue
            mae, rmse, squared = score(group)
            lines.append({"model": model, "split": split, "rows_scored": name, "rows": len(group),
                          "share_of_rows": round(len(group) / len(part), 4), "mae": round(mae, 2), "rmse": round(rmse, 2),
                          "share_of_squared_error": round(squared / total_squared, 4)})
scores = pd.DataFrame(lines)
scores.to_csv(RESULTS / "spike_scores.csv", index=False)
print("saved spike_scores.csv")

wide = scores[scores["rows_scored"].isin(["all rows", "all rows without spike rows"])]
wide = wide.pivot(index=["model", "split"], columns="rows_scored", values=["mae", "rmse"])
print(wide.reindex(["train", "validation", "test", "all"], level="split").to_string())

print("\n  which model has the lowest RMSE?")
for split in ["train", "validation", "test"]:
    answer = []
    for name in ["all rows", "all rows without spike rows"]:
        one = scores[(scores["split"] == split) & (scores["rows_scored"] == name)].sort_values("rmse")
        if not one.empty:
            answer.append(f"{name}: {one['model'].iloc[0]} ({one['rmse'].iloc[0]:.2f})")
    print(f"  {split:<11}", " | ".join(answer))

# =====================================================================================================
# Does the day before give a warning?
# =====================================================================================================
print("\nQUESTION 3. Does the day before give a warning?")
before = runs["times_usual_day_before"].dropna()
after = runs["times_usual_day_after"].dropna()
print(f"  runs with a known day before: {len(before)} of {len(runs)}")
print(f"    the station looked normal (under 1.5 times its usual level): {int((before < 1.5).sum())}")
print(f"    already raised (1.5 to 3 times): {int((before >= 1.5).sum())}")
print(f"  runs with a known day after: {len(after)} of {len(runs)}")
print(f"    back under 1.5 times its usual level: {int((after < 1.5).sum())}")
print(f"    still raised (1.5 to 3 times): {int((after >= 1.5).sum())}")

# =====================================================================================================
# Figure: every station-day against the two lines of the rule
# =====================================================================================================
fig, ax = plt.subplots(figsize=(7.6, 5.4))
rest = spikes[~spikes["local_spike"]]
ax.scatter(rest["pm10"], rest["times_usual"], s=7, color=GRAY, alpha=0.55, linewidths=0, zorder=2)
ax.scatter(local["pm10"], local["times_usual"], s=52, color=BLUE, edgecolors=SURFACE, linewidths=1.4, zorder=4)
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlim(5, 1600)
ax.set_ylim(0.12, 28)
ax.axvline(HIGH, color=MUTED, linewidth=0.9, zorder=3)
ax.axhline(SPIKE, color=MUTED, linewidth=0.9, zorder=3)
ax.set_xticks([10, 30, 100, 300, 1000], ["10", "30", "100", "300", "1,000"])
ax.set_yticks([0.3, 1, 3, 10], ["0.3", "1", "3", "10"])
ax.minorticks_off()
ax.grid(True, zorder=1)
ax.set_xlabel("PM10 daily average at the station (µg/m³, log scale)")
ax.set_ylabel("Times the station's usual level\nagainst the other stations (log scale)")
ax.text(HIGH * 1.05, 0.135, "above 150", color=INK_2, fontsize=9, va="bottom")
ax.text(5.4, SPIKE * 1.06, "3 times usual or more", color=INK_2, fontsize=9, va="bottom")
ax.text(165, 9, f"{len(local)} local spikes", color=INK, fontsize=11, fontweight="bold", va="center")
ax.text(1500, 0.2, f"{len(high) - len(local)} high days,\nnot local spikes", color=INK, fontsize=10, ha="right", va="center")
ax.text(5.4, 0.2, f"{len(spikes) - len(high):,} station-days\nat or below 150", color=INK, fontsize=10, va="center")
biggest = local.sort_values("times_usual", ascending=False).iloc[0]
ax.annotate(f"{biggest['name']}, {biggest['day']:%d %b %Y}", xy=(biggest["pm10"], biggest["times_usual"]),
            xytext=(-12, 12), textcoords="offset points", ha="right", fontsize=9, color=INK_2,
            arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.8})
ax.set_title("Most high PM10 days are not local spikes", loc="left", fontsize=13, fontweight="bold", pad=22)
ax.text(0, 1.035, f"Each dot is one station on one day ({len(spikes):,} station-days). Blue: local spike.",
        transform=ax.transAxes, color=INK_2, fontsize=9.5)
fig.tight_layout()
save(fig, "fig_spike_rule.png")

# =====================================================================================================
# Figure: station by day, with the local spikes marked
# =====================================================================================================
grid = spikes.pivot(index="name", columns="day", values="pm10")
grid = grid.loc[grid.median(axis=1).sort_values(ascending=False).index]      # the dustiest station on top
days = list(grid.columns)
fig, ax = plt.subplots(figsize=(12, 5.6))
blues = LinearSegmentedColormap.from_list("blues", BLUES)
blues.set_bad(SURFACE)
image = ax.imshow(grid.to_numpy(), aspect="auto", cmap=blues, vmin=0, vmax=300, interpolation="nearest")
xs = [days.index(day) for day in local["day"]]
ys = [list(grid.index).index(name) for name in local["name"]]
ax.scatter(xs, ys, s=30, color=ORANGE, edgecolors=SURFACE, linewidths=1.0, zorder=3, clip_on=False)
ax.set_yticks(range(len(grid.index)), grid.index, fontsize=8.5)
month_starts = [i for i, day in enumerate(days) if i == 0 or day.month != days[i - 1].month]
for i in month_starts[1:]:
    ax.axvline(i - 0.5, color=SURFACE, linewidth=2.5)                        # a white gap between two months
ends = month_starts[1:] + [len(days)]
labelled = [(start, end) for start, end in zip(month_starts, ends) if end - start >= 7]
ax.set_xticks([(start + end - 1) / 2 for start, end in labelled], [f"{days[start]:%b %Y}" for start, end in labelled])
ax.tick_params(length=0)
for side in ["left", "bottom"]:
    ax.spines[side].set_visible(False)
bar = fig.colorbar(image, ax=ax, fraction=0.022, pad=0.015, ticks=[0, 100, 200, 300])
bar.ax.set_yticklabels(["0", "100", "200", "300+"])
bar.set_label("PM10 daily average (µg/m³)", color=INK_2)
bar.outline.set_visible(False)
ax.set_title("Where and when: PM10 at every station, day by day", loc="left", fontsize=13, fontweight="bold", pad=22)
ax.text(0, 1.03, f"Orange dot: local spike. Only the {len(days)} days with data are shown, side by side. "
                 "Blank: no full day at that station. Dustiest station on top.",
        transform=ax.transAxes, color=INK_2, fontsize=9.5)
fig.tight_layout()
save(fig, "fig_spike_map.png")

# =====================================================================================================
# Figure: the three biggest events, one station against all the others
# =====================================================================================================
events = runs.sort_values("peak_times_usual", ascending=False).head(3).sort_values("first_day")
by_station = spikes.pivot(index="day", columns="name", values="pm10")
fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), sharey=True)
for ax, event in zip(axes, events.itertuples()):
    window = pd.date_range(pd.Timestamp(event.first_day) - 6 * ONE_DAY, pd.Timestamp(event.last_day) + 6 * ONE_DAY)
    part = by_station.reindex(window)                            # a day without data stays empty, so the line breaks
    for name in part.columns:
        if name != event.station:
            ax.plot(part.index, part[name], color=GRAY, linewidth=0.9, alpha=0.8, zorder=2)
    ax.plot(part.index, part[event.station], color=BLUE, linewidth=2, marker="o", markersize=5.5,
            markeredgecolor=SURFACE, markeredgewidth=1.2, zorder=4)
    peak_day = part[event.station].idxmax()
    ax.annotate(f"{part[event.station].max():,.0f}", xy=(peak_day, part[event.station].max()), xytext=(8, 0),
                textcoords="offset points", va="center", fontsize=9.5, color=INK)
    ax.set_title(f"{event.station}, {peak_day.day} {peak_day:%b %Y}", loc="left", fontsize=10.5, color=INK)
    also = local[(local["name"] != event.station) & local["day"].isin(window)]["name"].nunique()
    if also:                                                     # say so when the station was not alone
        ax.text(0.98, 0.97, f"{also} other stations also have\na local spike in these days", transform=ax.transAxes,
                ha="right", va="top", fontsize=8.5, color=INK_2)
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=4))
    ax.xaxis.set_major_formatter(lambda x, position: f"{mdates.num2date(x).day} {mdates.num2date(x):%b}")
    ax.grid(True, axis="y", zorder=1)
    ax.set_ylim(0, 1200)
axes[0].set_ylabel("PM10 daily average (µg/m³)")
handles = [plt.Line2D([], [], color=BLUE, linewidth=2, marker="o", markersize=5.5, markeredgecolor=SURFACE),
           plt.Line2D([], [], color=GRAY, linewidth=0.9)]
fig.legend(handles, ["the station", "each of the other stations"], loc="upper right", ncol=2, fontsize=9.5,
           bbox_to_anchor=(0.995, 1.0))
fig.suptitle("The three biggest local spikes: one station against all the others", x=0.012, ha="left", fontsize=13,
             fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.96))
save(fig, "fig_spike_examples.png")

# =====================================================================================================
# Figure: the share of the rows against the share of the squared error (baseline, all rows)
# =====================================================================================================
base = scores[(scores["model"] == "baseline") & (scores["split"] == "all")].set_index("rows_scored")
labels = {"spike rows": "Local spike today or tomorrow", "other high rows": "Other rows with a day above 150",
          "normal rows": "Normal rows"}
colors = {"spike rows": DARK_BLUE, "other high rows": BLUE, "normal rows": LIGHT_BLUE}
text_on = {"spike rows": "#ffffff", "other high rows": "#ffffff", "normal rows": INK}
fig, ax = plt.subplots(figsize=(8.6, 3.3))
for y, column in [(1, "share_of_rows"), (0, "share_of_squared_error")]:
    left = 0
    for kind in KINDS:
        width = base.loc[kind, column] * 100
        ax.barh(y, width, left=left, height=0.42, color=colors[kind], edgecolor=SURFACE, linewidth=2,
                label=f"{labels[kind]} ({int(base.loc[kind, 'rows']):,} rows)" if y == 1 else None)
        if width >= 6:                                           # the number fits inside the piece
            ax.text(left + width / 2, y, f"{width:.1f}%", ha="center", va="center", color=text_on[kind], fontsize=10)
        else:                                                    # too narrow: write it above, with a short line
            ax.annotate(f"{width:.1f}%", xy=(left + width / 2, y + 0.21), xytext=(left + width / 2 + 1.5, y + 0.42),
                        fontsize=10, color=INK, va="bottom", arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.8})
        left += width
ax.set_yticks([1, 0], ["Share of the rows", "Share of the\nsquared error"], fontsize=10)
ax.set_xlim(0, 100)
ax.set_ylim(-0.45, 1.75)
ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
ax.tick_params(axis="y", length=0)
ax.spines["left"].set_visible(False)
ax.legend(loc="upper left", bbox_to_anchor=(-0.01, -0.22), ncol=1, fontsize=9, handlelength=1.2)
n_spike, n_all = int(base.loc["spike rows", "rows"]), int(base.loc["all rows", "rows"])
ax.set_title(f"{n_spike} rows of {n_all:,} carry {base.loc['spike rows', 'share_of_squared_error'] * 100:.0f}% of the squared error",
             loc="left", fontsize=13, fontweight="bold", pad=22)
ax.text(0, 1.06, "Baseline (tomorrow = today), all rows of the model table.", transform=ax.transAxes, color=INK_2, fontsize=9.5)
fig.tight_layout()
save(fig, "fig_spike_error_share.png")
