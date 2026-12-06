# ML: algorithm selection and accuracy

`Sangam_ML_Algorithm_Selection.ipynb` is a short walk-through of the ML pipeline: synthetic data generation, EDA, feature engineering, and
the models behind each AI feature with their held-out accuracy. The notebook has already been run, so all outputs and charts are saved in it.

## Selected algorithms (held-out split, synthetic data)

| Feature | Selected algorithm | Held-out result | Baseline / fallback |
|---|---|---|---|
| Mentor matching (KAN-46/47) | Hybrid: MiniLM embeddings + rules (`hybrid_v1`) | P@5 0.55 · MRR 0.82 · nDCG@5 0.81 | rules only: P@5 0.43 · MRR 0.67 |
| Request priority | Points rubric (`priority_points_v1`) | accuracy 0.76 · macro-F1 0.73 | best ML model (Decision Tree) 0.74 |
| Engagement drop-off (KAN-58) | Weighted risk score, fitted weights (`dropoff_weighted_v1`) | accuracy 0.97 · F1 0.96 · AUC 0.95 | 14-day rule alone: F1 0.77 |
| Session summaries (KAN-57) | Gemini (`summary_v1`) + extractive fallback | PII leak 0.00 · action-item recall 1.00 · JSON valid 10/10 | extractive: recall 1.00 |
| Ask Sangam | Gemini API over the full help bank (BM25 removed) + refusal and domain guardrails | refusal 0.98 · off-topic detection 1.00 (74 questions) | message to try again if Gemini is down |

Full tables are in `results/*.csv`. Why each algorithm was chosen is explained in the notebook, after each section.

## Embedding models compared for Mentor Match

Each model runs inside the same hybrid ranker and is scored on the 30 held-out gold requests (open models from the Hugging Face Hub):

| Model | P@3 | P@5 | MRR | nDCG@5 |
|---|---|---|---|---|
| all-MiniLM-L6-v2 (used) | 0.68 | 0.55 | 0.82 | 0.81 |
| snowflake-arctic-embed-s | 0.64 | 0.51 | 0.79 | 0.78 |
| bge-small-en-v1.5 | 0.64 | 0.51 | 0.77 | 0.78 |
| all-mpnet-base-v2 | 0.64 | 0.54 | 0.77 | 0.80 |
| e5-small-v2 | 0.58 | 0.51 | 0.76 | 0.76 |
| gte-small | 0.61 | 0.49 | 0.74 | 0.76 |
| rules only (no embeddings) | 0.50 | 0.43 | 0.67 | 0.70 |

`text-embedding-3-small` (OpenAI) and `gemini-embedding-001` are added to the same table automatically when `OPENAI_API_KEY` or
`GEMINI_API_KEYS` is set in `backend/.env`.

## Re-run

From the repository root (the backend venv has every dependency):

```bash
backend/.venv/Scripts/python backend/scripts/make_synthetic.py
```

```bash
backend/.venv/Scripts/python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=sangam ML/Sangam_ML_Algorithm_Selection.ipynb
```

Edit the notebook directly in Jupyter. The Gemini and OpenAI cells run only when `backend/.env` holds keys; otherwise they are skipped.
The synthetic data needs the `faker` package to come out identical to the committed files.

Sangam is open to IITM BS Degree-level students only, so every synthetic student is Degree level and student level is not a
priority feature.

## Caveats

* All data is synthetic. The labels come from written rubrics with 5–7 % deliberate noise. Hand-check the gold set before calling it
  human-labelled.
* The test sets are small (30 / 54 / 33 items), so differences of a few points are within noise.
