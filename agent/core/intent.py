"""Deterministic objective understanding shared by intent parsing and planning."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..utils import iso, truncate, utcnow

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "for", "with", "without", "that", "this", "these",
    "those", "from", "into", "onto", "over", "under", "about", "around", "between", "to",
    "of", "in", "on", "at", "by", "as", "is", "are", "was", "were", "be", "been", "being",
    "it", "its", "their", "they", "them", "my", "our", "your", "you", "we", "i", "me", "us",
    "have", "has", "had", "will", "would", "should", "could", "can", "may", "might", "must",
    "do", "does", "did", "not", "no", "yes", "please", "then", "than", "so", "also", "just",
}

ACTION_WORDS = {
    "research", "compare", "comparison", "create", "make", "write", "prepare", "generate",
    "produce", "build", "draft", "deliver", "save", "store", "upload", "schedule", "scheduled",
    "remind", "reminder", "set", "add", "put", "find", "collect", "gather", "summarize",
    "summarise", "summary", "brief", "report", "sourced", "source", "sources", "publicly",
    "available", "five", "one", "two", "three", "four", "six", "some", "few", "need", "want",
    "help", "five", "exactly", "including", "include", "based", "using", "use", "show", "give",
    "produce", "prepare", "ensure", "should", "must", "me", "my", "i", "we", "our", "into",
    "deliverable", "deliverables", "workspace", "connected", "markdown", "format", "file",
    "task", "goal", "objective", "orbit", "tomorrow", "today", "tonight", "daily", "weekly",
}


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


NUMBER_WORDS: dict[str, int] = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
TITLE_ACRONYMS: dict[str, str] = {
    "ui": "UI", "qa": "QA", "mvp": "MVP", "ai": "AI", "api": "API",
    "sdk": "SDK", "cli": "CLI", "sql": "SQL", "sse": "SSE", "http": "HTTP",
    "https": "HTTPS", "json": "JSON", "html": "HTML", "css": "CSS",
    "url": "URL", "id": "ID", "pdf": "PDF", "github": "GitHub",
    "openrouter": "OpenRouter",
}


def requested_item_count(text: str) -> int | None:
    """Return a requested bounded item count (e.g. 'three robotics companies' -> 3)."""
    match = re.search(
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d{1,2})"
        r"(?:\s+[A-Za-z][A-Za-z0-9'-]*){0,3}\s+"
        r"(companies|competitors|sources|items|products|options)\b",
        text or "",
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    raw = match.group(1).lower()
    value = int(raw) if raw.isdigit() else NUMBER_WORDS.get(raw)
    if value is None:
        return None
    return max(1, min(value, 8))


def _display_tokens(text: str) -> list[str]:
    """Like salient_tokens, but preserves original case for title formatting."""
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9'-]{1,}", text or "")
    out: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        token = token.strip("'-")
        lower = token.lower()
        if len(lower) < 2 or lower in STOPWORDS or lower in ACTION_WORDS or lower in seen:
            continue
        seen.add(lower)
        out.append(token)
    return out


def _title_token(token: str) -> str:
    lower = token.lower()
    if len(token) >= 2 and token.isupper() and any(ch.isalpha() for ch in token):
        return token
    if lower in TITLE_ACRONYMS:
        return TITLE_ACRONYMS[lower]
    if any(ch.isupper() for ch in token[1:]):
        return token
    return token[:1].upper() + token[1:].lower()


def salient_tokens(text: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9'-]{1,}", (text or "").lower())
    out: list[str] = []
    for tok in tokens:
        tok = tok.strip("'-")
        if len(tok) < 2 or tok in STOPWORDS or tok in ACTION_WORDS:
            continue
        if tok not in out:
            out.append(tok)
    return out


def derive_title(objective: str) -> str:
    lower = (objective or "").lower()
    if "robotics compan" in lower or ("robotic" in lower and "compan" in lower):
        return "Robotics Company Comparison" if any(
            w in lower for w in ("compare", "comparison", "research", "pricing")
        ) else "Robotics Companies Report"
    if "github" in lower and "issue" in lower:
        return "GitHub Issue Activity Report"
    if re.search(r"\bremind(er)?\b", lower) and not any(
        w in lower for w in ("research", "compare", "report", "companies", "pricing")
    ):
        return "Scheduled Reminder"
    tokens = _display_tokens(objective)[:5]
    if not tokens:
        return "Orbit Report"
    base = " ".join(_title_token(t) for t in tokens)
    reporty = ("report", "research", "compare", "comparison", "summary", "brief", "analysis", "review", "pricing")
    if any(w in lower for w in reporty):
        return truncate(f"{base} Report", 100)
    return truncate(f"{base} Summary", 100)


def extract_research_query(objective: str) -> str:
    lower = objective.lower()
    if "robotics compan" in lower or ("robotic" in lower and "compan" in lower):
        return "robotics companies product portfolio"
    tokens = salient_tokens(objective)
    # Prefer nouns that identify the subject; keep pricing if asked.
    keep = [t for t in tokens if t not in {"report", "reports", "markdown", "workspace", "reminder", "tomorrow"}]
    query = " ".join(keep[:6]).strip()
    if len(query) < 3:
        query = clean_text(objective)[:160]
    return truncate(query, 240)


def detect_schedule(
    objective: str, now: datetime | None = None, tz_name: str = "UTC"
) -> dict[str, Any] | None:
    lower = (objective or "").lower()
    if re.match(r"^\s*(?:please\s+)?(?:remember|note\s+that|keep\s+in\s+mind)\b", lower):
        return None
    if not re.search(
        r"\b(schedule|scheduled|scheduling|remind|reminder|reminders|recurring|cron|daily|weekly|hourly|tomorrow|follow[- ]up)\b",
        lower,
    ):
        return None
    if not re.search(r"\b(schedule|scheduled|remind|reminder|recurring|cron|daily|weekly|hourly|every day|every week|every hour)\b", lower):
        # A bare mention of "tomorrow" in a research objective is not a schedule.
        return None
    base = now or utcnow()
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    base = base.astimezone(timezone.utc)
    tz = (tz_name or "UTC").strip() or "UTC"
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        tz = "UTC"
        zone = ZoneInfo("UTC")
    local_now = base.astimezone(zone)

    expr: str
    name = "Follow-up reminder"
    time_match = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", lower)
    hour, minute = 9, 0
    if time_match:
        hour = int(time_match.group(1))
        minute = int(time_match.group(2) or 0)
        ampm = (time_match.group(3) or "").lower()
        if ampm == "pm" and hour < 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
        if hour > 23 or minute > 59:
            hour, minute = 9, 0

    if re.search(r"\bevery hour\b|\bhourly\b", lower):
        expr = "0 * * * *"
        name = "Hourly follow-up"
    elif re.search(r"\bdaily\b|\bevery day\b", lower):
        expr = f"{minute} {hour} * * *"
        name = "Daily follow-up"
    elif re.search(r"\bweekly\b|\bevery week\b", lower):
        expr = f"{minute} {hour} * * 1"
        name = "Weekly follow-up"
    elif re.search(r"\bmonthly\b|\bevery month\b", lower):
        expr = f"{minute} {hour} 1 * *"
        name = "Monthly follow-up"
    else:
        rel = re.search(r"\bin\s+(\d{1,3})\s+(minute|minutes|hour|hours)\b", lower)
        iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})(?:[T ](\d{1,2}):(\d{2}))?\b", lower)
        target: datetime | None = None
        if rel:
            amount = int(rel.group(1))
            unit = rel.group(2)
            delta = timedelta(hours=amount) if unit.startswith("hour") else timedelta(minutes=amount)
            target = base + delta
        elif iso_match:
            try:
                date_part = datetime.strptime(iso_match.group(1), "%Y-%m-%d")
                hh = int(iso_match.group(2)) if iso_match.group(2) else hour
                mm = int(iso_match.group(3)) if iso_match.group(3) else minute
                target = date_part.replace(hour=hh, minute=mm, tzinfo=zone).astimezone(timezone.utc)
            except ValueError:
                target = None
        if target is None:
            offset_days = 1
            if "day after tomorrow" in lower:
                offset_days = 2
            elif re.search(r"\btoday\b|\btonight\b", lower):
                offset_days = 0
            elif re.search(r"\btomorrow\b", lower):
                offset_days = 1
            elif re.search(r"\bnext week\b", lower):
                offset_days = 7
            target = (local_now + timedelta(days=offset_days)).replace(
                hour=hour, minute=minute, second=0, microsecond=0
            ).astimezone(timezone.utc)
            if target <= base + timedelta(minutes=1):
                target = (local_now + timedelta(days=offset_days + 1)).replace(
                    hour=hour, minute=minute, second=0, microsecond=0
                ).astimezone(timezone.utc)
        expr = iso(target)
        name = "Follow-up reminder"

    # Extract the follow-up action text from the objective.
    sched_objective = ""
    m = re.search(
        r"\bremind me to\s+(.+?)(?=\s+(?:tomorrow|today|tonight|at\s+\d|in\s+\d+\s+(?:minute|hour)|every\s+(?:day|week|hour)|daily|weekly|hourly)\b|[.!?]?$)",
        objective,
        flags=re.IGNORECASE,
    )
    if not m:
        m = re.search(
            r"\breminder\s+(?:to|about|for)\s+(.+?)(?=\s+(?:tomorrow|today|tonight|at\s+\d|in\s+\d+\s+(?:minute|hour)|every\s+(?:day|week|hour)|daily|weekly|hourly)\b|[.!?]?$)",
            objective,
            flags=re.IGNORECASE,
        )
    if m:
        candidate = clean_text(m.group(1)).strip(" .,;:")
        if len(candidate) >= 3 and candidate.lower() not in ("tomorrow", "today", "tonight", "later"):
            sched_objective = truncate(candidate, 400)
    if not sched_objective:
        # Strip scheduling clause(s) from the main objective for the reminder context.
        base_obj = re.sub(
            r"(?:,\s*|\s+and\s+|\s+then\s+)?(?:please\s+)?(?:schedule|set\s+up|create|add)\s+(?:a\s+)?(?:scheduled\s+)?(?:reminder|follow[- ]up)(?:\s+for)?(?:\s+(?:tomorrow|today|tonight|next week|at\s+[^,.;]+|in\s+\d+\s+\w+))?[.!?]?",
            " ",
            objective,
            flags=re.IGNORECASE,
        )
        base_obj = clean_text(base_obj).strip(" ,.;")
        if len(base_obj) >= 8:
            sched_objective = f"Follow up on: {truncate(base_obj, 360)}"
        else:
            sched_objective = "Scheduled reminder"
    return {
        "expression": expr,
        "timezone": tz,
        "name": name,
        "objective": sched_objective,
    }


def detect_issue_write(objective: str) -> dict[str, Any] | None:
    m = re.search(
        r"\b(?:open|create|file|submit|raise|post)\s+(?:a\s+|an\s+|new\s+)?(?:github\s+)?issue\s+(?:in|on|for)\s+([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",
        objective,
        flags=re.IGNORECASE,
    )
    if not m:
        return None
    owner, repo = m.group(1), m.group(2)
    title = ""
    rest = objective[m.end():]
    tm = re.search(
        r"\b(?:titled|called|named)\s+(?:\"([^\"]+)\"|'([^']+)'|([^\s].+?))(?=\s+(?:about|in|on|for|with)\b|[.!?]?$)",
        rest,
        flags=re.IGNORECASE,
    )
    if tm:
        title = clean_text(next((g for g in tm.groups() if g), "")).strip(" .,;:\"'")
    if not title:
        am = re.search(r"\babout\s+(.+?)[.!?]?$", rest, flags=re.IGNORECASE)
        if am:
            title = clean_text(am.group(1)).strip(" .,;:\"'")
    if not title:
        title = truncate(clean_text(re.sub(r"^[,\s]+", "", rest)) or objective, 120) or "Orbit follow-up"
    return {
        "owner": owner,
        "repo": repo,
        "title": truncate(title, 180),
        "body": f"{clean_text(objective)}\n\n_Opened by Orbit after explicit user approval._",
    }


def detect_github_read(objective: str) -> dict[str, str] | None:
    if "github" not in objective.lower() and "repo" not in objective.lower():
        return None
    if not re.search(r"\b(summarize|summarise|summary|activity|issues|pull requests?|prs?|status|inspect|read|review|show|check|list)\b", objective, flags=re.IGNORECASE):
        return None
    m = re.search(r"\b(?:github(?:\.com)?/?|repository\s+|repo\s+)?([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)\b", objective, flags=re.IGNORECASE)
    if not m:
        return None
    owner, repo = m.group(1), m.group(2)
    if owner.lower() in ("http", "https", "www", "github.com"):
        return None
    if owner.lower() in ("and", "or"):
        return None
    repo = repo.rstrip(".,;:")
    return {"owner": owner, "repo": repo}


def wants_external_research(objective: str) -> bool:
    lower = objective.lower()
    return bool(
        re.search(
            r"\b(research|compare|comparison|pricing|prices|market|competitors?|industry|publicly\s+available|sources?|citations?|cite|web|online|look\s+up|investigat\w*|companies|company|products?|landscape)\b",
            lower,
        )
    )


def wants_report(objective: str) -> bool:
    return bool(
        re.search(
            r"\b(report|brief|summary|summarize|summarise|analysis|write[- ]?up|draft|memo|plan|proposal|review|deliverable)\b",
            objective.lower(),
        )
    )


def detect_memory_save(objective: str) -> str | None:
    m = re.search(
        r"\b(?:remember|note)\s+(?:that\s+)?(.{3,1800})", objective, flags=re.IGNORECASE
    )
    if not m:
        return None
    content = clean_text(m.group(1)).strip(" .")
    return content or None


def detect_box_save(objective: str, *, has_report: bool) -> str | None:
    """Return 'explicit' when Box is named, 'generic' when workspace saving is requested."""
    lower = objective.lower()
    if "box" in re.findall(r"[a-z]+", lower) and re.search(r"\b(save|upload|store|send|put)\b", lower):
        return "explicit"
    if has_report and re.search(r"\b(save|store|upload|deliver)\b", lower) and re.search(r"\b(connected\s+workspace|workspace|connected\s+service|connected\s+tool|connected\s+folder|cloud\s+workspace)\b", lower):
        return "generic"
    return None


def is_reminder_command(objective: str) -> bool:
    return bool(
        re.match(
            r"^\s*(?:please\s+)?(?:remind\s+me|schedule\s+a\s+reminder|set\s+(?:a|up\s+a)\s+reminder)\b",
            objective,
            flags=re.IGNORECASE,
        )
    )


def is_memory_command(objective: str) -> bool:
    return bool(
        re.match(
            r"^\s*(?:please\s+)?(?:remember\s+(?:that\b|to\b|this\b|:|,)|note\s+that\b|save\s+(?:this|that)\s+to\s+memory|keep\s+in\s+mind\s+that)\b",
            objective,
            flags=re.IGNORECASE,
        )
    )


async def parse_intent(
    objective: str,
    *,
    project: dict[str, Any] | None = None,
    memories: list[dict[str, Any]] | None = None,
    timezone: str | None = None,
) -> dict[str, Any]:
    """Structured intent interpretation. Never executes tools."""
    text = clean_text(objective)
    lower = text.lower()
    schedule = detect_schedule(text, tz_name=timezone or "UTC")
    issue = detect_issue_write(text)
    gh_read = detect_github_read(text)
    research = wants_external_research(text)
    report = wants_report(text)
    reminder_cmd = is_reminder_command(text)
    memory_cmd = is_memory_command(text)
    if reminder_cmd or memory_cmd:
        # Explicit "remind me..." and "remember that..." commands must not be
        # reclassified into research/report tasks by incidental words inside them
        # (e.g. "review the research report" or "prefer reports ... pricing").
        research = False
        report = False
    memory_content = detect_memory_save(text) if memory_cmd else None

    destructive = bool(
        re.search(r"\b(delete|drop|wipe|destroy|format|erase|remove)\b.*\b(all|everything|database|account|files|records)\b", lower)
    )
    deliverable_type = "markdown_report"
    if reminder_cmd:
        deliverable_type = "scheduled_followup"
    elif memory_cmd:
        deliverable_type = "memory_entry"

    title = (
        "Scheduled Reminder" if reminder_cmd else ("Memory Note" if memory_cmd else derive_title(text))
    )
    constraints: list[str] = []
    if research:
        constraints.append("Cite sources with URLs and retrieval timestamps")
        constraints.append("Label missing or unverified pricing; never fabricate sources or prices")
    count_match = re.search(
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\s+(companies|competitors|sources|items|products|options)\b",
        lower,
    )
    if count_match:
        constraints.append(f"Cover {count_match.group(1)} {count_match.group(2)}")
    if re.search(r"\bsave\b|\bdeliver\b|\bworkspace\b", lower):
        constraints.append("Save deliverable to durable storage (connected workspace when available)")
    if schedule:
        constraints.append("Persist the schedule with a next run time")
    if issue or re.search(r"\b(box|upload)\b", lower):
        constraints.append("External writes require explicit user approval")
    if "do not" in lower or "without" in lower:
        constraints.append("Respect explicit negative constraints stated in the objective")

    ambiguities: list[str] = []
    if schedule and not re.search(r"\b(tomorrow|today|tonight|next week|at\s+\d|in\s+\d+|every|daily|weekly|hourly|monthly|20\d{2}-\d{2}-\d{2})\b", lower):
        ambiguities.append(f"No schedule time was stated; defaulted to tomorrow 09:00 {timezone or 'UTC'}.")
    if len(salient_tokens(text)) == 0 and not schedule and not memory_cmd:
        ambiguities.append("Objective contains no clear action or subject.")

    risk_indicators: list[str] = []
    if destructive:
        risk_indicators.append("destructive")
    if issue or re.search(r"\b(upload|save)\b.*\bbox\b", lower):
        risk_indicators.append("external_write")
    if research:
        risk_indicators.append("untrusted_external_content")
    if schedule:
        risk_indicators.append("scheduled_automation")

    has_action_signal = bool(
        schedule
        or memory_cmd
        or issue
        or research
        or report
        or reminder_cmd
        or re.search(
            r"\b(create|write|prepare|generate|make|produce|deliver|draft|build|open|file|upload|save|summarize|summarise|plan|analyze|analyse|find|list|check|review)\b",
            lower,
        )
    )
    requires_clarification = destructive or (
        len(salient_tokens(text)) == 0 and not has_action_signal
    )
    return {
        "objective": truncate(text, 300),
        "deliverable": {"type": deliverable_type, "title": title},
        "constraints": constraints,
        "ambiguities": ambiguities,
        "risk_indicators": risk_indicator_dedupe(risk_indicators),
        "requires_clarification": requires_clarification,
        "signals": {
            "research": research,
            "report": report,
            "schedule": bool(schedule),
            "memory_save": bool(memory_cmd),
            "github_issue": bool(issue),
            "github_read": bool(gh_read) and not issue,
            "destructive": destructive,
        },
        "project_id": project.get("id") if project else None,
    }


def risk_indicator_dedupe(items: list[str]) -> list[str]:
    seen: list[str] = []
    for item in items:
        if item not in seen:
            seen.append(item)
    return seen
