# RBA Mortgage Rate Watch

Will the Reserve Bank of Australia cut, hold or raise the cash rate? Two logistic regression models forecast the decision **seven days and one day before each meeting**. A separate mortgage calculator estimates how a rate change could affect monthly repayments.

[Local setup](#installation) · [Model comparison](#model-evaluation) · [Automation](#automation)

## Dashboard

| Page | What you can explore |
| --- | --- |
| Overview (`/`) | Current cash rate, next meeting, forecast schedule and three recent decisions |
| History (`/history`) | RBA statements by year, AI summaries and the track record of forecasts recorded before meetings |
| Models (`/benchmarks`) | Five approaches, two forecast horizons, classification metrics and confusion matrices |

### Live model comparison

Logistic regression remains the production model. On each scheduled forecast date, CatBoost uses the same six saved inputs and writes its prediction to a separate `data/forecasts/challenger_forecasts.csv` log. The file first appears after a successful shadow prediction. Earlier meetings are never backfilled.

`GET /forecast-comparison` pairs predictions by meeting and horizon and checks the production recording timestamp. Pending pairs count towards coverage. Only resolved pairs count towards accuracy. Models has three tabs for historical backtests (`/benchmarks`), paired live scores (`/benchmarks/live`) and feature importance (`/benchmarks/explainability`). Expand prediction history to review individual pairs.

The production model is **v0.5**. It uses market and labour data to estimate probabilities for CUT, HOLD and HIKE. Groq generates commentary from saved model evidence and separately summarises official RBA statements. The language model has no role in selecting the prediction.

---

## Why This Project?

A major challenge in financial and economic forecasting is avoiding **look-ahead bias**.

It is easy to accidentally train or evaluate a model using information that would not actually have been available at prediction time.

This project therefore places strong emphasis on point-in-time correctness.

Historical forecast snapshots use only information that would have been available by the relevant forecast date, including:

- actual RBA decision dates
- the cash rate known at that point in time
- economic data based on actual release dates
- market observations available by the forecast date
- fixed T-1 and T-7 prediction horizons

The aim is to make historical model evaluation resemble the conditions under which the system would operate live.

---

## Architecture

```mermaid
flowchart TD
  RBA[RBA rates and decisions] --> F[Point-in-time features]
  ABS[ABS labour releases] --> F
  F --> M[Logistic regression models]
  M --> L[Recorded live forecasts]
  RBA -->|Resolve outcomes| L
  RBA --> API[FastAPI]
  L --> API
  S[Official decision statements] --> H[Historical summaries]
  H --> API
  API --> UI[Next.js dashboard]
  F --> B[Walk-forward benchmark]
  B --> J[Static JSON report]
  J --> UI
```

The Python backend uses pandas, NumPy, scikit-learn and joblib. The frontend uses Next.js, React, TypeScript and Tailwind CSS. Docker packages the API with its data and models.

---

## Data Sources

The system currently uses data derived from:

- Reserve Bank of Australia cash-rate decisions
- RBA 90-day bank bill market rates
- Australian Bureau of Statistics labour-force releases

Additional CPI ingestion and research pipelines are also included in the repository.

---

## Model Features

The current production model uses six features:

```text
bank_bill_spread
bank_bill_change_5d
bank_bill_change_20d
unemployment_rate_sa
unemployment_change_1m
unemployment_change_3m
```

### Market Features

`bank_bill_spread`

```text
90-day bank bill rate - current RBA cash rate
```

This provides a measure of how short-term market pricing differs from the prevailing policy rate.

The model also uses:

- 5-day change in the 90-day bank bill rate
- 20-day change in the 90-day bank bill rate

### Labour Features

The model uses:

- seasonally adjusted unemployment rate
- 1-month unemployment change
- 3-month unemployment change

Only labour-force releases published by the relevant forecast date are used.

---

## Forecast Horizons

The production system currently supports:

| Horizon | Meaning                                                   |
| ------- | --------------------------------------------------------- |
| T-7     | Forecast produced 7 calendar days before the RBA decision |
| T-1     | Forecast produced 1 calendar day before the RBA decision  |

Separate models are trained for each horizon.

Longer horizons such as T-14 and T-30 were evaluated during development but are not currently exposed because they generated substantially more false rate-change signals.

---

## Model Evaluation

The December 2026 snapshot of the [benchmark report](frontend/src/app/benchmarks/report.json) covers **91 decisions per horizon** from 2018 through 8 December 2026. Each year, the benchmark fits each model on all earlier years, then predicts that year's decisions. Scores pool the held-out meetings. The live track record is calculated separately.

| Model | 1 day accuracy | 1 day balanced accuracy | 7 days accuracy | 7 days balanced accuracy |
| --- | ---: | ---: | ---: | ---: |
| Always HOLD | 70.3% | 33.3% | 70.3% | 33.3% |
| Logistic regression | 62.6% | 73.3% | 54.9% | 69.6% |
| Random forest | 68.1% | 66.0% | 58.2% | 65.3% |
| XGBoost | 76.9% | 64.4% | 62.6% | 58.9% |
| CatBoost | 79.1% | 67.2% | 67.0% | 61.0% |

**Why keep logistic regression?** At one day, it caught 23 of 27 rate changes but raised 30 false alarms across 64 holds. CatBoost caught 14 changes and raised six false alarms. CatBoost led on overall accuracy, while logistic regression led on balanced accuracy, which weights each outcome equally. At seven days, always predicting HOLD had the highest overall accuracy.

These results compare specific configurations. Logistic regression and random forest used balanced class weights. XGBoost and CatBoost used equal weights per observation. With only nine cuts in the test period, a single additional correct cut would shift CUT recall by over 11 percentage points.

### Explainability

Open [Models → Explainability](http://localhost:3000/benchmarks/explainability) to select a forecast horizon and meeting or filter to disagreements. The page uses the annual models fitted inside the benchmark, so a meeting is always explained by a model trained on earlier years.

- **Global importance** averages absolute CatBoost SHAP values across all held-out meetings and all three classes. It excludes the baseline.
- **Meeting contributions** subtract the alternative class score from the CatBoost winner’s score for each input. When the models disagree, the alternative is logistic regression’s prediction. Otherwise it is CatBoost’s runner-up.
- **Logistic regression** uses the same pair of outcomes with standardised inputs multiplied by the fitted coefficients. The intercept supplies the baseline.
- Each model’s baseline plus its six contributions reconstructs its raw score difference before rounding. The page summarises the largest input effects directly. They explain predictions, not causal effects or the RBA’s reasoning.

### Reproduce the benchmark

Run from the repository root after [installation](#installation). Use RBA decision dates and outcomes from the same refresh. The date ingestion step requires network access. If newer meetings have occurred, refresh the inputs together before rebuilding snapshots.

```bash
python -m pip install -e '.[benchmark]'
python -m mortgage_rate_watch.ingestion.rba_decision_dates
python -m mortgage_rate_watch.features.build_forecast_snapshots
reports=frontend/src/app/benchmarks
python -m mortgage_rate_watch.modeling.benchmark --explanations explanations.tmp > report.tmp && \
  mv explanations.tmp "$reports/explanations.json" && mv report.tmp "$reports/report.json"
```

The [benchmark](src/mortgage_rate_watch/modeling/benchmark.py) leaves production models unchanged. Commit both generated reports and rebuild the frontend to publish new results. Update the table above when the evaluation period changes.

---

## Point-in-Time Methodology

The project attempts to prevent historical leakage through several rules.

### RBA Cash Rate

The system uses the cash rate that would have been known by the forecast date rather than the post-decision target rate.

### Labour Data

Economic observations are joined using their actual historical release dates.

A data point cannot be used before its publication date.

### Market Data

Market observations are restricted to observations available by the forecast date.

### Historical Forecast Snapshots

For every RBA meeting, separate snapshots are generated for:

```text
T-1
T-7
T-14
T-30
```

Each snapshot is constructed independently using information available at that historical point in time.

### Evaluation

Model evaluation uses expanding-window walk-forward testing rather than random train/test splitting.

This better reflects the sequential nature of financial forecasting.

---

## Project Structure

| Directory | Responsibility |
| --- | --- |
| [Backend](src/mortgage_rate_watch) | Ingestion, feature engineering, training, live forecasts, historical analysis and API |
| [Frontend](frontend/src/app) | Overview, History and Models pages |
| [Data](data) | Economic releases, meeting schedule, saved forecasts and historical summaries |
| [Models](models) | Trained joblib artifacts for each live horizon |
| [Workflows](.github/workflows) | CI, scheduled refresh and forecast recording |

---

## Installation

Use Python 3.11 and Node.js with npm. Clone the repository with Git.

```bash
git clone https://github.com/gaz22/rba-rate-watch.git
cd rba-rate-watch
```

Create a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

Install the project:

```bash
python -m pip install -e '.[dev]'
```

---

## Running the Tests

```bash
pytest -v
```

Current tests cover:

- health endpoint
- historical forecast generation
- unsupported forecast horizons
- mortgage repayment calculations
- mortgage input validation

---

## Running Locally

Start the API from the repository root. The committed data and models support local browsing without a Groq API key.

```bash
python -m uvicorn mortgage_rate_watch.api.app:app --reload
```

Open the [API documentation](http://127.0.0.1:8000/docs) or check [data freshness](http://127.0.0.1:8000/data-status).

In a second terminal, start the frontend from the repository root.

```bash
cd frontend
npm ci
RBA_API_URL=http://127.0.0.1:8000 npm run dev
```

Open [Overview](http://localhost:3000), [History](http://localhost:3000/history) or [Models](http://localhost:3000/benchmarks).

---

## Usage

### Health Check

```http
GET /health
```

Example:

```bash
curl http://127.0.0.1:8000/health
```

Example response:

```json
{
  "status": "ok",
  "model_version": "v0.5",
  "supported_horizons": [1, 7]
}
```

---

## Forecast an RBA Decision

```http
GET /forecast
```

Parameters:

```text
decision_date
horizon
```

Example:

```bash
curl \
  "http://127.0.0.1:8000/forecast?decision_date=2022-05-03&horizon=7"
```

Example response:

```json
{
  "decision_date": "2022-05-03",
  "forecast_date": "2022-04-26",
  "horizon_days": 7,
  "prediction": "HIKE",
  "p_cut": 0.0000014,
  "p_hold": 0.0017,
  "p_hike": 0.9983,
  "cash_rate": 0.1,
  "market_date": "2022-04-26",
  "bank_bill_90d_pct": 0.51,
  "labour_release_date": "2022-04-14",
  "labour_reference_period": "2022-03-31"
}
```

---

## Mortgage Impact Calculator

```http
GET /mortgage/impact
```

Parameters:

```text
balance
current_rate_pct
remaining_years
rate_change_pct_points
```

Example:

```bash
curl \
  "http://127.0.0.1:8000/mortgage/impact?balance=740000&current_rate_pct=6.18&remaining_years=28&rate_change_pct_points=0.25"
```

Example response:

```json
{
  "balance": 740000.0,
  "current_rate_pct": 6.18,
  "new_rate_pct": 6.43,
  "remaining_years": 28.0,
  "current_monthly_payment": 4636.27,
  "new_monthly_payment": 4754.56,
  "monthly_change": 118.3,
  "annual_change": 1419.55
}
```

The repayment calculation uses a standard principal-and-interest amortisation formula.

---

## Running with Docker

Build the image:

```bash
docker build -t mortgage-rate-watch .
```

Run the container:

```bash
docker run \
  --rm \
  -e PORT=8000 \
  -p 8000:8000 \
  mortgage-rate-watch
```

Then test:

```bash
curl http://127.0.0.1:8000/health
```

The runtime project root can be configured through:

```text
MRW_PROJECT_ROOT
```

Inside the current container image this is configured as:

```text
/app
```

---

## Model Development

Several model configurations were explored during development.

These included:

- macroeconomic-only models
- CPI momentum features
- real-rate proxy features
- labour-market features
- market-only models
- hierarchical CHANGE/HOLD approaches
- transformed hike/cut pressure features
- probability threshold policies

The strongest practical results came from combining short-term market pricing with labour-market information.

Detailed experimentation remains available in the notebooks.

---

## Historical Prediction Warning

Historical predictions generated using the final production model should **not** automatically be interpreted as out-of-sample predictions.

The production model is trained on all currently available historical observations.

Therefore, querying a historical meeting may involve a model that was later trained using that meeting.

For defensible historical performance estimates, refer to the expanding-window walk-forward evaluation results.

Future forecasts stored before RBA decisions will provide genuinely unseen observations.

---

## Limitations

### Small Dataset

RBA decisions occur only a limited number of times per year.

The number of historical CUT and HIKE events is therefore relatively small compared with typical machine-learning classification datasets.

### Probability Calibration

The output probabilities should not currently be interpreted as calibrated market-implied probabilities.

### HOLD False Positives

The current model is sensitive to potential rate-change conditions and can over-predict CUT or HIKE outcomes during HOLD periods.

### Mortgage Assumptions

Mortgage repayment calculations currently assume:

- principal-and-interest repayments
- constant remaining loan term
- full lender pass-through of the supplied rate change
- no offset account
- no redraw effects
- no lender-specific repayment policy

Future versions will model these more realistically.

### Data Freshness

The API flags market observations older than seven days or labour releases older than 45 days. The API image bundles the processed files and model artifacts, so a failed deployment can leave the hosted API serving an earlier snapshot.

## Automation

| GitHub Actions workflow | Trigger | Behaviour |
| --- | --- | --- |
| [CI](.github/workflows/ci.yml) | Pull requests and pushes to main | Run Python tests and build the Docker image |
| [Refresh](.github/workflows/refresh.yml) | Sunday–Thursday at 21:30 UTC, or manually | Update market and labour data, resolve pending outcomes, retrain on new decisions and check for missing historical summaries |
| [Live forecast](.github/workflows/live-forecast.yml) | Daily at 22:30 UTC, or manually | Check the meeting calendar and record forecasts due that day |

The scheduled workflows share a concurrency group. After tests pass, each commits changed runtime files to main and triggers the Render deployment hook if there are changes. Configure `RENDER_DEPLOY_HOOK_URL` for deployment and `GROQ_API_KEY` for AI commentary in GitHub Actions secrets. After retraining, the refresh workflow installs the optional benchmark dependencies, trains both CatBoost models from the same snapshots and regenerates both Models reports before testing and committing. The live runner installs the optional `challenger` extra and reads the two tracked files under `models/challengers/`. If CatBoost is unavailable, the production forecast can still be recorded. A failed benchmark stops publication. The frontend reads the report at build time, so the new scores appear after the next frontend deployment.

To run a local data refresh, use `python -m mortgage_rate_watch.pipeline.refresh`. It downloads public data and can rewrite local CSV files and model artifacts. With a configured Groq key, missing historical summaries may consume API quota. This command alone does not publish changes.

## Roadmap

- Evaluate probability calibration and the effect of class weighting.

---

## Project Goals

This project is designed to demonstrate practical ML engineering skills across:

- data ingestion
- time-aware feature engineering
- leakage prevention
- model evaluation
- production Python
- prediction serving
- automated testing
- containerisation
- deployment
- MLOps
- cloud architecture

The emphasis is on building a maintainable end-to-end ML system rather than optimising a single notebook metric.

---

## Disclaimer

This project is for educational and experimental purposes only.

It is not financial advice, investment advice, lending advice, or a prediction of future Reserve Bank of Australia decisions with guaranteed accuracy.

Mortgage repayment estimates are illustrative only and may differ from lender calculations.
