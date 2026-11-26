# रेलPulse ETA learning lab

This folder is where we inspect historical runs and learn to build an ETA model. The first prediction target is **arrival delay at the next station**, measured in minutes.

## The beginner model picture

- A training example is one point-in-time prediction opportunity on a train journey.
- **Features (`X`)** are the facts we could know at that moment, such as the train's latest reported departure delay, the scheduled time to the next station, train category, weekday, and scheduled hour.
- **Target (`y`)** is the next station's actual arrival delay. It is the answer we want the model to learn to predict.
- A regression model estimates a number. Here that number is minutes of delay.
- We fit the model on earlier journeys and evaluate on later journeys. This chronological split better matches the future use case and helps prevent information from the same journey leaking into both sides.
- A simple baseline gives us a reference point. A Random Forest is useful only if it improves on that reference on unseen journeys.

## Data source

Initial inspection uses eight selected daily files from the current NTES collection in [pjay-in/indian-railways-delays](https://huggingface.co/datasets/pjay-in/indian-railways-delays), covering journey dates 2026-10-29 through 2026-11-22. Its dataset card lists CC BY 4.0. The card says daily files are collected from NTES after runs finish; it also warns that some station times are filled or estimated. `arrival_reported`, `departure_reported`, and `run_quality` help distinguish reported values from estimates.

The repository contains daily Parquet files. Start with one day, then choose a limited set of dates for a chronological model demonstration. Raw files are ignored by Git under `data/raw/`; generated examples and model artifacts are also local-only. Do not treat the model scores from this project sample as evidence of production accuracy.

**Attribution:** Data by pjay-in, “Indian Railways train delays,” Hugging Face Datasets, CC BY 4.0. Retain this attribution if redistributing data-derived work.

## First modeling run

The selected sample has 1,264,502 station rows. Point-in-time feature preparation retained 610,513 examples after requiring completed runs, adjacent station sequences, reported current departures and next arrivals, valid timestamp order and scheduled segment duration, and delay values within ±12 hours. Journeys dated before 2026-11-18 formed the training set (468,381 examples); 142,132 examples from 2026-11-18 onward formed the chronological holdout.

| Model | Holdout MAE | Holdout RMSE |
| --- | ---: | ---: |
| Carry-forward current departure delay | 7.51 min | 14.66 min |
| Random Forest | 6.55 min | 12.89 min |

On this selected sample, Random Forest reduced MAE by about 12.8% relative to the carry-forward baseline. Most forest importance (about 98.8%) was assigned to current departure delay. These are exploratory scores on limited dates, not a guarantee of live ETA performance. The notebook `notebooks/02_next_station_delay.ipynb` contains the modeling workflow.

## Local setup

From the project root:

```sh
cd ml
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter lab
```

Use `notebooks/01_data_inspection.ipynb` for the guided inspection and `notebooks/02_next_station_delay.ipynb` for feature preparation, the baseline, Random Forest, and chronological evaluation.

## Export a model for local API inference

After setting up the ML environment and placing the selected Parquet files in `data/raw/`, run:

```sh
python -m src.train_model
```

This repeats the chronological comparison and saves a versioned model bundle to the ignored `artifacts/next_station_delay.joblib` file. The bundle includes the preprocessing pipeline, feature names, source filenames, library version, and holdout metrics. Keep training and inference on compatible scikit-learn versions; do not load joblib artifacts from untrusted sources. The Django endpoint returns a clear 503 response when the artifact is missing.
