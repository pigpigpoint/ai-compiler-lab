#!/usr/bin/env python3
"""Strict sequential stage gate for the AI Compiler Lab questline.

Only `unlock` may advance the state machine, and it does so only after:
  1. every previous stage is COMPLETED;
  2. the current stage has no template/missing evidence;
  3. every test command exits with code 0;
  4. the measurement command exits with code 0 and passes threshold checks;
  5. all evidence files pass schema/content validation.

State is stored in `.quest/state.json` with a SHA-256 integrity hash and a
hash-chained transition log. Editing the state file by hand is detected.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
QUESTLINE_PATH = ROOT / "questline.json"
STATE_DIR = ROOT / ".quest"
STATE_PATH = STATE_DIR / "state.json"

STATUS_LOCKED = "LOCKED"
STATUS_ACTIVE = "ACTIVE"
STATUS_COMPLETED = "COMPLETED"
STAGE_STATUSES = {STATUS_LOCKED, STATUS_ACTIVE, STATUS_COMPLETED}

NATIVE_MODES = {"native"}
FALLBACK_MODES = {"static", "fallback", "unavailable"}


class GateError(RuntimeError):
    """Fatal configuration or state error."""


@dataclass
class ValidationResult:
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.blockers

    def extend(self, other: "ValidationResult") -> None:
        self.blockers.extend(other.blockers)
        self.warnings.extend(other.warnings)
        self.notes.extend(other.notes)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def canonical_json(payload: Any) -> str:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def repo_path(relative: str) -> Path:
    path = (ROOT / relative).resolve()
    try:
        path.relative_to(ROOT)
    except ValueError as exc:
        raise GateError(
            f"Path escapes repository root: {relative!r}"
        ) from exc
    return path


def relpath(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT))


# ---------------------------------------------------------------------------
# Questline loading
# ---------------------------------------------------------------------------


def load_questline() -> dict[str, Any]:
    if not QUESTLINE_PATH.is_file():
        raise GateError(f"Missing questline config: {QUESTLINE_PATH}")
    try:
        questline = json.loads(QUESTLINE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise GateError(f"Invalid JSON in questline.json: {exc}") from exc

    if not isinstance(questline, dict):
        raise GateError("questline.json must contain a JSON object")
    stages = questline.get("stages")
    if not isinstance(stages, list) or not stages:
        raise GateError("questline.json must contain a non-empty stages list")

    seen_slugs: set[str] = set()
    for expected_id, stage in enumerate(stages, start=1):
        if not isinstance(stage, dict):
            raise GateError(f"Stage #{expected_id} must be an object")
        if stage.get("id") != expected_id:
            raise GateError(
                f"Stage ids must be contiguous starting at 1; "
                f"expected {expected_id}, got {stage.get('id')!r}"
            )
        slug = stage.get("slug")
        if not isinstance(slug, str) or not slug:
            raise GateError(f"Stage {expected_id} is missing a slug")
        if slug in seen_slugs:
            raise GateError(f"Duplicate stage slug: {slug}")
        seen_slugs.add(slug)
        if not isinstance(stage.get("evidence"), list) or not stage["evidence"]:
            raise GateError(f"Stage {expected_id} must declare evidence files")

    rules = questline.get("rules", {})
    if not isinstance(rules, dict):
        raise GateError("questline.json rules must be an object")
    return questline


def find_stage(questline: dict[str, Any], stage_id: int) -> dict[str, Any]:
    for stage in questline["stages"]:
        if stage["id"] == stage_id:
            return stage
    raise GateError(f"Unknown stage id: {stage_id}")


def stage_count(questline: dict[str, Any]) -> int:
    return len(questline["stages"])


# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------


def compute_state_hash(state: dict[str, Any]) -> str:
    payload = {key: value for key, value in state.items() if key != "state_hash"}
    return sha256_text(canonical_json(payload))


def compute_transition_hash(transition: dict[str, Any]) -> str:
    payload = {
        key: value
        for key, value in transition.items()
        if key != "transition_hash"
    }
    return sha256_text(canonical_json(payload))


def make_initial_state(questline: dict[str, Any]) -> dict[str, Any]:
    now = utcnow()
    stages: list[dict[str, Any]] = []
    for index, stage in enumerate(questline["stages"]):
        stages.append(
            {
                "id": stage["id"],
                "slug": stage["slug"],
                "title": stage.get("title", ""),
                "status": STATUS_ACTIVE if index == 0 else STATUS_LOCKED,
                "completed_at": None,
                "evidence_digest": None,
            }
        )
    state: dict[str, Any] = {
        "schema_version": 1,
        "questline_version": questline.get("questline_version", "unknown"),
        "created_at": now,
        "updated_at": now,
        "current_stage": stages[0]["id"],
        "quest_completed": False,
        "stages": stages,
        "transitions": [],
    }
    state["state_hash"] = compute_state_hash(state)
    return state


def validate_state_invariants(
    state: dict[str, Any], questline: dict[str, Any]
) -> None:
    if not isinstance(state, dict):
        raise GateError("state.json must contain a JSON object")
    if state.get("schema_version") != 1:
        raise GateError(
            f"Unsupported state schema_version: {state.get('schema_version')!r}"
        )

    stages = state.get("stages")
    if not isinstance(stages, list):
        raise GateError("state.json is missing a stages list")
    expected_ids = [stage["id"] for stage in questline["stages"]]
    actual_ids = [item.get("id") for item in stages if isinstance(item, dict)]
    if actual_ids != expected_ids:
        raise GateError(
            "state.json stages do not match questline.json; "
            "restore the state file instead of editing it manually"
        )

    current_stage = state.get("current_stage")
    if current_stage not in expected_ids:
        raise GateError(f"Invalid current_stage: {current_stage!r}")

    for item in stages:
        if item.get("status") not in STAGE_STATUSES:
            raise GateError(
                f"Stage {item.get('id')} has invalid status "
                f"{item.get('status')!r}"
            )

    completed = state.get("quest_completed") is True
    current_index = expected_ids.index(current_stage)
    for index, item in enumerate(stages):
        status = item["status"]
        if completed:
            expected = STATUS_COMPLETED
        elif index < current_index:
            expected = STATUS_COMPLETED
        elif index == current_index:
            expected = STATUS_ACTIVE
        else:
            expected = STATUS_LOCKED
        if status != expected:
            raise GateError(
                f"State invariant violated at stage {item['id']}: "
                f"expected {expected}, found {status}. "
                "Only `tools/gate.py unlock` may advance stages."
            )
    if completed and any(
        item["status"] != STATUS_COMPLETED for item in stages
    ):
        raise GateError("quest_completed is true but not all stages are COMPLETED")

    transitions = state.get("transitions")
    if not isinstance(transitions, list):
        raise GateError("state.json is missing a transitions list")
    previous_hash = "genesis"
    for index, transition in enumerate(transitions, start=1):
        if not isinstance(transition, dict):
            raise GateError("Each transition must be an object")
        if transition.get("seq") != index:
            raise GateError(
                f"Transition seq mismatch: expected {index}, "
                f"got {transition.get('seq')!r}"
            )
        if transition.get("prev_transition_hash") != previous_hash:
            raise GateError(
                f"Transition chain broken at seq {index}"
            )
        expected_hash = compute_transition_hash(transition)
        if transition.get("transition_hash") != expected_hash:
            raise GateError(
                f"Transition hash mismatch at seq {index}; state was edited"
            )
        previous_hash = expected_hash
    if completed and not transitions:
        raise GateError("quest_completed requires at least one transition")


def load_state(questline: dict[str, Any]) -> dict[str, Any]:
    if not STATE_PATH.is_file():
        raise GateError(
            "`.quest/state.json` is missing. Run "
            "`python3 tools/gate.py init-state` once to create the initial state."
        )
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise GateError(f"Invalid JSON in .quest/state.json: {exc}") from exc

    stored_hash = state.get("state_hash")
    expected_hash = compute_state_hash(state)
    if stored_hash != expected_hash:
        raise GateError(
            "State integrity check failed: .quest/state.json was modified "
            "outside tools/gate.py. Manual state edits are forbidden. "
            "Restore the previous state file or ask the gate owner to reset."
        )
    validate_state_invariants(state, questline)
    return state


def save_state(state: dict[str, Any]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = utcnow()
    state["state_hash"] = compute_state_hash(state)
    temporary = STATE_PATH.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(STATE_PATH)


def stage_state(state: dict[str, Any], stage_id: int) -> dict[str, Any]:
    for item in state["stages"]:
        if item["id"] == stage_id:
            return item
    raise GateError(f"Stage {stage_id} missing from state")


# ---------------------------------------------------------------------------
# Evidence validation
# ---------------------------------------------------------------------------


def evidence_digest(stage: dict[str, Any]) -> str:
    entries: list[dict[str, str]] = []
    for evidence in stage["evidence"]:
        path = repo_path(evidence["path"])
        if path.is_file():
            entries.append(
                {"path": evidence["path"], "sha256": sha256_file(path)}
            )
        else:
            entries.append({"path": evidence["path"], "sha256": "MISSING"})
    entries.sort(key=lambda item: item["path"])
    return sha256_text(canonical_json(entries))


def template_marker(questline: dict[str, Any]) -> str:
    rules = questline.get("rules", {})
    marker = rules.get("template_marker", "TEMPLATE / NOT PASSED")
    if not isinstance(marker, str) or not marker:
        raise GateError("questline.json rules.template_marker is invalid")
    return marker


def contains_template_marker(text: str, marker: str) -> bool:
    return marker in text


def check_required_tokens(
    text: str, tokens: Iterable[str], label: str
) -> list[str]:
    blockers: list[str] = []
    lowered = text.lower()
    for token in tokens:
        if token.lower() not in lowered:
            blockers.append(
                f"[TOKEN] {label} is missing required token {token!r}"
            )
    return blockers


def validate_markdown(
    text: str, evidence: dict[str, Any], marker: str
) -> list[str]:
    blockers: list[str] = []
    path = evidence["path"]
    if re.search(r"(?m)^#{1,6}\s+\S", text) is None:
        blockers.append(
            f"[HEADING] {path} must contain at least one Markdown heading"
        )
    return blockers


def validate_test_log(
    text: str, evidence: dict[str, Any], marker: str
) -> list[str]:
    blockers: list[str] = []
    path = evidence["path"]
    failure_patterns = [
        (r"\[FAIL\]", "contains [FAIL]"),
        (r"\bFAILED\b", "contains FAILED"),
        (
            r"(?i)\b[1-9]\d*\s+(?:tests?|checks?|failures?)\s+failed\b",
            "reports non-zero failed tests/checks",
        ),
        (r"\[exit code:\s*[1-9]\d*\]", "contains a non-zero command exit code"),
        (r"\[TIMEOUT", "contains a command timeout"),
        (r"Traceback \(most recent call last\)", "contains a Python traceback"),
    ]
    for pattern, reason in failure_patterns:
        if re.search(pattern, text):
            blockers.append(f"[TEST_FAIL] {path} {reason}")

    pass_pattern = (
        r"(?i)(\bPASS\b|\bpassed\b|100%\s+tests\s+passed|\bOK\b)"
    )
    if re.search(pass_pattern, text) is None:
        blockers.append(
            f"[NO_PASS] {path} does not contain a clear PASS/passed summary"
        )

    required_tokens = evidence.get("required_tokens", [])
    if isinstance(required_tokens, list):
        blockers.extend(check_required_tokens(text, required_tokens, path))
    return blockers


def validate_benchmark(
    data: dict[str, Any],
    text: str,
    evidence: dict[str, Any],
    stage: dict[str, Any],
    marker: str,
    problems: list[str],
) -> list[str]:
    blockers: list[str] = []
    path = evidence["path"]
    stage_id = stage["id"]

    if not isinstance(data, dict):
        return [f"[JSON] {path} must contain a JSON object"]

    if data.get("status") == "template":
        blockers.append(f"[TEMPLATE] {path} has status=template")

    if data.get("stage") != stage_id:
        blockers.append(
            f"[STAGE] {path} must declare stage={stage_id}, "
            f"got {data.get('stage')!r}"
        )
    if data.get("status") != "passed":
        blockers.append(
            f"[BENCH_STATUS] {path} status must be 'passed', "
            f"got {data.get('status')!r}"
        )

    correctness = data.get("correctness")
    if not isinstance(correctness, dict):
        blockers.append(f"[CORRECTNESS] {path} is missing correctness object")
        correctness = {}
    if correctness.get("all_passed") is not True:
        blockers.append(
            f"[CORRECTNESS] {path} correctness.all_passed must be true"
        )

    comparison = data.get("comparison")
    if not isinstance(comparison, dict):
        blockers.append(f"[COMPARISON] {path} is missing comparison object")
        comparison = {}
    if comparison.get("threshold_passed") is not True:
        blockers.append(
            f"[THRESHOLD] {path} comparison.threshold_passed must be true"
        )

    allow_fallback = bool(
        evidence.get(
            "allow_fallback",
            stage.get("measurement", {}).get("allow_fallback", False),
        )
    )
    min_speedup = float(
        evidence.get(
            "min_speedup",
            stage.get("measurement", {}).get("min_speedup", 1.0),
        )
    )
    mode = data.get("measurement_mode")

    if mode in FALLBACK_MODES:
        if not allow_fallback:
            blockers.append(
                f"[FALLBACK_FORBIDDEN] {path} uses fallback mode {mode!r} "
                f"but stage {stage_id} does not allow fallback"
            )
        else:
            if data.get("fallback") is not True:
                blockers.append(
                    f"[FALLBACK_FLAG] {path} must set fallback=true when "
                    f"measurement_mode={mode!r}"
                )
            if comparison.get("best_speedup") is not None or comparison.get(
                "geomean_speedup"
            ) is not None:
                blockers.append(
                    f"[FAKE_SPEEDUP] {path} must not claim runtime speedup "
                    "in fallback/static mode; use null for speedups"
                )
            static_metrics = data.get("static_metrics")
            if not static_metrics:
                blockers.append(
                    f"[STATIC_METRICS] {path} fallback report must include "
                    "non-empty static_metrics"
                )
            problems.append(
                f"Stage {stage_id} accepted an explicit fallback report "
                f"(measurement_mode={mode!r}); no runtime speedup claimed."
            )
    elif mode in NATIVE_MODES:
        if not allow_fallback and mode != "native":
            blockers.append(
                f"[MODE] {path} must use native measurement mode"
            )
        best = comparison.get("best_speedup")
        geomean = comparison.get("geomean_speedup")
        if not isinstance(best, (int, float)) or isinstance(best, bool):
            blockers.append(
                f"[SPEEDUP] {path} comparison.best_speedup must be numeric"
            )
        elif float(best) < min_speedup:
            blockers.append(
                f"[SPEEDUP] {path} best_speedup={best:.3f}x is below "
                f"required {min_speedup:.3f}x"
            )
        if not isinstance(geomean, (int, float)) or isinstance(geomean, bool):
            blockers.append(
                f"[GEOMEAN] {path} comparison.geomean_speedup must be numeric"
            )
        elif float(geomean) < 1.0:
            blockers.append(
                f"[GEOMEAN] {path} geomean_speedup={geomean:.3f}x must be >= 1.0x"
            )
    else:
        blockers.append(
            f"[MEASUREMENT_MODE] {path} has invalid measurement_mode "
            f"{mode!r}; expected 'native' or an explicit fallback mode "
            f"{sorted(FALLBACK_MODES)}"
        )

    return blockers


def validate_json_evidence(
    text: str,
    evidence: dict[str, Any],
    stage: dict[str, Any],
    marker: str,
    problems: list[str],
) -> list[str]:
    path = evidence["path"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return [f"[JSON] {path} is not valid JSON: {exc}"]
    if not isinstance(data, dict):
        return [f"[JSON] {path} must contain a JSON object"]

    if evidence.get("kind") == "benchmark":
        return validate_benchmark(data, text, evidence, stage, marker, problems)

    blockers: list[str] = []
    if data.get("status") == "template":
        blockers.append(f"[TEMPLATE] {path} has status=template")
    if data.get("status") != "passed":
        blockers.append(
            f"[STATUS] {path} status must be 'passed', "
            f"got {data.get('status')!r}"
        )
    if data.get("stage") != stage["id"]:
        blockers.append(
            f"[STAGE] {path} must declare stage={stage['id']}, "
            f"got {data.get('stage')!r}"
        )

    for key in evidence.get("required_keys", []):
        if key not in data:
            blockers.append(
                f"[JSON_KEY] {path} is missing required key {key!r}"
            )
    for key in evidence.get("required_nonempty", []):
        if key not in data or not data[key]:
            blockers.append(
                f"[JSON_EMPTY] {path} key {key!r} must exist and be non-empty"
            )
    return blockers


def validate_evidence_item(
    evidence: dict[str, Any],
    stage: dict[str, Any],
    marker: str,
    problems: list[str],
) -> ValidationResult:
    result = ValidationResult()
    path = repo_path(evidence["path"])
    label = evidence["path"]

    if not path.is_file():
        result.blockers.append(f"[MISSING] {label} does not exist")
        return result
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        result.blockers.append(f"[READ] {label} is not readable UTF-8: {exc}")
        return result

    if not text.strip():
        result.blockers.append(f"[EMPTY] {label} is empty")
        return result
    if contains_template_marker(text, marker):
        result.blockers.append(
            f"[TEMPLATE] {label} still contains the template marker "
            f"{marker!r}"
        )
        return result

    min_chars = int(evidence.get("min_chars", 0))
    stripped = text.strip()
    if len(stripped) < min_chars:
        result.blockers.append(
            f"[TOO_SHORT] {label} has {len(stripped)} chars, "
            f"needs at least {min_chars}"
        )

    kind = evidence.get("kind", "file")
    if kind == "test_log":
        result.blockers.extend(validate_test_log(text, evidence, marker))
    elif kind in ("json", "benchmark"):
        result.blockers.extend(
            validate_json_evidence(text, evidence, stage, marker, problems)
        )
    elif kind == "markdown":
        result.blockers.extend(validate_markdown(text, evidence, marker))
    else:
        required_tokens = evidence.get("required_tokens", [])
        if isinstance(required_tokens, list):
            result.blockers.extend(
                check_required_tokens(text, required_tokens, label)
            )
    return result


def generated_evidence_paths(stage: dict[str, Any]) -> set[str]:
    generated: set[str] = set()
    for evidence in stage["evidence"]:
        if evidence.get("kind") == "test_log":
            generated.add(evidence["path"])
    measurement = stage.get("measurement")
    if isinstance(measurement, dict) and measurement.get("evidence"):
        generated.add(measurement["evidence"])
    return generated


def validate_source_checks(stage: dict[str, Any]) -> list[str]:
    blockers: list[str] = []
    for check in stage.get("source_checks", []):
        if not isinstance(check, dict):
            continue
        path = repo_path(check["path"])
        if not path.is_file():
            blockers.append(
                f"[SOURCE_MISSING] {check['path']} does not exist"
            )
            continue
        text = path.read_text(encoding="utf-8")
        pattern = check.get("forbidden_regex")
        if pattern and re.search(pattern, text):
            blockers.append(
                f"[NOT_IMPLEMENTED] {check['path']}: "
                f"{check.get('message', 'forbidden placeholder found')}"
            )
    return blockers


def validate_command_paths(stage: dict[str, Any]) -> list[str]:
    blockers: list[str] = []
    commands: list[list[str]] = []
    if isinstance(stage.get("commands"), list):
        commands.extend(stage["commands"])
    measurement = stage.get("measurement")
    if isinstance(measurement, dict) and isinstance(
        measurement.get("command"), list
    ):
        commands.append(measurement["command"])

    seen: set[tuple[str, str]] = set()
    for command in commands:
        if not isinstance(command, list) or not command:
            blockers.append(
                f"[COMMAND] Stage {stage['id']} has an empty/invalid command"
            )
            continue
        executable = str(command[0])
        if executable in {"bash", "sh", "python", "python3"}:
            if len(command) < 2:
                continue
            candidate = str(command[1])
            if candidate.startswith("-"):
                continue
            key = (executable, candidate)
            if key in seen:
                continue
            seen.add(key)
            if not repo_path(candidate).is_file():
                blockers.append(
                    f"[MISSING_COMMAND] Stage {stage['id']} references "
                    f"missing file: {candidate}"
                )
        elif shutil.which(executable) is None:
            blockers.append(
                f"[MISSING_TOOL] Stage {stage['id']} requires "
                f"`{executable}`, which is not on PATH"
            )
    return blockers


def validate_stage_evidence(
    stage: dict[str, Any],
    questline: dict[str, Any],
    phase: str,
    state: dict[str, Any] | None,
) -> ValidationResult:
    """Validate a stage.

    phase == "static": skip files generated by commands/measurement.
    phase == "full": validate every evidence file.
    """

    result = ValidationResult()
    marker = template_marker(questline)
    stage_id = stage["id"]
    generated = generated_evidence_paths(stage) if phase == "static" else set()

    if state is not None:
        current = stage_state(state, stage_id)
        if current["status"] == STATUS_LOCKED:
            result.blockers.append(
                f"[LOCKED] Stage {stage_id} is LOCKED. "
                f"Complete stage {stage_id - 1} and run "
                f"`python3 tools/gate.py unlock --stage {stage_id - 1}` first."
            )
            return result
        if (
            current["status"] == STATUS_COMPLETED
            and current.get("evidence_digest")
        ):
            digest = evidence_digest(stage)
            if digest != current["evidence_digest"]:
                result.warnings.append(
                    f"[EVIDENCE_CHANGED] Stage {stage_id} evidence changed "
                    "after completion; recorded digest no longer matches."
                )

    result.blockers.extend(validate_source_checks(stage))
    result.blockers.extend(validate_command_paths(stage))

    for evidence in stage["evidence"]:
        if evidence["path"] in generated:
            continue
        result.extend(
            validate_evidence_item(
                evidence, stage, marker, result.notes
            )
        )
    return result


# ---------------------------------------------------------------------------
# Executing stage commands and measurement
# ---------------------------------------------------------------------------


def test_log_path(stage: dict[str, Any]) -> Path | None:
    for evidence in stage["evidence"]:
        if evidence.get("kind") == "test_log":
            return repo_path(evidence["path"])
    return None


def run_commands_and_write_log(stage: dict[str, Any]) -> tuple[bool, Path | None]:
    log_path = test_log_path(stage)
    if log_path is None:
        print(
            f"[GATE] Stage {stage['id']} has no test_log evidence target.",
            file=sys.stderr,
        )
        return False, None

    timeout = float(stage.get("command_timeout_seconds", 600))
    lines = [
        f"# Generated by: python3 tools/gate.py unlock --stage {stage['id']}",
        f"# generated_at_utc: {utcnow()}",
        "",
    ]
    all_ok = True
    for raw_command in stage.get("commands", []):
        command = [str(part) for part in raw_command]
        lines.append("$ " + shlex.join(command))
        print(f"[GATE] $ {shlex.join(command)}")
        try:
            completed = subprocess.run(
                command,
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            lines.append(f"[TIMEOUT after {timeout:.0f}s]")
            print(
                f"[GATE] TIMEOUT after {timeout:.0f}s",
                file=sys.stderr,
            )
            all_ok = False
            break
        except OSError as exc:
            lines.append(f"[OSError: {exc}]")
            print(f"[GATE] OSError: {exc}", file=sys.stderr)
            all_ok = False
            break

        stdout = completed.stdout.rstrip()
        stderr = completed.stderr.rstrip()
        if stdout:
            lines.append(stdout)
        if stderr:
            lines.append(stderr)
        lines.append(f"[exit code: {completed.returncode}]")
        lines.append("")
        if completed.returncode != 0:
            all_ok = False
            print(
                f"[GATE] Command failed with exit code {completed.returncode}",
                file=sys.stderr,
            )
            break

    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"[GATE] Test log written to {relpath(log_path)}")
    return all_ok, log_path


def run_measurement(stage: dict[str, Any]) -> tuple[bool, str]:
    measurement = stage.get("measurement")
    if not isinstance(measurement, dict):
        return False, "Stage has no measurement configuration"

    command = [str(part) for part in measurement.get("command", [])]
    output_flag = measurement.get("output_flag")
    output_path = repo_path(measurement["evidence"])
    if output_flag and output_flag not in command:
        command.extend([str(output_flag), relpath(output_path)])

    timeout = float(measurement.get("timeout_seconds", 300))
    print(f"[GATE] $ {shlex.join(command)}")
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"Measurement timed out after {timeout:.0f}s"
    except OSError as exc:
        return False, f"Measurement could not start: {exc}"

    if completed.stdout.strip():
        print(completed.stdout.rstrip())
    if completed.stderr.strip():
        print(completed.stderr.rstrip(), file=sys.stderr)
    if completed.returncode != 0:
        return (
            False,
            f"Measurement command exited with code {completed.returncode}",
        )
    return True, ""


def read_json_error(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if isinstance(data, dict) and data.get("error"):
        return str(data["error"])
    return None


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def build_transition(
    state: dict[str, Any],
    stage: dict[str, Any],
    next_stage_id: int | None,
    digest: str,
) -> dict[str, Any]:
    previous_hash = (
        state["transitions"][-1]["transition_hash"]
        if state["transitions"]
        else "genesis"
    )
    transition: dict[str, Any] = {
        "seq": len(state["transitions"]) + 1,
        "stage": stage["id"],
        "stage_slug": stage["slug"],
        "stage_status_before": STATUS_ACTIVE,
        "stage_status_after": STATUS_COMPLETED,
        "next_stage": next_stage_id,
        "next_stage_status": (
            STATUS_ACTIVE if next_stage_id is not None else None
        ),
        "evidence_digest": digest,
        "timestamp_utc": utcnow(),
        "prev_transition_hash": previous_hash,
    }
    transition["transition_hash"] = compute_transition_hash(transition)
    return transition


def cmd_init_state(args: argparse.Namespace) -> int:
    questline = load_questline()
    if STATE_PATH.exists():
        print(
            "[GATE] .quest/state.json already exists; refusing to overwrite.",
            file=sys.stderr,
        )
        return 1

    # Refuse to silently reset progress when non-template evidence exists.
    marker = template_marker(questline)
    non_template: list[str] = []
    for evidence in ROOT.glob("evidence/stage*/*"):
        if not evidence.is_file():
            continue
        try:
            text = evidence.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            non_template.append(relpath(evidence))
            continue
        if marker not in text:
            non_template.append(relpath(evidence))
    if non_template:
        print(
            "[GATE] Non-template evidence already exists; refusing to reset "
            "the quest state. Found:",
            file=sys.stderr,
        )
        for item in non_template[:10]:
            print(f"  - {item}", file=sys.stderr)
        return 1

    state = make_initial_state(questline)
    save_state(state)
    print(
        f"[GATE] Initialized {relpath(STATE_PATH)}: "
        f"stage 1 ACTIVE, stages 2-{stage_count(questline)} LOCKED."
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    questline = load_questline()
    state = load_state(questline)
    stages_by_id = {stage["id"]: stage for stage in questline["stages"]}
    completed = sum(
        1 for item in state["stages"] if item["status"] == STATUS_COMPLETED
    )
    current = state["current_stage"]
    current_stage = stages_by_id[current]
    current_validation = validate_stage_evidence(
        current_stage, questline, "full", state
    )

    if args.json:
        payload = {
            "questline_version": state["questline_version"],
            "current_stage": current,
            "quest_completed": state["quest_completed"],
            "completed": completed,
            "total": len(state["stages"]),
            "stages": [
                {
                    **item,
                    "title": stages_by_id[item["id"]].get("title", ""),
                    "slug": stages_by_id[item["id"]]["slug"],
                }
                for item in state["stages"]
            ],
            "current_stage_ready": current_validation.ok,
            "current_stage_blockers": current_validation.blockers,
            "current_stage_warnings": current_validation.warnings,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print("AI Compiler Engineer Questline")
    print(
        f"Version: {questline.get('questline_version', 'unknown')} | "
        f"Progress: {completed}/{len(state['stages'])} completed"
    )
    if state["quest_completed"]:
        print("Status: ALL STAGES COMPLETED")
    else:
        print(
            f"Current stage: {current} — "
            f"{stages_by_id[current].get('title', '')}"
        )
    print("")
    for item in state["stages"]:
        mark = {
            STATUS_COMPLETED: "[x]",
            STATUS_ACTIVE: "[>]",
            STATUS_LOCKED: "[ ]",
        }[item["status"]]
        print(
            f"  {mark} Stage {item['id']} [{item['status']}] "
            f"{stages_by_id[item['id']].get('title', '')}"
        )
    print("")
    if state["quest_completed"]:
        print("Next: review docs/PROGRESS.md and push the finished project.")
        return 0

    if current_validation.ok:
        print("Current stage evidence: READY")
        print(f"Next: python3 tools/gate.py unlock --stage {current}")
    else:
        print(
            f"Current stage evidence: BLOCKED "
            f"({len(current_validation.blockers)} blocker(s))"
        )
        for blocker in current_validation.blockers:
            print(f"  - {blocker}")
        print(f"Next: python3 tools/gate.py check --stage {current}")
    for warning in current_validation.warnings:
        print(f"  warning: {warning}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    questline = load_questline()
    state = load_state(questline)
    stage = find_stage(questline, args.stage)
    result = validate_stage_evidence(stage, questline, "full", state)

    if args.json:
        print(
            json.dumps(
                {
                    "stage": stage["id"],
                    "status": "ready" if result.ok else "blocked",
                    "blockers": result.blockers,
                    "warnings": result.warnings,
                    "notes": result.notes,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0 if result.ok else 1

    print(
        f"Stage {stage['id']} check: "
        f"{'READY' if result.ok else 'BLOCKED'}"
    )
    for blocker in result.blockers:
        print(f"  - {blocker}")
    for warning in result.warnings:
        print(f"  warning: {warning}")
    for note in result.notes:
        print(f"  note: {note}")
    if result.ok:
        print(
            f"Next: python3 tools/gate.py unlock --stage {stage['id']}"
        )
        return 0
    return 1


def cmd_unlock(args: argparse.Namespace) -> int:
    questline = load_questline()
    state = load_state(questline)
    stage = find_stage(questline, args.stage)
    current = stage_state(state, stage["id"])

    if current["status"] == STATUS_COMPLETED:
        print(
            f"[GATE] Stage {stage['id']} is already COMPLETED; "
            "nothing to do."
        )
        return 0
    if current["status"] != STATUS_ACTIVE or state["current_stage"] != stage["id"]:
        print(
            f"[GATE] BLOCKED: Stage {stage['id']} is {current['status']}. "
            f"Complete stage {state['current_stage']} first, then run "
            f"`python3 tools/gate.py unlock --stage {state['current_stage']}`.",
            file=sys.stderr,
        )
        return 1

    previous_ids = [item["id"] for item in questline["stages"] if item["id"] < stage["id"]]
    incomplete = [
        stage_id
        for stage_id in previous_ids
        if stage_state(state, stage_id)["status"] != STATUS_COMPLETED
    ]
    if incomplete:
        print(
            f"[GATE] BLOCKED: previous stages are not COMPLETED: {incomplete}",
            file=sys.stderr,
        )
        return 1

    # Phase 1: validate everything that the user must author before running
    # the (potentially slow) test and benchmark commands.
    pre = validate_stage_evidence(stage, questline, "static", state)
    if not pre.ok:
        print(
            f"[GATE] BLOCKED: Stage {stage['id']} is not ready to run. "
            "Fix these items first:"
        )
        for blocker in pre.blockers:
            print(f"  - {blocker}")
        for warning in pre.warnings:
            print(f"  warning: {warning}")
        return 1
    for note in pre.notes:
        print(f"  note: {note}")

    # Phase 2: run the exact verification commands and capture their output.
    commands_ok, _log_path = run_commands_and_write_log(stage)
    if not commands_ok:
        print(
            f"[GATE] BLOCKED: Stage {stage['id']} verification commands failed. "
            "See the test log for details; stage remains ACTIVE.",
            file=sys.stderr,
        )
        return 1

    # Phase 3: run the measurement command, which must write the evidence file.
    measurement_ok, measurement_error = run_measurement(stage)
    if not measurement_ok:
        measurement = stage.get("measurement", {})
        evidence_path = measurement.get("evidence")
        json_error = (
            read_json_error(repo_path(evidence_path))
            if isinstance(evidence_path, str)
            else None
        )
        print(
            f"[GATE] BLOCKED: Stage {stage['id']} measurement failed: "
            f"{measurement_error}",
            file=sys.stderr,
        )
        if json_error:
            print(f"  benchmark error: {json_error}", file=sys.stderr)
        # Still validate so the user sees concrete blockers.
        post = validate_stage_evidence(stage, questline, "full", state)
        for blocker in post.blockers:
            print(f"  - {blocker}")
        return 1

    # Phase 4: full validation including freshly generated evidence.
    post = validate_stage_evidence(stage, questline, "full", state)
    if not post.ok:
        print(
            f"[GATE] BLOCKED: Stage {stage['id']} evidence validation failed "
            "after running commands:"
        )
        for blocker in post.blockers:
            print(f"  - {blocker}")
        return 1

    # Phase 5: atomic-ish state transition.
    digest = evidence_digest(stage)
    current["status"] = STATUS_COMPLETED
    current["completed_at"] = utcnow()
    current["evidence_digest"] = digest

    next_stage_id: int | None = None
    for candidate in questline["stages"]:
        if candidate["id"] > stage["id"]:
            next_stage_id = candidate["id"]
            break

    if next_stage_id is not None:
        next_state = stage_state(state, next_stage_id)
        next_state["status"] = STATUS_ACTIVE
        state["current_stage"] = next_stage_id
    else:
        state["current_stage"] = stage["id"]
        state["quest_completed"] = True

    transition = build_transition(
        state, stage, next_stage_id, digest
    )
    state["transitions"].append(transition)
    save_state(state)

    print(f"[GATE] Stage {stage['id']} COMPLETED. Evidence digest: {digest[:16]}…")
    if next_stage_id is not None:
        next_stage = find_stage(questline, next_stage_id)
        print(
            f"[GATE] Stage {next_stage_id} UNLOCKED: "
            f"{next_stage.get('title', '')}"
        )
        print(
            f"Next: python3 tools/gate.py check --stage {next_stage_id}"
        )
    else:
        print("[GATE] ALL STAGES COMPLETED — final boss defeated.")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Strict sequential stage gate for the AI Compiler Lab questline. "
            "Stages unlock only after real tests, real measurements, and "
            "complete evidence pass validation."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser(
        "init-state",
        help="Create .quest/state.json with stage 1 ACTIVE and rest LOCKED",
    )
    init_parser.set_defaults(func=cmd_init_state)

    status_parser = subparsers.add_parser(
        "status", help="Show quest progress and current blockers"
    )
    status_parser.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON"
    )
    status_parser.set_defaults(func=cmd_status)

    check_parser = subparsers.add_parser(
        "check", help="Validate a stage's evidence without modifying state"
    )
    check_parser.add_argument(
        "--stage", type=int, required=True, help="Stage id to check"
    )
    check_parser.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON"
    )
    check_parser.set_defaults(func=cmd_check)

    unlock_parser = subparsers.add_parser(
        "unlock",
        help="Run tests/measurements and complete the current ACTIVE stage",
    )
    unlock_parser.add_argument(
        "--stage", type=int, required=True, help="Stage id to unlock/complete"
    )
    unlock_parser.set_defaults(func=cmd_unlock)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except GateError as exc:
        print(f"[GATE] ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
