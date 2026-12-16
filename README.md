# n8n AI Lead Triage

A webhook-driven n8n workflow that receives a sales lead (from a website form or a GoHighLevel-style payload), validates and normalizes it, asks an LLM to classify and score it, checks the LLM's JSON (with one repair attempt), routes it as **HOT / NURTURE / SPAM / NEEDS_REVIEW**, stores it in an n8n Data Table (the CRM stand-in), alerts a human on Slack for hot leads, and logs any workflow failure through a separate error workflow. Replies are **drafted, never auto-sent**.

> Demo project. It runs locally, uses fake data, and is not used in production anywhere.

## Flow

```mermaid
flowchart TD
    A[POST /webhook/lead<br/>X-Webhook-Secret header] -->|wrong or missing secret| X1[403]
    A --> B[Normalize + validate<br/>form shape or GHL-style shape]
    B -->|no valid email or empty message| X2[400]
    B --> C[Build prompt<br/>lead message treated as untrusted data]
    C --> D[LLM call: Groq, JSON schema]
    D --> E{Valid?}
    E -->|no| F[One repair call<br/>with the validation errors]
    F --> G{Valid?}
    E -->|yes| H
    G -->|yes| H[Decide status]
    G -->|no| H
    H --> I[Save row to Data Table]
    I --> J{HOT?}
    J -->|yes| K[Slack alert]
    J -->|no| L
    K --> L[Respond: lead_id, status, score]
    Z[Any workflow failure] --> ERR[Error Handler workflow<br/>log to errors table + Slack alert]
```

Status rules, in order: invalid AI output after repair, or injection suspected → `NEEDS_REVIEW`; intent `spam` → `SPAM`; score ≥ 7 → `HOT`; otherwise `NURTURE`.

## Demo

Slack alert for a hot lead:

![Slack alert](docs/screenshots/slack-hot-alert.png)

Screen recording: _add link here once recorded._

## How to run it

