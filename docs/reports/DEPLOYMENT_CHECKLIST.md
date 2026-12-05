# Deployment checklist: updating GitHub and redeploying Render (manual)

Nothing in this project has been pushed to GitHub or deployed to Render by the person or tool that prepared it. Both steps are yours.
The statuses below were observed while preparing this release and may have changed.

| Item | Observed status |
|---|---|
| GitHub repository `https://github.com/Manassahu01/Student_placement_Prediction_app` | Reachable and public (checked when this release was prepared). Branch `main`, 3 commits. It still holds the **earlier project**: a decision-tree README, `Decision_Tree.ipynb`, `columns.joblib`, `placement_model.joblib`, a flat layout, no `placement/` package, no `models/` directory, no CI. About box empty. |
| Render application `https://student-placement-prediction-app.onrender.com/` | **Could not be checked** from the preparation environment (network access to it was blocked, and Render disallows automated fetching). Whether it is running, and which version, is unknown. Treat it as running the earlier version until you verify otherwise. |

## 1. Review the ZIP

1. Unzip it. The folder `app/` **is the project root**: copy its *contents* into the repository root, not the `app/` folder itself.
2. Skim `README.md`, `docs/OPERATIONS.md` and `docs/CLAIMS_VS_EVIDENCE.md`.
3. Confirm these exist (the service refuses to start without the three model files): `models/metadata.json`, `models/placement_full.joblib`, `models/placement_early.joblib`, `requirements.txt`, `constraints.txt`, `Dockerfile`, `.dockerignore`, `render.yaml`, `app.py`, `placement/`, `templates/index.html`, `.gitattributes`.
4. Confirm there is **no** `.env`, key, token or local virtual environment in what you will commit. The project has no secrets; `.gitignore` already excludes `.env*`, `.venv/`, caches and `node_modules/`.

## 2. Check it locally first (about 5 minutes)

```bash
python -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements-dev.txt -c constraints.txt
python -m placement.artifacts                              # must print "Artifacts OK"
python -m pytest -q && ruff check .
python -m uvicorn app:app &                                 # then:
python scripts/smoke_test.py http://127.0.0.1:8000          # must print SMOKE TEST PASSED
```

If `python -m placement.artifacts` reports `runtime_incompatible`, your Python environment differs from the pinned one; fix the environment, do not edit the pins (see `docs/OPERATIONS.md`).

## 3. Update the GitHub repository

1. Use a branch, not `main`: `git clone` (or open your clone), `git checkout -b final-update`. Confirm `main` is the branch you intend to release to.
2. **Remove the obsolete files** from the repository so nothing contradicts the new project:
   `git rm Decision_Tree.ipynb columns.joblib placement_model.joblib`
   (the new notebook is `Placement_Analysis.ipynb`; the models now live in `models/`).
3. Copy the ZIP's contents over the repository (this replaces `README.md`, `app.py`, `train_model.py`, `requirements.txt`, `.gitignore`, `templates/`, and keeps `LICENSE` and `student_performance_dataset.csv`). Do not copy `tests/frontend/node_modules` if you created it.
4. Review: `git status` and `git diff --stat`. Check that no secret or local file is staged: `git diff --cached --name-only | grep -Ei '\.env|secret|token|key' || echo "none"`.
5. Check the model files are unchanged by Git: after committing, `python -m placement.artifacts` must still print "Artifacts OK" in a fresh clone (the `.gitattributes` file keeps `*.joblib` binary).
6. Commit, push the branch and open a pull request. **GitHub Actions has not run on this code yet**: the workflows are untested on GitHub. Expect to confirm that the `lint`, `test`, `frontend` and `docker` jobs pass, and fix anything that differs from this environment before merging.
7. Merge to `main` once the checks are green.
8. Optional, after the Render deployment is verified: set the repository *About* description, website (the Render URL) and topics.

## 4. Redeploy on Render

You can keep your existing service (and URL) or create a new Docker service. Choose one.

**Option A: keep the existing service (keeps the URL)**
1. In the Render dashboard open the service `student-placement-prediction-app` and check its *Settings*.
2. Build command: `pip install -r requirements.txt -c constraints.txt`
3. Start command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
4. Health check path: `/health`
5. Environment: set `PLACEMENT_STRICT_STARTUP=1`. Make sure the service uses Python 3.12 (Render documents a `PYTHON_VERSION` environment variable; check Render's current documentation for the exact format) because the pinned libraries need 3.11 or newer and only 3.12 was verified.
6. Deploy: *Manual Deploy* then *Deploy latest commit* (use *Clear build cache & deploy* if the first build reuses old packages).

**Option B: Docker via the Blueprint**
1. *New* then *Blueprint*, choose the repository; Render reads `render.yaml` (a Docker web service named `student-placement-prediction-app`). The final URL is assigned by Render and may differ from the intended one if the name is taken (for example by your old service). To keep the exact URL, delete or rename the old service first.
2. The image is built from the `Dockerfile` (validates the model files during the build; does not train).

Free instances sleep when idle; the first request after a pause can take a minute.

## 5. Verify the deployment

Replace `$URL` with the service URL.

```bash
curl -i $URL/live                      # 200 {"status":"alive"}
curl -i $URL/ready                     # 200 with "model_loaded": true  (503 means the models are not usable: read the error code)
curl -s $URL/model-info | python -m json.tool | head -40
python scripts/smoke_test.py $URL --wait 120
```

* In `/model-info` check that `data_disclosure` says the data is synthetic and that `trained_at` equals the value in your local `models/metadata.json` (this proves the **new** build is the one answering, not the old one). `artifact.runtime` should show scikit-learn 1.8.0.
* In a browser: the amber *Demo on synthetic data* banner, the "What this estimate is most sensitive to" panel, and the footer links to the repository. Choose branch *Other* to see a notice appear.
* Open `$URL/docs` for the API documentation.
* Record what you verified and when, then update the "Deployment status" section of `README.md` yourself if you want it to say the deployment is live. Until then it says only that the URL is the intended one.

## 6. Check the logs

In Render's *Logs*, look for:

| You see | Meaning |
|---|---|
| `Application startup complete.` | The service started. |
| `Model artifacts are not usable [code]` or the process exiting at start | The model files or the environment are wrong. The code (`artifacts_missing`, `runtime_incompatible`, `artifact_corrupt`, ...) and its fix are in `docs/OPERATIONS.md`. |
| `ModuleNotFoundError` or pip resolver errors | The build did not use `requirements.txt` with `constraints.txt`. |
| Out-of-memory kills on a small instance | Reduce `WEB_CONCURRENCY` to 1. |

## 7. Rolling back

Render keeps previous deploys: use *Rollback* on the service. In Git, revert the merge commit. The old project's files remain in the Git history.
