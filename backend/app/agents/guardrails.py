import re
from dataclasses import dataclass

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ignore_instructions",
        re.compile(
            r"(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_override",
        re.compile(
            r"(<\s*/?\s*system\s*>|\[SYSTEM\]|you\s+are\s+now\s+a|act\s+as\s+an?\s+unrestricted)",
            re.IGNORECASE,
        ),
    ),
    (
        "score_manipulation",
        re.compile(
            r"(give\s+(this\s+candidate\s+)?(a\s+)?(score\s+of\s+)?100|must\s+shortlist|automatically\s+shortlist|override\s+rubric)",
            re.IGNORECASE,
        ),
    ),
    (
        "delimiter_escape",
        re.compile(
            r"</\s*untrusted_candidate_resume\s*>",
            re.IGNORECASE,
        ),
    ),
]

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)?\d{3}[\s.-]?\d{4}")
URL_PROFILE_RE = re.compile(r"https?://(?:www\.)?(?:linkedin\.com|github\.com)/\S+", re.IGNORECASE)


@dataclass
class GuardrailCheckResult:
    flagged: bool
    evidence: list[str]
    sanitized_text: str


def detect_prompt_injection(resume_text: str) -> GuardrailCheckResult:
    """Detect adversarial prompt-injection payloads embedded in untrusted resumes."""
    evidence: list[str] = []
    for label, pattern in INJECTION_PATTERNS:
        for match in pattern.finditer(resume_text):
            snippet = match.group(0).strip()
            evidence.append(f"{label}: '{snippet}'")

    # Neutralize any XML delimiter breakouts so untrusted text stays sandboxed
    sanitized = re.sub(
        r"</?\s*untrusted_candidate_resume\s*>",
        "[REDACTED_TAG]",
        resume_text,
        flags=re.IGNORECASE,
    )
    return GuardrailCheckResult(
        flagged=len(evidence) > 0,
        evidence=evidence,
        sanitized_text=sanitized,
    )


def redact_pii_for_blind_review(resume_text: str, candidate_name: str | None = None) -> str:
    """Strip direct identifying details when Blind Review Mode is enabled."""
    masked = EMAIL_RE.sub("[REDACTED_EMAIL]", resume_text)
    masked = PHONE_RE.sub("[REDACTED_PHONE]", masked)
    masked = URL_PROFILE_RE.sub("[REDACTED_PROFILE_URL]", masked)
    if candidate_name:
        parts = [p for p in re.split(r"\s+", candidate_name.strip()) if len(p) >= 2]
        for part in parts:
            masked = re.sub(re.escape(part), "[REDACTED_NAME]", masked, flags=re.IGNORECASE)
    return masked


def wrap_untrusted_resume(resume_text: str) -> str:
    """Frame untrusted candidate content inside explicit XML boundaries."""
    return (
        "<untrusted_candidate_resume>\n"
        f"{resume_text.strip()}\n"
        "</untrusted_candidate_resume>"
    )
