from __future__ import annotations

import html

from telegram_mcp_server.models import SEVERITY_EMOJI, Severity


def format_alert(
    severity: Severity,
    title: str,
    body: str,
    details: dict[str, str] | None = None,
    suggested_action: str | None = None,
) -> str:
    """Format an alert into Telegram HTML.

    Output pattern::

        {emoji} <b>{SEVERITY}</b> | {title}
        {body}
        {key}: {value}
        → {suggested_action}

    All user-provided text (title, body, detail keys/values, suggested_action)
    is HTML-escaped to prevent Telegram HTML parse errors on ``<``, ``>``, ``&``.
    The structural tags ``<b>``/``</b>`` and the emoji / arrow prefixes are not
    escaped. Inputs must not contain newlines. Detail keys must not contain the
    substring ``": "`` (colon + space) and must not start with ``"→ "`` (arrow +
    space); otherwise ``parse_alert`` cannot recover them unambiguously because
    the format has no escaping scheme beyond HTML entities.
    """
    emoji = SEVERITY_EMOJI[severity]
    lines = [
        f"{emoji} <b>{severity.value}</b> | {html.escape(title)}",
        html.escape(body),
    ]
    if details:
        for k, v in details.items():
            lines.append(f"{html.escape(k)}: {html.escape(v)}")
    if suggested_action:
        lines.append(f"→ {html.escape(suggested_action)}")
    return "\n".join(lines)


def parse_alert(text: str) -> dict[str, object]:
    """Inverse of ``format_alert``.

    Returns a dict with keys ``severity``, ``title``, ``body``, ``details``,
    ``suggested_action``. Raises ``ValueError`` if the input does not match the
    expected format.
    """
    lines = text.split("\n")
    if len(lines) < 2:
        raise ValueError(f"alert must have at least 2 lines, got {len(lines)}")

    first = lines[0]
    b_open = first.find("<b>")
    b_close = first.find("</b>")
    if b_open == -1 or b_close <= b_open:
        raise ValueError(f"first line missing <b>...</b>: {first!r}")
    severity_str = first[b_open + len("<b>") : b_close]
    try:
        severity = Severity(severity_str)
    except ValueError as exc:
        raise ValueError(f"unknown severity {severity_str!r}") from exc
    after_close = first[b_close + len("</b>") :]
    sep = " | "
    if not after_close.startswith(sep):
        raise ValueError(f"expected {sep!r} after </b>, got {after_close!r}")
    title = html.unescape(after_close[len(sep) :])

    body = html.unescape(lines[1])

    details: dict[str, str] = {}
    suggested_action: str | None = None
    arrow_prefix = "→ "
    for line in lines[2:]:
        if line.startswith(arrow_prefix):
            suggested_action = html.unescape(line[len(arrow_prefix) :])
            continue
        if ": " not in line:
            raise ValueError(f"detail line missing ': ': {line!r}")
        k, v = line.split(": ", 1)
        details[html.unescape(k)] = html.unescape(v)

    return {
        "severity": severity,
        "title": title,
        "body": body,
        "details": details,
        "suggested_action": suggested_action,
    }
