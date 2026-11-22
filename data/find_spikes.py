"""Find the unusual days: days when one station is far above its own usual level.

How a local spike is found, in plain words:
  1. Take one station on one day, and the middle value (the median) of the OTHER stations that day.
  2. Divide the two: how many times higher is this station than the others today?
  3. Every station has its own usual answer to that question. For PM10, Al Mafraq is usually about
     twice the others, Bida Zayed about two thirds. So divide again by the station's own usual value.
  4. If the result is 3 or more, the station is at least 3 times higher than is normal for it,
     and the other stations are not.
  5. The day must also be high for that pollutant: among its highest 10% of daily averages.
     For PM10 this changes nothing: every day that passes step 4 is far above that line.
     For the gases it keeps out days when a very clean station only reached an ordinary level.

The rule only uses ratios and ranks, so it works for any pollutant, whatever its unit.

The script makes two files.

pm10_spikes.csv: PM10 only, one row per station and day. The model table reads this file.
  station_id, station, day   which station and which day
  pm10                       the station's PM10 daily average (only days with 18 or more hourly readings)
  others                     the median PM10 of the other stations on the same day
  times_others               pm10 divided by others
  times_usual                times_others divided by the station's usual times_others
  high_day                   True when pm10 is above 150
  local_spike                True when the day is a local spike

pollutant_spikes.csv: the same for all five pollutants, one row per station, day and pollutant.
  station_id, station, day   which station and which day
  pollutant                  pm10, no2, so2, o3 or co
  value                      the station's daily average of that pollutant
  others, times_others, times_usual      as above, for that pollutant
  top_10_percent             True when value is among the highest 10% of that pollutant's daily averages
  local_spike                True when the day is a local spike

Nothing is removed from the data. The flags only mark the days.

Run:   python find_spikes.py     (needs pandas)
Saves: pm10_spikes.csv and pollutant_spikes.csv
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent                     # the folder this script is in
DAILY_FILE = HERE / "openaq_daily_all_stations.csv"
PM10_FILE = HERE / "pm10_spikes.csv"
ALL_FILE = HERE / "pollutant_spikes.csv"

POLLUTANTS = ["pm10", "no2", "so2", "o3", "co"]
FULL_DAY = 18        # hourly readings needed to trust a daily average
MIN_OTHERS = 5       # other stations needed on the same day to compare with
HIGH = 150           # a high PM10 day: PM10 above this
SPIKE = 3            # a local spike: this many times the station's usual level, or more
TOP_SHARE = 0.10     # ... and among the highest 10% of that pollutant's daily averages
NUMBERS = ["others", "times_others", "times_usual"]          # columns saved with 2 decimals


def by_day_and_station(daily, pollutant):
    """One row per day, one column per station: the daily average of one pollutant (full days only)."""
    full = daily[(daily["parameter"] == pollutant) & (daily["readings"] >= FULL_DAY)]
    return full.pivot(index="day", columns="station_id", values="mean")


def median_of_the_others(values):
    """For every station and day: the median of the OTHER stations on that day."""
    others = pd.DataFrame(index=values.index, columns=values.columns, dtype=float)
    for station_id in values.columns:
        rest = values.drop(columns=station_id)
        enough = rest.notna().sum(axis=1) >= MIN_OTHERS
        others[station_id] = rest.median(axis=1).where(enough)
    return others


def to_long(wide, name):
    """Turn a day-by-station table into a list: one row per station and day."""
    return wide.reset_index().melt(id_vars="day", var_name="station_id", value_name=name)


def spike_table(daily, pollutant):
    """The spike list of one pollutant (one row per station and day) and each station's usual level."""
    values = by_day_and_station(daily, pollutant)
    others = median_of_the_others(values)
    times_others = values / others
    usual = times_others.median()                # one number per station: its usual level against the others
    times_usual = times_others / usual

    table = to_long(values, "value")
    for name, wide in [("others", others), ("times_others", times_others), ("times_usual", times_usual)]:
        table = table.merge(to_long(wide, name), on=["day", "station_id"])
    top_starts_at = table["value"].quantile(1 - TOP_SHARE)       # where the highest 10% begin
    table = table.dropna(subset=["value", "others"])             # keep days the station has, and that can be compared
    table["top_10_percent"] = table["value"] >= top_starts_at
    table["local_spike"] = (table["times_usual"] >= SPIKE) & table["top_10_percent"]
    return table, usual


daily = pd.read_csv(DAILY_FILE, parse_dates=["day"])
names = daily.drop_duplicates("station_id").set_index("station_id")["station"]

# ---- 1. PM10: the file the model table reads
table, usual = spike_table(daily, "pm10")
cut_off_counts = {cut: int((table["times_usual"] >= cut).sum()) for cut in (2, 3, 5)}
pm10 = table.rename(columns={"value": "pm10"})
pm10["high_day"] = pm10["pm10"] > HIGH
pm10.insert(1, "station", pm10["station_id"].map(names))
pm10 = pm10[["station_id", "station", "day", "pm10", "others", "times_others", "times_usual", "high_day", "local_spike"]]
pm10 = pm10.sort_values(["station_id", "day"])
pm10[["pm10"] + NUMBERS] = pm10[["pm10"] + NUMBERS].round(2)
pm10.to_csv(PM10_FILE, index=False)
print(f"saved {PM10_FILE.name}: {len(pm10)} rows, {pm10['station_id'].nunique()} stations, {pm10['day'].nunique()} days")

spikes = pm10[pm10["local_spike"]]
print(f"\nhigh days (PM10 above {HIGH}): {int(pm10['high_day'].sum())} station-days")
print(f"local spikes ({SPIKE} times the usual level or more): {len(spikes)} station-days at {spikes['station_id'].nunique()} stations")
print("high days that are NOT local spikes:", int((pm10["high_day"] & ~pm10["local_spike"]).sum()))
for cut, count in cut_off_counts.items():
    print(f"  {cut} times the usual level or more: {count} station-days")

print("\nusual level of each station against the others (1.0 = the same as the others):")
print(usual.rename(index=names).sort_values(ascending=False).round(2).to_string())

print("\nall local spikes, biggest first:")
print(spikes.sort_values("times_usual", ascending=False)[["station", "day", "pm10", "others", "times_usual"]].to_string(index=False))

# ---- 2. all five pollutants, with the same rule
parts = []
passed_step_4 = {}                               # per pollutant: days at 3 times the usual level, before step 5
for pollutant in POLLUTANTS:
    table, usual = spike_table(daily, pollutant)
    passed_step_4[pollutant] = int((table["times_usual"] >= SPIKE).sum())
    table.insert(2, "pollutant", pollutant)
    parts.append(table.sort_values(["station_id", "day"]))
everything = pd.concat(parts, ignore_index=True)
everything.insert(1, "station", everything["station_id"].map(names))
everything = everything[["station_id", "station", "day", "pollutant", "value", "others", "times_others", "times_usual",
                         "top_10_percent", "local_spike"]]
everything[["value"] + NUMBERS] = everything[["value"] + NUMBERS].round(2)
everything.to_csv(ALL_FILE, index=False)
print(f"\nsaved {ALL_FILE.name}: {len(everything)} rows")

print("\nlocal spikes per pollutant (the middle number is step 4 alone, before step 5):")
for pollutant in POLLUTANTS:
    one = everything[everything["pollutant"] == pollutant]
    found = one[one["local_spike"]]
    print(f"  {pollutant:<5} {len(one):>5} station-days | {passed_step_4[pollutant]:>3} at {SPIKE} times the usual level"
          f" | {len(found):>3} local spikes at {found['station_id'].nunique()} stations")
