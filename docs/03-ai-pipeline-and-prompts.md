# 03 – AI Investigation Pipeline & Semantic Duplicate Detection

**AI Provider:** Google Gemini (`google-genai` Python SDK)  
**Vector Engine:** PostgreSQL `pgvector` (768-dimensional cosine similarity)  
**Module Owner:** `app/modules/intelligence`

---

## 1. Pipeline Overview & State Machine

```mermaid
flowchart TD
    A["Report Committed (ai_status = pending)"] --> B["1. Redact Sensitive Data"]
    B --> C["2. Gemini Multimodal Extraction & Severity"]
    C --> D["3. Generate 768-dim Embedding"]
    D --> E["4. pgvector Similarity Search (Scoped to application_id)"]
    E --> F{"Top Cosine Similarity"}
    F -- ">= 0.86" --> G["Auto-Link to Existing Incident"]
    F -- "0.72 - 0.859" --> H["Link + Flag needs_review"]
    F -- "< 0.72" --> I["Create New Incident"]
    G & H & I --> J["5. Gemini Investigation Synthesis (Hypotheses, Debug Steps, Checklist)"]
    J --> K["Persist ai_investigations (ai_status = completed)"]
```

If any external AI step fails after bounded retries (e.g., 2 retries with exponential backoff), the report remains saved, `ai_status` is set to `'failed'` with a sanitized `ai_error_message`, and a fallback `Incident` is created so no customer report is ever lost.

---

## 2. Step 1 – Sensitive Data Redaction (`redaction.py`)

Before sending user text to Gemini, deterministic regex sanitization replaces high-risk secrets with placeholders:
- Bearer tokens / JWTs (`eyJ...`) → `[REDACTED_TOKEN]`
- API keys / secret prefixes (`sk-...`, `AIza...`, `pi_...`) → `[REDACTED_KEY]`
- 12/24-word mnemonic passphrases (detected via heuristic word-sequence check) → `[REDACTED_PASSPHRASE]`
- Email addresses & phone numbers → `[REDACTED_EMAIL]`, `[REDACTED_PHONE]`

---

## 3. Step 2 – Multimodal Extraction & Classification

**Model:** `gemini-2.5-flash` (supports text + PNG/JPEG/WebP screenshots with structured JSON output).

### Pydantic Output Contract (`ExtractionResult`)
```python
class ExtractionResult(BaseModel):
    structured_summary: str
    classified_category: Literal[
        "crash", "payment", "auth", "performance", "ui_ux", "integration", "other"
    ]
    confirmed_facts: list[str]         # ONLY directly stated in report or visible in screenshot
    missing_information: list[str]     # Details needed from user/dev to narrow down issue
    recommended_severity: Literal["critical", "high", "medium", "low"]
    severity_reasoning: str
```

### Severity Scoring Rules (Prompt & Post-Check)
- **Critical:** Blocks Pi payments/transactions, breaks Pi authentication for users, or causes complete app unavailability/crash on launch.
- **High:** Major feature broken with no easy workaround, or high-frequency recurring incident affecting multiple users.
- **Medium:** Partial feature degradation with workaround, or isolated functional bug.
- **Low:** Minor UI/UX misalignment, typo, or cosmetic issue.

---

## 4. Step 3 – Semantic Duplicate Detection (`duplicate_service.py`)

### 4.1 Embedding Generation
- Model: Gemini embedding model (`gemini-embedding-001` with `output_dimensionality=768` or `text-embedding-004`).
- Input string:
  ```text
  Category: {classified_category}
  Title: {title}
  Summary: {structured_summary}
  Details: {redacted_description}
  ```

### 4.2 Vector Query & Thresholds
Search `incidents` strictly filtered by `application_id`:
- **`similarity >= 0.86` (`auto_linked`):** Link report to the matched `incident_id`, increment `report_count`, recompute `estimated_affected_users` (`COUNT(DISTINCT reporter_user_id)`), update `centroid_embedding`, and escalate incident severity if affected users crossed threshold (e.g., $\ge 5$ users raises `medium` → `high`, $\ge 15$ raises `high` → `critical` unless `severity_overridden = true`).
- **`0.72 <= similarity < 0.86` (`needs_review`):** Link report to candidate `incident_id`, set `duplicate_review_status = 'needs_review'`, and surface a review banner in the Developer Dashboard so the developer can **Confirm**, **Merge into another**, or **Split into new incident**.
- **`similarity < 0.72` (`none`):** Create a new `Incident` initialized with the report's summary, severity, and embedding.

---

## 5. Step 4 – Multi-Step Technical Investigation Synthesis

**Model:** `gemini-2.5-flash` (or `gemini-2.5-pro` configurable via env for deeper synthesis).

### Pydantic Output Contract (`InvestigationPlan`)
```python
class HypothesisItem(BaseModel):
    cause: str
    confidence: Literal["high", "medium", "low"]
    evidence_basis: str  # Must cite confirmed_facts or screenshot text

class InvestigationPlan(BaseModel):
    ai_hypotheses: list[HypothesisItem]
    debugging_steps: list[str]
    potential_solutions: list[str]
    verification_checklist: list[str]
```

### Mandatory PRD Safety Guardrails (Enforced in System Prompt + Output Checks)
1. **No Unverified Root-Cause Claims:** `ai_hypotheses` are explicitly labeled as hypotheses requiring developer verification, never confirmed root causes.
2. **No Unauthorized System Claims:** The prompt strictly instructs Gemini not to claim it has inspected the app's source code, server logs, or database (unless explicitly attached by the user in text/screenshot).
3. **No Auto-Execution:** `potential_solutions` are advisory recommendations only; PiCare AI never executes generated code or modifies external apps.
4. **Pi Ecosystem Context Awareness:** Prompts include common Pi application failure patterns (e.g., Pi SDK `Pi.authenticate` callback errors, Pi Payment incomplete payment recovery, Pi Browser WebView storage/cookie quirks, PiNet routing timeouts) to improve recommendation relevance without fabricating app-specific facts.
