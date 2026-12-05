---
title: Technical Skills Roadmap for Analytics, SWE and ML
category: skills
source_id: kb-skills-roadmap
audience: Students building job-ready foundations over 8 to 16 weeks
---

# Technical Skills Roadmap: SQL, Python, Stats, BI & ML

Building job-ready skills works best in sequential milestones where every topic ends in a small, verifiable artifact rather than passive video watching.

## Phase 1: Structured Data & SQL Fluency (Weeks 1–3)

- **SQL Must-Knows:**
  - `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, `DISTINCT`
  - Aggregations with `GROUP BY` and filtering groups with `HAVING`
  - `INNER JOIN`, `LEFT JOIN`, self-joins, and handling `NULL` values accurately
  - Common Table Expressions (`WITH` clauses) for readable multi-step queries
  - Window functions: `ROW_NUMBER()`, `RANK()`, `DENSE_RANK()`, running totals, `LAG()`, `LEAD()`
- **Verification Milestone:** Solve 30 medium SQL problems on real multi-table schemas (orders, users, sessions, subscriptions) and document 5 business analysis queries with sample outputs.

## Phase 2: Python for Data & Clean Code (Weeks 4–6)

- **Core Python Habits:** Functions, modular files, dictionaries/lists/sets, virtual environments (`.venv`), error handling, and clean PEP 8 style.
- **Data Manipulation (`pandas` & `numpy`):**
  - Reading messy CSV/JSON datasets, diagnosing missingness vs. invalid range values, avoiding silent data clipping.
  - Group-by summaries, merging tables, date/time resampling, and vectorized operations.
  - Understanding **why data leakage happens** when scaling or imputing before train/test splitting.

## Phase 3: Statistics, Visualization & Storytelling (Weeks 7–9)

- **Applied Statistics:** Distributions, median vs. mean on skewed metrics, confidence intervals (bootstrap and Wilson intervals for proportions), correlation vs. causation, Type I/II errors, and Simpson's paradox.
- **BI & Visualization:** Choose clear chart types (bars for comparisons, lines for time trends, calibration/scatter plots), label axes/units plainly, and write 3-line executive takeaways highlighting uncertainty.

## Phase 4: Practical ML & Engineering Readiness (Weeks 10–14)

- **Modeling Discipline:**
  - Always establish a simple baseline first (majority rate, Logistic Regression, Ridge/Linear Regression).
  - Use `scikit-learn` `Pipeline` + `ColumnTransformer` so preprocessing lives cleanly inside cross-validation.
  - Evaluate with metric suites matching the problem: ROC-AUC, PR-AUC, log loss, Brier score, calibration error, and threshold trade-offs—not accuracy alone.
- **Deployment Discipline:** Wrap inference behind typed schemas (FastAPI + Pydantic), artifact checksum/version validation, health checks, and automated tests (`pytest` + frontend tests).
