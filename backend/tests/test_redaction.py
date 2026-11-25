import json
import logging

from app.core.logging import configure_logging
from app.core.redaction import REDACTED, redact, redact_text


def test_redact_text_patterns():
    assert "abc.def" not in redact_text("Authorization: Bearer abc.def")
    assert "hunter2" not in redact_text("login failed password=hunter2 user=x")
    token = "oblix_production_ab12cd34_" + "x" * 43
    redacted = redact_text(f"token used {token}")
    assert "x" * 43 not in redacted
    assert "oblix_production_ab12cd34_" in redacted
    assert "user=x" in redact_text("password=hunter2 user=x")


def test_redact_nested_mapping():
    data = {
        "username": "alice",
        "password": "p",
        "nested": {"api_key": "k", "items": [{"client_secret": "c"}]},
        "Authorization": "Bearer t",
    }
    out = redact(data)
    assert out["username"] == "alice"
    assert out["password"] == REDACTED
    assert out["nested"]["api_key"] == REDACTED
    assert out["nested"]["items"][0]["client_secret"] == REDACTED
    assert out["Authorization"] == REDACTED


def test_log_records_are_redacted(capsys):
    configure_logging("INFO", json_output=True)
    log = logging.getLogger("oblix.test")
    log.info("calling supplier with password=%s", "hunter2", extra={"api_key": "KEY-1"})
    try:
        raise ValueError("token=abc123secret")
    except ValueError:
        log.exception("failure")
    out = capsys.readouterr().out
    assert "hunter2" not in out
    assert "KEY-1" not in out
    assert "abc123secret" not in out
    lines = [json.loads(line) for line in out.strip().splitlines()]
    assert lines[0]["api_key"] == REDACTED
