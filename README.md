# RBA Mortgage Rate Watch

End-to-end machine learning application for forecasting Reserve Bank of Australia cash-rate decisions using point-in-time market and labour data, with walk-forward evaluation, containerised deployment, and mortgage repayment impact modelling.

> **Status:** Active development  
> **Current model:** v0.5  
> **Supported forecast horizons:** T-1 and T-7 days before an RBA decision

---

## Overview

RBA Mortgage Rate Watch forecasts upcoming Reserve Bank of Australia cash-rate decisions:

- `CUT`
- `HOLD`
- `HIKE`

The project focuses on two practical questions:

1. **What is the model's outlook for an upcoming RBA decision?**
2. **What could a rate move mean for an Australian household mortgage repayment?**

The project is designed as an end-to-end ML system rather than a standalone modelling notebook.

It includes:

- point-in-time-safe data ingestion
- feature engineering
- historical forecast snapshots
- walk-forward model evaluation
- fixed forecast horizons
- reusable prediction services
- mortgage repayment modelling
- automated tests
- containerised deployment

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

```text
RBA / ABS / market data
        ↓
data ingestion
        ↓
point-in-time feature engineering
        ↓
historical forecast snapshots
        ↓
expanding-window walk-forward evaluation
        ↓
T-1 and T-7 models
        ↓
model artifacts
        ↓
prediction service
        ↓
mortgage impact calculator
        ↓
containerised application
```

---

## Tech Stack

- Python 3.11
- pandas
- NumPy
- scikit-learn
- joblib
- pytest
- Docker
- Jupyter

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

Performance is evaluated using expanding-window walk-forward testing from 2018 onward.

Latest results:

| Horizon | Accuracy | Balanced Accuracy | CUT Recall | HOLD Recall | HIKE Recall |
| ------- | -------: | ----------------: | ---------: | ----------: | ----------: |
| T-1     |    0.607 |             0.708 |      0.778 |       0.524 |       0.824 |
| T-7     |    0.528 |             0.671 |      0.778 |       0.413 |       0.824 |
| T-14    |    0.337 |             0.521 |      0.667 |       0.190 |       0.706 |
| T-30    |    0.371 |             0.583 |      0.778 |       0.206 |       0.765 |

The production system currently exposes only T-1 and T-7.

### Interpretation

The current model is relatively sensitive to historical rate-change conditions.

It performs better at identifying historical CUT and HIKE events than HOLD events, while producing additional false rate-change signals during some HOLD periods.

This trade-off is visible in the lower HOLD recall.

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

```text
rba-mortgage-rate-watch/
│
├── data/
│   ├── raw/
│   └── processed/
│
├── models/
│   ├── rate_direction_v05_h1.joblib
│   └── rate_direction_v05_h7.joblib
│
├── notebooks/
│   ├── 01_rba_decisions.ipynb
│   ├── 02_model_v01.ipynb
│   ├── 04_model_v03.ipynb
│   └── 05_model_v04_market.ipynb
│
├── src/
│   └── mortgage_rate_watch/
│       ├── api/
│       │   └── app.py
│       │
│       ├── features/
│       │   ├── build_dataset.py
│       │   └── build_forecast_snapshots.py
│       │
│       ├── ingestion/
│       │   ├── abs_cpi.py
│       │   ├── abs_cpi_release.py
│       │   ├── abs_labour_force.py
│       │   ├── rba.py
│       │   ├── rba_decision_dates.py
│       │   └── rba_market_rates.py
│       │
│       ├── modeling/
│       │   ├── evaluate.py
│       │   ├── evaluate_horizons.py
│       │   ├── predict.py
│       │   ├── train.py
│       │   └── train_horizons.py
│       │
│       ├── mortgage/
│       │   └── calculator.py
│       │
│       ├── tests/
│       │   ├── test_api.py
│       │   └── test_mortgage.py
│       │
│       └── config.py
│
├── Dockerfile
├── pyproject.toml
└── README.md
```

---

## Installation

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/rba-mortgage-rate-watch.git
cd rba-mortgage-rate-watch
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

Start the application:

```bash
python -m uvicorn mortgage_rate_watch.api.app:app --reload
```

The service will be available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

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

The current deployment bundles processed data and trained model artifacts with the application.

Automated ingestion and independent model/data storage are planned.

---

## Roadmap

### Completed

- [x] RBA decision ingestion
- [x] ABS labour-force ingestion
- [x] RBA market-rate ingestion
- [x] point-in-time feature engineering
- [x] historical forecast snapshots
- [x] expanding-window walk-forward evaluation
- [x] T-1 forecasting model
- [x] T-7 forecasting model
- [x] prediction service
- [x] mortgage repayment calculator
- [x] automated tests
- [x] Docker containerisation

### Next

- [ ] public deployment
- [ ] data-status endpoint
- [ ] data freshness validation
- [ ] automated data ingestion
- [ ] CI/CD
- [ ] persist genuine live forecasts
- [ ] T-7 → T-1 probability movement
- [ ] mortgage profile support
- [ ] offset-account modelling
- [ ] ±25 bp / ±50 bp scenario explorer
- [ ] frontend dashboard
- [ ] forecast alerts
- [ ] AWS deployment
- [ ] cloud model and data artifact storage

---

## Planned Production Architecture

The first public version uses a containerised application.

The longer-term architecture is expected to evolve toward:

```text
GitHub
  ↓
CI/CD
  ↓
Docker image
  ↓
AWS ECR
  ↓
ECS / Fargate
  ↓
application service
  ↓
S3 / database
  ├── processed data
  ├── model artifacts
  └── forecast history

EventBridge
  ↓
scheduled ingestion / refresh

CloudWatch
  ↓
logging and monitoring
```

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
