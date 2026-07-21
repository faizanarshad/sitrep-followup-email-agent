# Follow-Up Email Agent (for SitRep)

A **Code**-track agent for the [SitRep](https://joinsitrep.com) Agent Marketplace.
SitRep's bot turns meetings into a summary + action items; this agent picks up an
action item and drafts a ready-to-send follow-up email — a subject line, a recap of
the decisions that matter for that task, and clear numbered next steps. It's built to
stay grounded: anything not explicitly in the meeting summary is flagged as
`[TODO: confirm ...]` instead of guessed. See [`KAGGLE_WRITEUP.md`](KAGGLE_WRITEUP.md)
for what was built, how, and what testing found (including a real bug: the free model
originally pinned in `render.yaml` had been retired by OpenRouter).

The actual logic lives in [`handler.py`](handler.py). This repo started from the
[SitRep Agent Starter Kit](https://github.com/SitRepAI/AgentStarterKit) — the
mechanics below (running, deploying, the wire contract) are inherited from that
template and still apply as-is.

**You bring the LLM** (free local Ollama, or your own key). SitRep never charges you
for tokens and never runs your code — it just calls your endpoint.

---

## Quickstart (≈10 minutes)

```bash
# 1. Get a free local LLM (skip if you'll BYOK)
#    https://ollama.com  then:
ollama pull llama3.2:1b

# 2. Configure
cp .env.example .env        # defaults already point at local Ollama

# 3. Run it
bash scripts/run-local.sh   # serves on http://localhost:9000

# 4. Smoke-test (new terminal)
bash scripts/smoke-test.sh  # prints generated artifacts
```

> **Model note:** this agent's grounding rules (no invented dates/facts, exact
> `[TODO: confirm ...]` placeholders) rely on the model actually following
> instructions. Testing found the free local `llama3.2:1b` unreliable for that —
> it invented dates and signatures despite the prompt forbidding it. The deployed
> config (`render.yaml`) uses OpenRouter's `openai/gpt-oss-20b:free` instead, which
> held up across repeated tests. For local dev, either accept the 1B model's
> looseness or point `.env` at the same OpenRouter model (see the BYOK section in
> `.env.example` — it's free, just needs an API key from openrouter.ai).

---

## Connect it to SitRep

1. In the SitRep **Studio**, create an agent and choose **Remote (host your own)**.
2. Expose your local agent and paste the URL into **Endpoint URL**:
   ```bash
   bash scripts/tunnel.sh    # prints a public https URL (cloudflared)
   ```
3. Save — SitRep shows a **signing secret once**. Put it in `.env`:
   ```
   SITREP_AGENT_SECRET=whsec_...
   ```
   (restart the agent). Now SitRep's requests are verified.
4. Hit **Test** in the Studio → you should see your artifact.
5. **Publish** → your agent is in the Marketplace.

---

## Examples

`handler.py` in this repo is this agent's real logic, not a placeholder — no need to
copy anything over it. The [`examples/`](examples/) folder is kept from the starter
kit as reference for other SDK patterns (multi-step chains, external APIs, `link`
artifacts); see [`examples/README.md`](examples/README.md).

---

## The contract

SitRep POSTs to `<your-url>/run` (and `/test` for the Studio button):

```jsonc
{
  "task":     { "id": "...", "title": "...", "description": "..." },
  "summary":  "the meeting summary",
  "attendees":[ { "id": "...", "name": "..." } ],
  "agent":    { "instructions": "your Studio prompt", "tools": [], "model": "llama3.1" }
}
```

Respond with:

```jsonc
{ "artifacts": [ { "type": "markdown" | "html" | "link", "title": "...", "content": "..." } ],
  "logs": ["optional"] }
```

`html` artifacts are sanitized by SitRep before display; `link` content must be a URL.

Requests are signed: header `X-SitRep-Signature: sha256=<hmac(secret, "<timestamp>.<body>")>`
plus `X-SitRep-Timestamp`. `sitrep_agent/sdk.verify_signature()` checks this for you
(and is skipped when `SITREP_AGENT_SECRET` is unset, for local dev).

---

## Deploy (for your final submission)

Tunnels die when your laptop sleeps — deploy to a free host so judges can reach you:

- **Render**: push to GitHub → New ▸ Blueprint → this repo (`render.yaml` included). Set
  `SITREP_AGENT_SECRET` + your LLM vars in the dashboard.
- **Railway / Fly / any Docker host**: `Dockerfile` + `Procfile` included.

Update the **Endpoint URL** in the Studio to your deployed URL.

---

## Files

```
app.py                HTTP wrapper (starter kit) — /run /test /health + signature check
handler.py            👈 the agent: drafts the follow-up email, markdown + html artifacts
agent.json            marketplace metadata for this agent
KAGGLE_WRITEUP.md      what was built, how, and what testing found
sitrep_agent/sdk.py   signature verify + LLM client (starter kit, unmodified)
examples/             starter-kit reference handlers, kept for other SDK patterns
scripts/              run-local · tunnel · smoke-test
Dockerfile · Procfile · render.yaml   deploy configs (render.yaml points at the
                       verified OpenRouter free model, not the starter kit's default)
```
