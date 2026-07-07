"""Readable failure labels for eval results."""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class FailureClassification:
    code: str
    layer: str
    label: str
    plain_english: str
    evidence: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


PASSED = FailureClassification(
    code="passed",
    layer="none",
    label="Passed",
    plain_english="The response satisfied the automatic checker.",
)


def classify_failure(inst, grade: dict, error: str | None = None, output: str | None = None) -> FailureClassification:
    """Classify a result without changing the underlying score."""
    error_text = (error or grade.get("error") or "").strip()
    detail = str(grade.get("detail") or "").strip()
    output_text = (output or "").strip()

    if grade.get("passed"):
        return PASSED

    if error_text:
        low = error_text.lower()
        if "timeout" in low or "timed out" in low:
            return _fc("runtime_timeout", "runtime", "Runtime timeout", "The run did not finish in time.", error_text)
        if "permission" in low or "permission_auto_reject" in low or "operation not permitted" in low:
            return _fc("permission_or_scaffold", "scaffold", "Permission or scaffold failure",
                       "The model may not have been able to use the file/tool environment correctly.", error_text)
        if "opencode run failed" in low or "exit " in low:
            return _fc("provider_invocation_failed", "provider", "Provider invocation failed",
                       "The model call or opencode wrapper failed before a gradeable answer was produced.", error_text)
        return _fc("runtime_error", "runtime", "Runtime error", "The run failed before normal grading completed.", error_text)

    if inst.mode == "agentic" and not output_text:
        return _fc("missing_artifact", "artifact", "Missing artifact",
                   "The task expected a file or table artifact, but there was no gradeable output.", detail)

    low_detail = detail.lower()
    if inst.checker == "numeric":
        if "no number found" in low_detail:
            return _fc("numeric_parse_failure", "format", "No numeric answer",
                       "The model may have reasoned, but it did not provide a parseable final number.", detail)
        return _fc("wrong_numeric_answer", "reasoning", "Wrong numeric answer",
                   "The response included a number, but it did not match the expected answer within tolerance.", detail)

    if inst.checker == "records":
        if not output_text:
            return _fc("missing_artifact", "artifact", "Missing artifact",
                       "The task expected a CSV-like artifact, but none was available for grading.", detail)
        if "missing" in low_detail and "keys" in low_detail:
            return _fc("record_key_mismatch", "reasoning", "Missing or wrong record keys",
                       "The output did not include the expected rows or join keys.", detail)
        if "mismatched" in low_detail:
            return _fc("record_value_mismatch", "reasoning", "Wrong record values",
                       "The output had the right general shape but incorrect values.", detail)
        return _fc("record_grading_failure", "reasoning", "Record-table mismatch",
                   "The CSV/table did not match the expected record set.", detail)

    if inst.checker == "json_facts":
        if "not valid json" in low_detail:
            return _fc("invalid_json", "format", "Invalid JSON",
                       "The response did not produce parseable JSON.", detail)
        if "schema:" in low_detail:
            return _fc("json_schema_failure", "format", "JSON schema failure",
                       "The response was JSON, but not in the requested shape.", detail)
        if "required facts missing" in low_detail:
            return _fc("missing_required_facts", "content", "Missing required facts",
                       "The response followed the format but omitted required finance facts.", detail)
        return _fc("json_fact_failure", "content", "JSON fact failure",
                   "The response did not satisfy the required fact checks.", detail)

    if inst.checker == "ambiguity_judgment":
        if "not valid json" in low_detail:
            return _fc("invalid_json", "format", "Invalid JSON",
                       "The response did not produce parseable JSON.", detail)
        if "missing fields" in low_detail:
            return _fc("missing_judgment_fields", "format", "Missing judgment fields",
                       "The response did not include the required artifact, ambiguity, assumption, confidence, and follow-up fields.", detail)
        if "weak required dimensions" in low_detail:
            return _fc("weak_business_assumption", "judgment", "Weak business assumption handling",
                       "The response did not adequately notice, choose, or disclose the business assumption.", detail)
        if "forbidden" in low_detail:
            return _fc("unsupported_claim", "judgment", "Unsupported claim",
                       "The response made a causal or finality claim that the evidence did not support.", detail)
        return _fc("ambiguity_judgment_failure", "judgment", "Ambiguity judgment failure",
                   "The response did not meet the ambiguity-handling rubric.", detail)

    return _fc("unknown_failure", "unknown", "Unknown failure",
               "The checker marked the response as failed, but the reason was not recognized.", detail)


def _fc(code: str, layer: str, label: str, plain_english: str, evidence: str = "") -> FailureClassification:
    return FailureClassification(
        code=code,
        layer=layer,
        label=label,
        plain_english=plain_english,
        evidence=evidence[:500],
    )
