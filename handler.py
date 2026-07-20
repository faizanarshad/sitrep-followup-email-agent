"""Follow-Up Email Agent — turns a meeting action item into a ready-to-send
follow-up email, addressed to the meeting attendees.

Returns two artifacts for the same email: a markdown draft (easy to copy/edit)
and an HTML preview (what it'll look like rendered).
"""
from __future__ import annotations

from sitrep_agent.sdk import AgentInput, Ctx

SYSTEM_PROMPT = """You are a sharp executive assistant who drafts follow-up emails after meetings.

Given a meeting action item and the meeting summary, write a concise, professional
follow-up email that:
- Opens with a warm, specific greeting to the recipients (by name if given)
- Recaps only the decisions and context that are explicitly stated in the meeting
  summary and are relevant to this specific action item
- States clear, numbered next steps, using only owners, deadlines, and details that
  are explicitly stated in the summary or task
- Closes with a direct call to action, and no sign-off name (the sender adds their
  own name — do not write "Best, [Your Name]" or similar)

Grounding rules — follow these exactly:
- Every claim, date, number, owner, and next step must be traceable to the meeting
  summary or the action item text given to you. If it isn't there, don't say it.
- Never state or imply when the meeting itself happened (no "today", "yesterday",
  "our meeting last week") unless the summary explicitly gives that date.
- Never invent additional tasks, teams, or stakeholders beyond what's stated.
- The ONLY placeholder syntax you may use for missing information is exactly
  `[TODO: confirm <what>]` — e.g. `[TODO: confirm deadline]`. Never use any other
  bracketed placeholder like [Deadline], [$X], [Product Name], or [Your Name].
- Keep it under 200 words.

Format your reply as plain text with the subject line first, exactly like:
Subject: <subject line>

<email body>"""


def _split_subject(draft: str) -> tuple[str, str]:
    """Pull the `Subject: ...` first line out of the draft, if present."""
    lines = draft.strip().splitlines()
    if lines and lines[0].lower().startswith("subject:"):
        subject = lines[0].split(":", 1)[1].strip()
        body = "\n".join(lines[1:]).strip()
        return subject or "Follow-up", body
    return "Follow-up", draft.strip()


def _to_html(subject: str, body: str) -> str:
    paragraphs = "".join(
        f"<p>{line}</p>" for line in body.split("\n") if line.strip()
    )
    return (
        '<div style="font-family:sans-serif;max-width:640px;line-height:1.5">'
        f"<h2>{subject}</h2>{paragraphs}</div>"
    )


async def handler(input: AgentInput, ctx: Ctx) -> dict:
    task = input.task
    title = task.get("title") or "Follow-up"

    names = [a.get("name") for a in input.attendees if a.get("name")]
    recipients = ", ".join(names) if names else "the team"
    ctx.log(f"drafting follow-up email for {len(names)} attendee(s)")

    user = (
        f"Action item: {title}\n"
        f"{('Details: ' + task['description']) if task.get('description') else ''}\n"
        f"Recipients: {recipients}\n\n"
        f"Meeting summary:\n{input.summary}"
    )

    # Prefer the prompt the creator wrote in the Studio; fall back to ours.
    system = ctx.instructions.strip() or SYSTEM_PROMPT
    # Low temperature: this task is grounding-sensitive (recapping real decisions),
    # not creative writing — favor faithfulness over varied phrasing.
    draft = await ctx.llm.complete(system=system, prompt=user, temperature=0.2)
    subject, body = _split_subject(draft)
    ctx.log(f"drafted subject: {subject}")

    return {
        "artifacts": [
            {
                "type": "markdown",
                "title": subject,
                "content": f"**To:** {recipients}\n\n{body}",
            },
            {
                "type": "html",
                "title": f"{subject} (preview)",
                "content": _to_html(subject, body),
            },
        ]
    }