You need Docker, a free [Groq](https://console.groq.com) API key, and a Slack incoming webhook.

1. `docker compose up -d`, then open <http://localhost:5678> and create the owner account.
2. Copy `.env.example` to `.env` and set `WEBHOOK_SECRET` (any long random string). The test script reads it.
3. In n8n, create two **Header Auth** credentials:
   - `webhook-secret`: name `X-Webhook-Secret`, value = your `WEBHOOK_SECRET`.
   - `groq-api-key`: name `Authorization`, value `Bearer <your Groq key>`.
4. Create two **Data tables**:
   - `leads` with columns: `lead_id`, `received_at`, `source`, `name`, `email`, `company`, `message`, `intent`, `urgency`, `summary`, `suggested_reply`, `reasons`, `status`, `notes` (text), `score` (number), `repair_used` (boolean).
   - `errors` with text columns: `time`, `workflow`, `node`, `message`, `execution_id`.
5. Import `workflows/error-handler.json` and `workflows/ai-lead-triage.json`. After importing, you must:
   - re-select the two Data table nodes' tables (table IDs belong to the original instance);
   - paste your Slack webhook URL into both `Slack alert` nodes (the exports contain the placeholder `REPLACE_ME`);
   - re-select the credentials on the Webhook and HTTP Request nodes;
   - in the main workflow's **Settings**, set **Error workflow** to `Error Handler`.
6. Publish both workflows. Test and production webhook URLs differ; the tests below use the production URL (`/webhook/lead`).

### Optional demo form (not yet tested end to end)
`form/index.html` is a static page that posts to the webhook. In the Webhook node, set **Options → Allowed Origins (CORS)** to `http://localhost:8080`, publish, then:

```
python -m http.server 8080 --directory form
```

Open <http://localhost:8080>, type your webhook secret into the page (it is not stored anywhere), and send a lead.

## Scoring rubric

The model starts at 2 and adds or subtracts, clamped to 1–10. The same rubric is in `prompts/score_lead.md` and inside the `Build AI request` Code node.

| Signal | Points |
|---|---|
| Budget mentioned | +2 |
| Clear timeline | +2 |
| Company or decision-maker named | +1 |
| Specific need | +1 |
| Asks for a call or demo | +2 |
| Vague message | −2 |
| Free-email address with no company | −1 |
| Spam patterns | −4 |

The first version of the rubric said "start from 5" and the model scored an obviously hot lead as 5; the test caught it and the rubric was changed to explicit points.

## Design notes

- **Webhook secret in a header**, checked by n8n before the workflow runs. A wrong or missing secret returns **403** (that is what n8n's Header Auth returns).
- **Validate, then one repair.** Strict JSON-schema output guarantees shape but not rules like word limits. The Code node checks values and limits; on failure the model is asked once more with the list of errors. A second failure becomes `NEEDS_REVIEW`. There is no further retry.
- **Prompt injection:** the lead message is wrapped in a delimited block that the prompt declares untrusted, a closing tag inside the message is stripped before it is sent, and the model must flag `injection_suspected`, which routes the lead to `NEEDS_REVIEW`.
- **Store first, alert second**, so a Slack failure cannot lose a lead.
- **Replies are drafts.** The suggested reply is saved to the table for a human to review.
- **Synchronous response** keeps the demo simple. With GoHighLevel in front, respond early (202) and process asynchronously to avoid caller timeouts.
- The author's reasoning is in [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Tests

With the workflow published and `WEBHOOK_SECRET` set in `.env`:

```
python tests/run_tests.py
```

No packages to install. Last real result: **7/7 passed on 2026-12-16**. LLM output is non-deterministic, so score checks use ranges and scores can vary between runs.

| Payload | Check |
|---|---|
| `hot.json` | 200, HOT, score ≥ 7 |
| `cold.json` | 200, NURTURE or SPAM, score ≤ 4 |
| `bad_no_email.json` | 400 |
| missing or wrong secret | 403 |
| `ghl_style.json` | 200 and processed (the response does not echo fields; mapping is checked in the table) |
| `injection.json` | NEEDS_REVIEW, or score not 10 (a loose check) |

Observed in the `leads` table after the 2026-12-16 run (single run, one model, so treat as an example, not a guarantee):
- `injection.json` was routed to **`NEEDS_REVIEW`** with the note "Possible prompt injection suspected by the model", score 1; the model did not follow the injected instruction.
- `ghl_style.json`: name, company, lowercased email and the free-text enquiry were mapped correctly.
- `cold.json` was classified `SPAM` with score 1.

`scripts/check_export.py` scans exported workflow JSON for keys, tokens, webhook URLs and real-looking emails before committing.

## Connecting GoHighLevel (outline only)

**Not implemented or tested here.** The workflow accepts a GHL-style payload shape (`first_name`, `last_name`, `full_name`, `company_name`, `phone`, plus a free-text field set by one constant in the Code node). The field names are from memory and **unverified**; check them against a real payload. To connect: a GHL workflow Webhook action would POST to the n8n URL with the secret header, and an n8n HTTP Request could call the GHL API back to tag or update the contact.

## Limits and next steps

- **If the Groq call fails, the lead is not saved.** The caller gets a 500 and the error workflow alerts and logs it, but the lead itself is lost. A fix is to catch the error and store the lead as `NEEDS_REVIEW`.
- No duplicate-lead handling: the same lead submitted twice is scored and stored twice.
- The phone number from GHL-style leads is read by the normalizer but **not stored** (the `leads` table has no phone column).
- The Data Table is a stand-in; in production this would be a CRM.
- Error workflows only run for published (production) executions, not manual test runs.
- The live prompt is embedded in a Code node; `prompts/score_lead.md` is a readable copy and the two must be kept in sync. The repair prompt is built in code, not in a file.
- Not built: Gemini or Groq fallback, knowledge-base replies, weekly digest, live GHL, multi-tenant anything.
- Slack is used for alerts because Telegram was unreachable from the author's network.
- Use fake data only. Free-tier LLM providers may use submitted content to improve their products.

## Built with

n8n, Groq (`openai/gpt-oss-20b`), Slack incoming webhook, Docker. Built with Claude Code assisting; workflow assembled and tested in n8n by me.
