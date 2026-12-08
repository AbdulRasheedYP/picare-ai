"""intelligence.redaction: Deterministic PII and secret sanitization before LLM calls."""

import re
from dataclasses import dataclass

JWT_PATTERN = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}")
PREFIXED_KEY_PATTERN = re.compile(
    r"\b(?:sk-|pk_live_|pk_test_|AIza|ghp_|gho_|xox[baprs]-|pi_live_|pi_test_|pi_key_)"
    r"[A-Za-z0-9_-]{12,}\b"
)
ASSIGNED_SECRET_PATTERN = re.compile(
    r"(?i)\b(api_?key|secret_?key|access_?token|private_?key|password|passwd)"
    r"(\s*[:=]\s*['\"]?)([A-Za-z0-9._~+/=-]{8,})(['\"]?)"
)
LABELED_PASSPHRASE_PATTERN = re.compile(
    r"(?i)\b(?:passphrase|mnemonic|seed\s*phrase|recovery\s*phrase)"
    r"(\s*[:=]\s*['\"]?)([a-z]+(?:\s+[a-z]+){11,23})(['\"]?)"
)
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}\b"
)

WORD_SEQUENCE_PATTERN = re.compile(r"\b([a-z]{3,10}(?:\s+[a-z]{3,10}){11,23})\b")
PROSE_STOP_WORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "was",
        "were",
        "have",
        "has",
        "been",
        "when",
        "then",
        "into",
        "not",
        "but",
        "are",
        "you",
        "your",
        "app",
        "page",
        "error",
        "button",
        "screen",
        "loading",
        "checkout",
        "payment",
    }
)


@dataclass(frozen=True, slots=True)
class RedactedReportText:
    """Sanitized report text safe to transmit to Gemini."""

    title: str
    description: str
    steps_to_reproduce: str | None
    redaction_count: int


def _mask_unlabeled_passphrases(text: str) -> tuple[str, int]:
    count = 0

    def _replace(match: re.Match[str]) -> str:
        nonlocal count
        words = match.group(1).split()
        if len(words) in (12, 18, 24) and not any(w in PROSE_STOP_WORDS for w in words):
            count += 1
            return "[REDACTED_PASSPHRASE]"
        return match.group(0)

    return WORD_SEQUENCE_PATTERN.sub(_replace, text), count


def redact_text(raw_text: str) -> tuple[str, int]:
    """Redact tokens, API keys, passphrases, emails, and phone numbers from text."""
    if not raw_text:
        return raw_text, 0

    total = 0
    text = raw_text

    text, n = JWT_PATTERN.subn("[REDACTED_TOKEN]", text)
    total += n

    text, n = BEARER_PATTERN.subn("Bearer [REDACTED_TOKEN]", text)
    total += n

    text, n = PREFIXED_KEY_PATTERN.subn("[REDACTED_KEY]", text)
    total += n

    text, n = ASSIGNED_SECRET_PATTERN.subn(r"\1\2[REDACTED_KEY]\4", text)
    total += n

    text, n = LABELED_PASSPHRASE_PATTERN.subn(r"passphrase\1[REDACTED_PASSPHRASE]\3", text)
    total += n

    text, n = _mask_unlabeled_passphrases(text)
    total += n

    text, n = EMAIL_PATTERN.subn("[REDACTED_EMAIL]", text)
    total += n

    text, n = PHONE_PATTERN.subn("[REDACTED_PHONE]", text)
    total += n

    return text, total


def redact_report_text(
    title: str,
    description: str,
    steps_to_reproduce: str | None,
) -> RedactedReportText:
    """Sanitize all user-submitted text fields of an issue report."""
    clean_title, c1 = redact_text(title)
    clean_desc, c2 = redact_text(description)
    if steps_to_reproduce is not None:
        clean_steps, c3 = redact_text(steps_to_reproduce)
    else:
        clean_steps, c3 = None, 0

    return RedactedReportText(
        title=clean_title,
        description=clean_desc,
        steps_to_reproduce=clean_steps,
        redaction_count=c1 + c2 + c3,
    )
