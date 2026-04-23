from __future__ import annotations

from hypothesis import given, settings, strategies as st

from telegram_mcp_server.formatter import format_alert, parse_alert
from telegram_mcp_server.models import Severity


_NO_NEWLINE = st.text(min_size=1).filter(lambda s: "\n" not in s)

_KEY = st.text(min_size=1).filter(
    lambda s: "\n" not in s and ": " not in s and not s.startswith("→ ")
)

_DETAILS = st.dictionaries(_KEY, _NO_NEWLINE, min_size=0, max_size=5)

_OPTIONAL_ACTION = st.one_of(st.none(), _NO_NEWLINE)


@given(
    severity=st.sampled_from(list(Severity)),
    title=_NO_NEWLINE,
    body=_NO_NEWLINE,
    details=_DETAILS,
    suggested_action=_OPTIONAL_ACTION,
)
@settings(max_examples=100)
def test_alert_round_trip(
    severity: Severity,
    title: str,
    body: str,
    details: dict[str, str],
    suggested_action: str | None,
) -> None:
    formatted = format_alert(severity, title, body, details, suggested_action)
    parsed = parse_alert(formatted)
    assert parsed["severity"] == severity
    assert parsed["title"] == title
    assert parsed["body"] == body
    assert parsed["details"] == details
    assert parsed["suggested_action"] == suggested_action


def test_format_alert_example() -> None:
    out = format_alert(
        Severity.CRITICAL,
        "DB down",
        "Primary unreachable",
        {"region": "us-east-1", "db": "orders"},
        "page oncall",
    )
    assert out == (
        "🔴 <b>CRITICAL</b> | DB down\n"
        "Primary unreachable\n"
        "region: us-east-1\n"
        "db: orders\n"
        "→ page oncall"
    )


def test_format_alert_escapes_html() -> None:
    out = format_alert(Severity.INFO, "a<b>c&d", "x>y", {"k&v": "<v>"}, "a&b")
    assert "a&lt;b&gt;c&amp;d" in out
    assert "x&gt;y" in out
    assert "k&amp;v: &lt;v&gt;" in out
    assert "→ a&amp;b" in out
    assert "<b>INFO</b>" in out


def test_parse_alert_rejects_too_few_lines() -> None:
    import pytest
    with pytest.raises(ValueError):
        parse_alert("🔴 <b>INFO</b> | title")


def test_parse_alert_rejects_unknown_severity() -> None:
    import pytest
    with pytest.raises(ValueError):
        parse_alert("🔴 <b>BOGUS</b> | title\nbody")
