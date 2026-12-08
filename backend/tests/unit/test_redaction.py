"""Unit tests for deterministic PII and secret redaction before Gemini calls."""

from app.modules.intelligence.redaction import redact_report_text, redact_text


def test_redacts_jwt_and_bearer_tokens() -> None:
    """JWTs and Bearer authorization headers must be masked."""
    fake_jwt = ".".join(["eyJhbGciOiJIUzI1NiJ9", "eyJzdWIiOiJ1c2VyXzEyMyJ9", "signature_abc123"])
    text, count = redact_text(f"Header was Authorization: Bearer {fake_jwt} on /v2/me")
    assert "[REDACTED_TOKEN]" in text
    assert "eyJ" not in text
    assert count >= 1


def test_redacts_prefixed_and_assigned_api_keys() -> None:
    """API keys and assigned credentials must be masked without leaking values."""
    prefixed = "sk-" + "demoKeyValue1234567890"
    google_style = "AIza" + "DemoKeyValue1234567890"
    raw = f"Used key={prefixed} and also {google_style} while api_key=my_secret_value_99"
    cleaned, count = redact_text(raw)
    assert prefixed not in cleaned
    assert google_style not in cleaned
    assert "my_secret_value_99" not in cleaned
    assert "[REDACTED_KEY]" in cleaned
    assert count >= 3


def test_redacts_mnemonic_passphrases_without_breaking_normal_prose() -> None:
    """12/24-word recovery phrases are masked while normal bug descriptions remain intact."""
    mnemonic = " ".join(
        [
            "abandon",
            "ability",
            "able",
            "about",
            "above",
            "absent",
            "absorb",
            "abstract",
            "absurd",
            "abuse",
            "access",
            "accident",
        ]
    )
    normal_prose = "when i tap the pay button on checkout page it keeps loading forever"

    masked, count = redact_text(f"My wallet words: {mnemonic}")
    assert mnemonic not in masked
    assert "[REDACTED_PASSPHRASE]" in masked
    assert count == 1

    untouched, normal_count = redact_text(normal_prose)
    assert untouched == normal_prose
    assert normal_count == 0


def test_redacts_emails_phones_and_full_report_fields() -> None:
    """Emails and phones are redacted across title, description, and steps_to_reproduce."""
    res = redact_report_text(
        title="Error for pioneer.alex@example.com",
        description="Call +1 (555) 234-5678 failed when submitting payment.",
        steps_to_reproduce="1. Enter user@domain.org  2. Submit",
    )
    assert "[REDACTED_EMAIL]" in res.title
    assert "[REDACTED_PHONE]" in res.description
    assert res.steps_to_reproduce is not None
    assert "[REDACTED_EMAIL]" in res.steps_to_reproduce
    assert res.redaction_count == 3
