# Zippto Night Owl: are late-night orders making or losing money?

Data Analyst (Gen AI) build. Zippto launched midnight-4 AM delivery on 28 Sep 2026 and waived the delivery fee for a random half of users. This repo settles whether nights make money and whether free delivery builds a habit.

* **Dashboard:** https://zipptonightowl.streamlit.app/
* **Report with CFO memo (PDF):** [zippto\_night\_owl\_report.pdf](zippto_night_owl_report.pdf)

## Findings

|||
|-|-|
|Night orders (00:00-04:00 IST) since launch|**-Rs 21.52 margin per order** (day: +Rs 97.17)|
|Why|Night store cost is Rs 70.23 per order; stores average 33 orders a night and need about 37 (with the fee) to break even|
|By city (night, control group with fee)|Bengaluru +10.6, Mumbai +4.3, Gurugram -37.1, Hyderabad -38.2|
|Free delivery vs control|+14.9% night orders per user over 8 weeks, but no change in how many users order at night or in AOV, and margin per user is **-Rs 14.2** (95% CI -20.4 to -7.9)|
|Novelty|Weekly lift fades from +37% (week 1) to 0% (week 8)|
|Night users in the day|No difference in daytime orders|
|Recommendation|End free night delivery; keep nights in Bengaluru and Mumbai; pause or shrink Gurugram and Hyderabad|

## Repo contents

|File|What it does|
|-|-|
|`zippto\_clean\_margin.py`|Cleaning (M1) and margin build-up (M2)|
|`export\_dashboard\_data.py`|Writes `orders\_clean.parquet`, the cleaned order table used by SQL and the dashboard|
|`answers.sql`, `run\_answers.py`|The 12 business questions as SQL, and a runner (M3)|
|`zippto\_experiment.py`|Randomisation checks, effects with confidence intervals, novelty by week (M4)|
|`app.py`, `ask\_data.py`|Streamlit dashboard (M5) with night forecast and "ask the data" chat|
|`bonus\_analysis.py`, `forecast\_night.py`|Bonus: night users' daytime orders; 4-week forecast with back-test|
|`zippto\_night\_owl\_report.pdf`|Report: data quality, unit economics, 12 answers, experiment, bonus, AI judgment, CFO memo (page 1)|
|`orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment\_assignment.csv`, `cost\_sheet.json`, `cost\_rider\_by\_hour.csv`|Source data (v1.1, unchanged)|
|`orders\_clean.parquet`, `night\_\*.csv`|Generated outputs, committed so the dashboard runs without rebuilding|

## Reproduce

```
pip install -r requirements.txt
python zippto\_clean\_margin.py        # cleaning log and margin tables
python export\_dashboard\_data.py      # writes orders\_clean.parquet
python run\_answers.py                # the 12 answers
python zippto\_experiment.py          # experiment readout
python bonus\_analysis.py             # night users in the day; writes night\_daily\_orders.csv
python forecast\_night.py             # 4-week forecast and back-test
streamlit run app.py                 # dashboard
```

## Key decisions and assumptions

* **Cleaning:** one row kept per `order\_id` (3,702 duplicate rows); 917 test orders removed; 13 city spellings mapped to 4 cities; `legacy\_pos` timestamps are UTC (102,224 rows) and are shifted +5:30 to IST, which matters because the night window is 00:00-04:00 IST; refund rows (`-R` IDs, 10,005 after cleaning) are attached to the original order as a refund amount; cancelled orders are excluded.
* **Margin:** 22% x (GMV - discount) + delivery fee, minus rider cost by hour, Rs 7 packaging, and night store cost (Rs 2,300 per night-enabled store per night, spread over that store-night's orders). Refunds are not netted from revenue in the headline margin (as in the questions); the report shows the refund-adjusted version as a sensitivity check.
* **Experiment:** intent-to-treat on all 42,000 assigned users over the 8 weeks since launch. Two small randomisation flags (pre-launch ordering rate, signup date) are reported, and adjusting for them does not change the result.
* **Limits:** there is no "no night service" group, so the test cannot measure whether night service itself builds loyalty; the forecast range covers noise, not policy changes.

## "Ask the data" chat

The preset questions work without a key. For free-text questions add `ANTHROPIC\_API\_KEY` (and optionally `ANTHROPIC\_MODEL`) to the Streamlit app's secrets. Questions are turned into a single read-only SQL SELECT and run on a locked DuckDB copy of the data.

