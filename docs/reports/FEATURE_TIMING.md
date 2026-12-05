# Feature timing: when must each input be known?

The dataset has **no timestamps and no data dictionary**, so for every input the time it was recorded is
**unknown**. This table states when each input would have to be available if the model were used in practice, and
what that implies. "Unknown" is a real finding, not a placeholder.

**Intended prediction moment (hypothetical).** Someone runs the prediction at a time `T` before the outcome they
care about. The project does not say when placement is decided, so the position of `T` relative to the placement
decision is itself unknown.

| Input | Meaning (inferred) | Needed at `T` by | Recorded when, according to the dataset | Timing risk |
|---|---|---|---|---|
| `branch` | Degree branch | Both models | Unknown. Normally fixed at admission (assumption, not shown by data) | Low if fixed at admission |
| `study_hours` | Typical daily study hours | Both models | Unknown; self-reported or measured is unknown | Self-report; may reflect a different period than `T` |
| `attendance` | Attendance percentage | Both models | Unknown: running figure to date or end-of-term total is unknown | If an end-of-term figure, not available early |
| `sleep_hours` | Typical daily sleep | Both models | Unknown | Self-report; period unknown |
| `internet_usage` | Typical daily online hours | Both models | Unknown | Self-report; period unknown |
| `assignments_completed` | Assignments completed (of an assumed 20) | Both models | Unknown: to date or whole term is unknown | If whole-term count, not available early |
| `previous_score` | An earlier academic score | Both models | Unknown which assessment "previous" refers to | Unclear; cannot judge availability |
| `extracurricular` | Takes part in activities | Both models | Unknown | Could be recorded late or after placement; a leakage risk that cannot be tested here |
| `exam_score` | An exam score | **Full model only** | Unknown which exam or when | If the exam happens near or after placement, using it would leak outcome information |
| `placement_status` (label) | Whether the student was placed | Never an input | Unknown; definition and time window not given | The relation between this time and the inputs' times is unknown |

## What this means for the two models

* **Full model**: needs all nine inputs, including `exam_score`. Whether `exam_score` exists before the outcome
  is unknown.
* **Early-warning model**: needs the same inputs **except** `exam_score`. It is a different feature set, kept as a
  separate model. **It has not been validated for use before exams.** Dropping the exam score only removes one
  input; the other inputs (`attendance`, `assignments_completed`, `previous_score`, ...) may themselves only be
  known late in a term. The dataset cannot show otherwise.
* A random train/test split cannot test timing at all, so no result in this project shows that a prediction made
  at an early time `T` would work.

## What would resolve this

A data dictionary stating, for every column, what was measured, in what unit, and the date it was recorded
relative to the placement decision, or a real dataset with timestamps.
