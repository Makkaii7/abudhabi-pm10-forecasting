# Abu Dhabi PM10 forecasting

COSC 621 course project. We predict tomorrow's PM10 (dust and other particles in the air) at the
Abu Dhabi air quality stations. One shared repository, so that everyone works on the same data file.

## The map

```
abudhabi-pm10-forecasting/
├── data/      the pollution data, the weather, the model table, the spike lists, and the scripts that made them
├── models/    one notebook or script per model (the baseline is here)
├── spikes/    the spike study: what the spikes do to a forecast
└── results/   every model saves its predictions here; the spike study saves its tables and figures here
```

## The data

Source: the OpenAQ public archive (free, no account needed), Abu Dhabi government stations.

`data/openaq_daily_all_stations.csv`: one row per station, pollutant and day. 28,714 rows, 20 stations,
29 Oct 2022 to 20 May 2024.

| Column | Meaning |
|---|---|
| station_id | the station's number in OpenAQ |
| parameter | the pollutant: pm10, no2, so2, o3 or co |
| day | the day in UAE time, written like 2023-09-05 |
| readings | how many hourly readings the station has for that day |
| mean | the average of that day's readings |
| max | the highest reading of that day |
| station | the station's name |

`data/openaq_stations.csv`: one row per station with its name, latitude and longitude.

`data/openaq_download_all.py`: the script that made both files. Nobody needs to run it again.
If you do, run it from inside the `data` folder (it needs `requests` and `pandas`).

## The model table

`data/model_table.csv` is the table every model reads. 2,253 rows, no empty cells.
One row is one station on one day ("today").

| Column | Meaning |
|---|---|
| station_id, station, day | which station, and which day is "today" |
| pm10_6d_ago ... pm10_1d_ago | the PM10 daily average of the six days before today |
| pm10_today | today's PM10 daily average |
| no2_today, so2_today | today's NO2 and SO2 daily averages |
| pm10_tomorrow | the answer: tomorrow's PM10 daily average |
| split | train (31 Aug to 30 Nov 2023), validation (December 2023) or test (1 Jan to 24 Feb 2024) |
| humidity_today | today's average relative humidity, in percent |
| wind_speed_today | today's average wind speed 10 m above the ground, in km/h |
| pressure_today | today's average air pressure at sea level, in hPa |
| pm10_high_today | 1 if today's PM10 is above 150, otherwise 0 |
| pm10_spike_today | 1 if today is a local PM10 spike at this station, otherwise 0 |

The three weather columns come from `data/openaq_station_weather_ERA5_daily.csv`, the two flags from
`data/pm10_spikes.csv`. All of them describe today, so a model may use them. There is no flag for
tomorrow, on purpose: it would be made from the answer.

`data/make_model_table.py` made the table. Nobody needs to run it again.

## The spike lists

A local spike is a day when one station is far above its own usual level and the other stations are
not: at least 3 times its usual level against the median of the other stations that day, and among
the highest 10% of that pollutant's daily averages.

`data/pm10_spikes.csv`: PM10, one row per station and day, with `high_day` (above 150) and
`local_spike`. 348 high station-days, 25 local spikes.

`data/pollutant_spikes.csv`: the same rule for all five pollutants, one row per station, day and
pollutant. Local spikes: PM10 25, SO2 19, NO2 3, O3 0, CO 0.

Both files join to any other file on `station_id` and `day`. `data/find_spikes.py` made them.

## The baseline and the results folder

`models/baseline.py` saves two simple guesses in `results/`: `baseline_predictions.csv`
(tomorrow = today) and `week_median_predictions.csv` (the median of the last seven days).

To add a model to the comparison, save its predictions as `results/<name>_predictions.csv` with the
columns `station_id`, `day` and `prediction`.

## The spike study

`spikes/spike_study.py` scores every predictions file in `results/` on all rows, on each kind of row,
and without the spike rows (rows where today or tomorrow is a local spike). It saves
`spike_scores.csv`, `spike_runs.csv` and four figures (`fig_spike_*.png`) in `results/`.
Run `models/baseline.py` first.

## One rule

Every model reads the same table, `data/model_table.csv`. Nobody builds their own.
