"""The baseline: two simple guesses. A model is only useful if it beats them.

  baseline      tomorrow's PM10 will be the same as today's
  week_median   tomorrow's PM10 will be the middle value (the median) of the last seven days

"baseline" is the one every model is compared with. "week_median" is a second simple guess,
used in the spike study.

Nothing is trained here, so both guesses can be scored on every row of the model table.

Each guess is saved as one file in the results folder, one row per station and day:
  station_id, station, day, split   the row of the model table
  pm10_tomorrow                     the answer
  prediction                        the guess

Any model can save its predictions the same way. The columns station_id, day and prediction are
enough. The spike study (spikes/spike_study.py) then scores it next to these two.

The two scores:
  MAE    the average miss, in the unit of PM10
  RMSE   like MAE, but big misses count much more (each miss is squared before averaging)

Run:   python baseline.py      (needs pandas)
Saves: ../results/baseline_predictions.csv and ../results/week_median_predictions.csv
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent                     # the folder this script is in
TABLE_FILE = HERE.parent / "data" / "model_table.csv"
RESULTS = HERE.parent / "results"

LAST_SEVEN_DAYS = ["pm10_6d_ago", "pm10_5d_ago", "pm10_4d_ago", "pm10_3d_ago", "pm10_2d_ago", "pm10_1d_ago", "pm10_today"]


def scores(answer, prediction):
    """MAE and RMSE of one set of predictions."""
    miss = answer - prediction
    return miss.abs().mean(), (miss ** 2).mean() ** 0.5


table = pd.read_csv(TABLE_FILE, parse_dates=["day"])
guesses = {
    "baseline": table["pm10_today"],
    "week_median": table[LAST_SEVEN_DAYS].median(axis=1),
}

for name, prediction in guesses.items():
    # ---- save the predictions
    out = table[["station_id", "station", "day", "split", "pm10_tomorrow"]].copy()
    out["prediction"] = prediction.round(2)
    out_file = RESULTS / f"{name}_predictions.csv"
    out.to_csv(out_file, index=False)
    print(f"saved {out_file.name}: {len(out)} rows")

    # ---- print the scores of each part of the table
    for split in ["train", "validation", "test"]:
        rows = out[out["split"] == split]
        mae, rmse = scores(rows["pm10_tomorrow"], rows["prediction"])
        print(f"  {split:<11} rows {len(rows):>4} | MAE {mae:6.2f} | RMSE {rmse:6.2f}")
