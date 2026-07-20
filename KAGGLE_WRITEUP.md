# Follow-Up Email Agent — Kaggle Writeup

**Track:** Code
**Repo:** https://github.com/faizanarshad/sitrep-followup-email-agent (MIT licensed)
**Marketplace listing:** [ADD YOUR PUBLISHED AGENT URL HERE]

## The problem

Every meeting ends with the same unpaid tax: someone has to turn "we agreed to launch
pricing on the 30th" into an actual email that gets sent. It's rarely hard, but it's
tedious, it gets postponed, and postponed follow-ups are the single biggest reason
decisions made in a meeting quietly die before anyone acts on them. SitRep already
captures the summary and the action item — the only missing piece is turning that into
something a human can hit send on.

## What I built

A **Follow-Up Email Agent** that takes a SitRep action item (e.g. "Send pricing
follow-up to Acme") plus the meeting summary and attendee list, and returns a
ready-to-send email: a subject line, a greeting addressed to the actual attendees, a
recap of only the decisions relevant to that task, and clear numbered next steps. The
system prompt is built to keep it grounded — anything uncertain (a deadline, an owner)
should be left as an explicit `[TODO: confirm ...]` rather than guessed. That's a prompt
instruction, not a hard guarantee — see Testing below for where it held and where it
didn't.

It returns **two artifacts for the same email**: a Markdown draft (easy to copy into
Gmail/Outlook or hand-edit) and an HTML preview, so the person picking up the task can
see the finished product at a glance before sending.

## How it works

Built on the SitRep Agent Starter Kit — a FastAPI service (`app.py`) that verifies
SitRep's signed webhook requests and hands the payload to `handler(input, ctx)` in
`handler.py`. The handler:

1. Pulls the task title/description and attendee names out of `AgentInput`.
2. Builds a compact prompt: the action item, its details, the recipient list, and the
   full meeting summary.
3. Uses `ctx.instructions` (a Studio-configurable system prompt) if the agent owner set
   one, else falls back to a built-in prompt encoding "recap + numbered next steps +
   no invented facts + subject line first."
4. Sends that to `ctx.llm.complete()` at `temperature=0.2` — the SDK's
   OpenAI-compatible chat client, which works against local Ollama or any BYOK provider.
5. Parses the `Subject: ...` line off the response and renders the body as both a
   Markdown artifact and a small inline-styled HTML preview.
6. Logs each step via `ctx.log()`.

~85 lines, no framework beyond FastAPI + httpx — matching the starter kit's "just
Python, httpx, and your ideas" philosophy.

## Design decisions worth calling out

- **Subject-line extraction over a rigid template.** The model emits `Subject: ...` as
  its first line and I parse it out, so the two artifacts get a clean, distinct title
  in the SitRep UI without hardcoding format.
- **Two artifacts, one email.** The person triaging the task shouldn't have to imagine
  what the Markdown renders as — the HTML preview shows the finished product directly.
- **Grounding rules, deliberately over-specified.** The prompt forbids inventing facts,
  bans every bracket placeholder except the literal `[TODO: confirm <what>]` format, and
  forbids implying when the meeting happened unless the summary says so. This level of
  specificity turned out to matter a lot in practice — see Testing.
- **Respecting `ctx.instructions`.** A SitRep user's own Studio prompt (tone, signature
  block, company voice) overrides my built-in one. The built-in prompt is a solid
  default, not a hard constraint, which matters for Marketplace adoption across
  businesses with different voices.

## Testing — and a real failure I found and fixed

Verified via `run-local.sh` + `smoke-test.sh`, run repeatedly (grounding claims need more
than one sample, since output is non-deterministic) against **two** backends — testing
only the free local model would have hidden the problem below.

**Local Ollama, `llama3.2:1b`, default `temperature=0.7`:** this is where grounding
failed. The model invented deadlines, a fabricated "yesterday's meeting," and a
`[Your Name]` signature the prompt explicitly forbade — while still occasionally
producing correct-looking `[TODO: ...]` markers elsewhere, which made the failures easy
to miss on a skim. Dropping temperature to `0.2` and tightening the prompt reduced but
didn't eliminate this: a 1B model's instruction-following, not the prompt or sampling
settings, was the bottleneck.

**The actually-deployed config, tested directly:** `render.yaml` pins `MODEL` to
`meta-llama/llama-3.1-8b-instruct:free` on OpenRouter — a slug that no longer exists
(OpenRouter 404s on it now). Unmodified, this repo's deploy config would have failed on
every real request. I only caught this by deliberately testing the actual deployment
target instead of trusting that local-Ollama behavior would generalize. I swapped it for
`openai/gpt-oss-20b:free` (currently live on the free tier) in `render.yaml` and
`.env.example`. Across 4 runs of the sample payload and 2 of an edge case (no attendees,
no task description), every draft stayed grounded, used the exact `[TODO: confirm ...]`
format for the one genuinely unstated fact, and never fabricated a signature, date, or
stakeholder.

Takeaway: for a grounding-sensitive task, the model matters more than the prompt, and
"works on my local Ollama" isn't the same claim as "works on what's actually deployed."

## What I'd add with more time

- Per-attendee personalization — splitting into N artifacts, one per attendee, using
  what each person specifically said (needs transcripts, not just summaries).
- A tone/style setting in `agent.json` ("formal," "casual," "brief") for Studio users
  who don't want to write their own system prompt.
- Sending the draft directly via Gmail/Outlook OAuth instead of just drafting it.
