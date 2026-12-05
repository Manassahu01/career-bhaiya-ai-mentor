"""Load and validate the saved model artifacts. Read-only: never writes or trains.

Validate with CLI: ``python -m app.ml.artifacts [DIR]`` (from ``backend/`` or with ``PYTHONPATH=backend``).
"""

from __future__ import annotations

import hashlib
import importlib.metadata as importlib_metadata
import json
import math
import platform
import sys
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import MODELS_DIR_ENV, default_models_dir, strict_startup
from app.core.exceptions import ArtifactError
from app.ml.thresholds import resolve_threshold

ARTIFACT_SCHEMA_VERSION = 1
SUPPORTED_SCHEMA_VERSIONS = (1,)
VARIANTS = ("full", "early")
FILES = {"metadata": "metadata.json", "full": "placement_full.joblib", "early": "placement_early.joblib"}
TRACKED_LIBRARIES = ("scikit-learn", "numpy", "pandas", "scipy", "joblib")
REQUIRED_TOP_LEVEL = (
    "artifact_schema_version", "trained_at", "n_students", "data", "evaluation",
    "runtime", "artifact_files", "variants",
)
REQUIRED_VARIANT = ("selected_model", "features", "baseline", "threshold", "metrics", "calibration", "comparison")


@dataclass
class LoadedArtifacts:
    models: dict
    metadata: dict
    thresholds: dict
    warnings: list = field(default_factory=list)


class ModelRuntime:
    """In-memory holder for validated model artifacts and startup error state."""

    def __init__(self) -> None:
        self.models: dict = {}
        self.metadata: dict = {}
        self.thresholds: dict = {}
        self.warnings: list[str] = []
        self.error: ArtifactError | None = None

    @property
    def ready(self) -> bool:
        return self.error is None and bool(self.models)

    def load(self, models_dir: Path | str | None = None, environ=None) -> None:
        try:
            loaded = load_artifacts(models_dir, environ)
        except ArtifactError as error:
            self.error = error
            return
        self.models.update(loaded.models)
        self.metadata.update(loaded.metadata)
        self.thresholds.update(loaded.thresholds)
        self.warnings = list(loaded.warnings)


def library_version(name: str) -> str | None:
    try:
        return importlib_metadata.version(name)
    except importlib_metadata.PackageNotFoundError:
        return None


def runtime_versions() -> dict:
    """The interpreter and library versions that matter for pickled models."""
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "libraries": {name: library_version(name) for name in TRACKED_LIBRARIES},
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(models_dir: Path) -> dict:
    """SHA-256 and size of each model file; written into metadata by the training script."""
    return {
        FILES[v]: {"sha256": sha256_file(models_dir / FILES[v]), "bytes": (models_dir / FILES[v]).stat().st_size}
        for v in VARIANTS
    }


def _major(version: str | None) -> str | None:
    return None if version is None else version.split(".")[0]


def check_runtime(recorded: dict) -> list[str]:
    """Raise ArtifactError for an incompatible runtime; return warnings for tolerable differences."""
    if not isinstance(recorded, dict) or "libraries" not in recorded:
        raise ArtifactError("metadata_invalid", "metadata.json has no recorded runtime versions.")
    now = runtime_versions()
    rec = recorded["libraries"]
    sk_rec, sk_now = rec.get("scikit-learn"), now["libraries"]["scikit-learn"]
    if sk_rec != sk_now:
        raise ArtifactError(
            "runtime_incompatible",
            f"The models were built with scikit-learn {sk_rec} but this environment has {sk_now}. "
            "Pickled scikit-learn models are not portable across versions.",
        )
    np_rec, np_now = rec.get("numpy"), now["libraries"]["numpy"]
    if _major(np_rec) != _major(np_now):
        raise ArtifactError(
            "runtime_incompatible",
            f"The models were built with numpy {np_rec} but this environment has numpy {np_now} (different major version).",
        )
    warnings = []
    for name in ("numpy", "pandas", "scipy", "joblib"):
        if rec.get(name) != now["libraries"][name]:
            warnings.append(
                f"{name} {now['libraries'][name]} differs from the build environment ({rec.get(name)}); predictions were not re-verified."
            )
    if recorded.get("python", "").rsplit(".", 1)[0] != now["python"].rsplit(".", 1)[0]:
        warnings.append(f"Python {now['python']} differs from the build environment ({recorded.get('python')}).")
    return warnings


def _read_metadata(models_dir: Path) -> dict:
    path = models_dir / FILES["metadata"]
    if not models_dir.is_dir() or not path.is_file():
        missing = [name for name in FILES.values() if not (models_dir / name).is_file()]
        raise ArtifactError(
            "artifacts_missing",
            "Required model artifacts were not found: "
            + ", ".join(missing)
            + f". Looked in the models directory ({MODELS_DIR_ENV} or backend/artifacts).",
        )
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ArtifactError("metadata_invalid", f"metadata.json could not be read as JSON ({type(error).__name__}).") from None
    if not isinstance(meta, dict):
        raise ArtifactError("metadata_invalid", "metadata.json is not a JSON object.")
    return meta


