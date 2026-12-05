"""Black-box smoke test of a running service (standard library only).

    python scripts/smoke_test.py http://127.0.0.1:8000 [--wait SECONDS]

Exit code 0 only if the service is live AND ready AND answers a real prediction consistently.
Used by CI against the Docker container and usable locally against `uvicorn app.main:app --app-dir backend`.
Sends only a synthetic example student; prints no response bodies beyond a short summary.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

STUDENT = {"student_id": "STU01978", "branch": "CSE", "study_hours": 5.5, "attendance": 85, "sleep_hours": 7,
           "internet_usage": 3, "assignments_completed": 8, "previous_score": 78, "extracurricular": "Yes", "exam_score": 82}


def call(base, path, body=None):
    request = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def check(condition, message):
    if not condition:
        print(f"SMOKE TEST FAILED: {message}", file=sys.stderr)
        sys.exit(1)
    print(f"  ok: {message}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base_url")
    parser.add_argument("--wait", type=float, default=30, help="seconds to wait for the service to become ready")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    deadline = time.time() + args.wait
    while True:
        try:
            status, body = call(base, "/ready")
            if status == 200 or time.time() > deadline:
                break
        except (urllib.error.URLError, ConnectionError, OSError):
            if time.time() > deadline:
                check(False, "service did not become reachable in time")
        time.sleep(1)
    check(call(base, "/live")[0] == 200, "/live answers 200")
    check(status == 200 and body.get("model_loaded") is True, f"/ready answers 200 with model_loaded=true (got {status})")
    status, body = call(base, "/health")
    check(status == 200 and body.get("model_loaded") is True, "/health agrees with /ready")
    status, info = call(base, "/model-info")
    check(status == 200 and set(info["variants"]) == {"full", "early"}, "/model-info lists both models")
    status, result = call(base, "/predict", STUDENT)
    check(status == 200 and 0 <= result["placement_probability"] <= 1, "/predict returns a probability")
    check(result["model_variant"] == "full" and len(result["top_factors"]) == 4 and "reference_student" in result["explanation"],
          "prediction includes the explanation and its reference student")
    check("synthetic" in result["data_notice"].lower(), "prediction carries the synthetic-data notice")
    status, early = call(base, "/predict", {k: v for k, v in STUDENT.items() if k != "exam_score"})
    check(status == 200 and early["model_variant"] == "early", "omitting exam_score selects the early model")
    status, error = call(base, "/predict", {**STUDENT, "study_hours": 99})
    check(status == 422 and error["error"]["code"] == "invalid_input" and "99" not in json.dumps(error), "out-of-range input gives a structured 422 that does not echo it")
    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
