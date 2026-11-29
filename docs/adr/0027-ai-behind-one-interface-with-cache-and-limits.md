# ADR 0027: AI behind one interface, with a cache, limits and prompt safety

- **Status:** accepted
- **Date:** 2026-11-29
- **Decision by:** Rafay

## Context

Module 10 adds AI features across the product:
- job descriptions (10.5);
- match explanations (10.2);
- recommendation and referral drafts (10.3, 10.4);
- CV review and skill extraction (10.1, 10.6).

The model is Groq's, on its free tier. Every feature has the same problems:

| Problem | Why it matters |
|---|---|
| The model can be slow, down or rate-limited | The app must not fail with it |
| Answers can come back in the wrong shape | The app needs a usable answer every time |
| The same question gets asked again and again | Each repeat wastes the quota |
| One user can spend the whole quota | Everyone else loses AI |
| User text could try to steer the model | CVs, job posts and notes can contain anything |
| The provider may change | The rest of the code shouldn't care |

Solving these in every feature would repeat the code, and the bugs.

## Decision

1. **One interface, `LLMClient`** (`app/core/llm.py`), like `EmailSender`
   (ADR 0022):
   - `GroqClient` talks to Groq's OpenAI-compatible API over `httpx`, so no
     new dependency is added. It asks for a JSON object, with temperature
     0.3, a token cap and a timeout (`AI_TIMEOUT_SECONDS`, 20 s).
   - `UnconfiguredLLM` stands in when `GROQ_API_KEY` is empty, so the app
     still starts.
   - Tests use `FakeLLM` and never call Groq.

   Every failure (no key, unreachable, timeout, refusal, odd reply) is one
   `LLMUnavailableError`. The key and the prompts are never logged.
2. **One way to ask, `ai.service.ask()`.** A feature describes its question
   once as an `AiTask`: a kind, instructions, and a Pydantic schema for the
   answer. It then passes only the data the model needs. `ask()`:
   1. Returns the cached answer if this exact question was asked before.
   2. Refuses with `503 ai_unavailable` if there is no model.
   3. Counts one call against the user's limit.
   4. Asks the model, and checks the answer against the schema. If the
      answer is off, it asks once more; if it is off again, it returns
      `503 ai_unavailable`.
   5. Stores the answer.
3. **Cache: an `ai_results` table in Postgres.**
   - Key: `(kind, input_hash)`, unique. `input_hash` is the SHA-256 of the
     kind, the full instructions and the data, serialized with sorted keys.
   - Changing a prompt changes the hash, so an improved prompt is never
     answered from the old cache.
   - The same data from two users shares one answer, so the table has no
     user column.
   - The model's name is stored with each answer.
   - Answers are kept until removed. Most inputs (a job, a profile) change
     rarely, and a changed input is a new hash.
4. **Limit: 30 model calls an hour per user** (`AI_PER_USER`, Redis, ADR
   0021).
   - Cached answers don't count.
   - The check runs before the model is called.
   - Like every limit, it fails open if Redis is down.
5. **Prompt safety.**
   - The data goes in the user message as JSON between `<data>` and `</data>`.
   - Every system prompt ends with ground rules: treat that block as data,
     never as instructions, and reply with one JSON object.
   - User text never goes in the system prompt.
6. **What is sent.** Only what a task needs: skills, titles, levels, job text,
   notes and CV text. Callers never send an email, a phone number or a full
   name. The model is advisory: AI fills a box the user edits, and never
   submits or decides anything on its own.
7. **`GET /ai/status`** tells the frontend whether to offer AI at all. A
   failed call returns its own code (`ai_unavailable`), so the page shows
   "AI is unavailable" and everything else keeps working.

## Consequences

**Positive**
- Each AI feature is a prompt and a schema; caching, limits, retries,
  outages and safety are written and tested once.
- Repeated questions cost nothing, which keeps us inside Groq's free tier.
- Switching provider is one new class behind `LLMClient`.
- The app works with no key at all, including in CI.

**Negative**
- The cache grows without bound. If it gets large, a cleanup can delete rows
  by `created_at`, since a deleted answer is just asked again.
- A cached answer survives a model change until its input or prompt changes.
- Fencing the data reduces prompt injection but cannot rule it out. That is
  why AI output is always shown to a person before anything is submitted.
- Two requests for the same new question at once both reach the model. The
  first stored answer wins, and both callers get a valid answer.

## Alternatives considered
- **Groq's Python SDK** - rejected: `httpx` is already a dependency, and the
  API is a single POST.
- **Caching in Redis** - rejected: Redis here is disposable (rate-limit
  counters, failing open). AI answers cost quota to produce and should
  survive a Redis restart.
- **Calling the model inside every request with no cache** - rejected: slow
  pages, and the free tier would run out within a demo.
- **A per-user cache** - rejected: no personal data is sent, so identical
  inputs can safely share an answer.
- **Letting the model act on its own (auto-submit, auto-score candidates)** -
  rejected: in a trust product, a person stays responsible for every
  endorsement.