def _validate_metadata(meta: dict) -> None:
    version = meta.get("artifact_schema_version")
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise ArtifactError(
            "artifact_schema_unsupported",
            f"The artifacts use schema version {version!r}; this service supports {list(SUPPORTED_SCHEMA_VERSIONS)}. "
            "They were produced by a different version of the project.",
        )
    missing = [k for k in REQUIRED_TOP_LEVEL if k not in meta]
    variants = meta.get("variants", {})
    if not isinstance(variants, dict) or set(variants) != set(VARIANTS):
        missing.append("variants.full/early")
    else:
        for v in VARIANTS:
            missing += [f"variants.{v}.{k}" for k in REQUIRED_VARIANT if k not in variants[v]]
    if missing:
        raise ArtifactError("metadata_invalid", "metadata.json is missing required fields: " + ", ".join(missing) + ".")


def _verify_files(models_dir: Path, meta: dict) -> None:
    manifest = meta["artifact_files"]
    for v in VARIANTS:
        name = FILES[v]
        path = models_dir / name
        if not path.is_file():
            raise ArtifactError("artifacts_missing", f"Required model artifact {name} was not found.")
        expected = manifest.get(name, {}).get("sha256")
        if expected is None:
            raise ArtifactError("metadata_invalid", f"metadata.json has no checksum for {name}.")
        if sha256_file(path) != expected:
            raise ArtifactError(
                "artifact_corrupt",
                f"{name} does not match the checksum recorded in metadata.json. It may be truncated, partially written, "
                "or from a different training run than the metadata.",
            )


def _load_models(models_dir: Path, meta: dict) -> dict:
    import joblib
    import numpy as np
    import pandas as pd

    loaded_models = {}
    for v in VARIANTS:
        name = FILES[v]
        try:
            model = joblib.load(models_dir / name)
        except Exception as error:  # noqa: BLE001
            raise ArtifactError("artifact_unreadable", f"{name} could not be loaded ({type(error).__name__}).") from None
        details = meta["variants"][v]
        features = list(details["features"])
        if "gender" in features:
            raise ArtifactError(
                "artifact_feature_mismatch",
                f"The {v} model lists gender as an input; gender must never be a model input.",
            )
        if list(getattr(model, "feature_names_in_", [])) != features:
            raise ArtifactError(
                "artifact_feature_mismatch",
                f"The {v} model's input columns do not match the feature list in metadata.json.",
            )
        try:
            row = pd.DataFrame([{c: details["baseline"][c] for c in features}])[features]
            p = float(model.predict_proba(row)[0, 1])
        except Exception as error:  # noqa: BLE001
            raise ArtifactError(
                "artifact_smoke_test_failed",
                f"The {v} model could not score the stored reference student ({type(error).__name__}).",
            ) from None
        if not (math.isfinite(p) and 0.0 <= p <= 1.0) or not np.isfinite(p):
            raise ArtifactError(
                "artifact_smoke_test_failed",
                f"The {v} model returned an invalid probability for the reference student.",
            )
        loaded_models[v] = model
    return loaded_models


def resolve_thresholds(meta: dict, environ=None) -> dict:
    try:
        return {v: resolve_threshold(v, d, environ) for v, d in meta["variants"].items()}
    except ValueError as error:
        raise ArtifactError(
            "invalid_configuration",
            str(error),
            action="Fix the PLACEMENT_THRESHOLD* environment variable (a number strictly between 0 and 1) or unset it.",
        ) from None


def load_artifacts(models_dir: Path | str | None = None, environ=None) -> LoadedArtifacts:
    """Validate and load the artifacts. Never writes, never trains."""
    resolved_dir = Path(models_dir) if models_dir is not None else default_models_dir(environ)
    meta = _read_metadata(resolved_dir)
    _validate_metadata(meta)
    warnings = check_runtime(meta["runtime"])
    _verify_files(resolved_dir, meta)
    loaded_models = _load_models(resolved_dir, meta)
    return LoadedArtifacts(
        models=loaded_models,
        metadata=meta,
        thresholds=resolve_thresholds(meta, environ),
        warnings=warnings,
    )


def main(argv=None) -> int:
    """Validate artifacts and exit 0 (ok) or 1 (with a diagnostic)."""
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        loaded = load_artifacts(args[0] if args else None)
    except ArtifactError as error:
        print(f"ARTIFACTS NOT USABLE [{error.code}]: {error.message}\n  -> {error.action}", file=sys.stderr)
        return 1
    meta = loaded.metadata
    summary = ", ".join(f"{v}: {d['selected_model']}" for v, d in meta["variants"].items())
    print(
        f"Artifacts OK: schema v{meta['artifact_schema_version']}, trained {meta['trained_at']}, "
        f"models {{{summary}}}, thresholds {loaded.thresholds}"
    )
    for warning in loaded.warnings:
        print(f"  warning: {warning}")
    return 0


__all__ = [
    "ARTIFACT_SCHEMA_VERSION",
    "ArtifactError",
    "FILES",
    "LoadedArtifacts",
    "MODELS_DIR_ENV",
    "ModelRuntime",
    "SUPPORTED_SCHEMA_VERSIONS",
    "TRACKED_LIBRARIES",
    "VARIANTS",
    "build_manifest",
    "check_runtime",
    "default_models_dir",
    "library_version",
    "load_artifacts",
    "main",
    "resolve_thresholds",
    "runtime_versions",
    "sha256_file",
    "strict_startup",
]


if __name__ == "__main__":
    raise SystemExit(main())
