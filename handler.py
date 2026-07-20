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
- Recaps only the decisions and context relevant to this specific action item
- States clear, numbered next steps, with owners and deadlines when known
- Closes with a direct call to action

Do not invent facts, names, dates, or numbers that aren't in the summary — mark
anything uncertain as [TODO: confirm ...]. Keep it under 200 words.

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
    draft = await ctx.llm.complete(system=system, prompt=user)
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
