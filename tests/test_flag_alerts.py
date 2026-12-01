"""An automatic pause or rollback is reported to the operator (PREPZY_ALERT_EMAIL) and never waits for a reply.
The safety action is taken first: a failing alert must not undo it. Alerts are sent once, when the flag pauses."""
from __future__ import annotations

import logging

from prepzy_check import flags as F
from prepzy_check.db import Store
from prepzy_check.flags import Flags


def _bad_audit_row(db) -> None:
    with db.tx() as c:
        c.execute("INSERT INTO checker_v2_audit(id, evidence_id, outcome, source, reviewer) "
                  "VALUES ('x1','e1','wrong_verdict','student_report','r')")


def test_checker_v2_rollback_sends_one_alert():
    sent: list[tuple[str, str]] = []
    db = Store(":memory:")
    f = Flags(db, alert_sender=lambda s, b: sent.append((s, b)))
    for pct in (5, 25):
        f.update({"checker_v2": {"on": True, "percent": pct}}, "owner")
    _bad_audit_row(db)
    assert f.check_checker_v2()["action"] == "rolled_back"
    assert f.check_checker_v2().get("action") is None                  # already paused: no second alert
    assert len(sent) == 1
    subject, body = sent[0]
    assert "Checker V2 paused" in subject and "rolled back from 25%" in body and "1 wrong verdict" in body
    assert "waiting for you" in body                                   # an alert, not an approval request


def test_transcription_pause_sends_one_alert():
    sent: list[tuple[str, str]] = []
    f = Flags(Store(":memory:"), alert_sender=lambda s, b: sent.append((s, b)))
    f.update({"transcription_v2": {"on": True, "percent": 5}}, "owner")
    assert f.check_transcription(1000, 100)["paused"] is False         # healthy: silent
    assert sent == []
    assert f.check_transcription(1000, 160)["action"] == "paused"
    assert len(sent) == 1 and "Transcription V2 paused" in sent[0][0] and "1000 lines" in sent[0][1]


def test_a_failing_alert_never_undoes_the_pause(caplog):
    def boom(subject: str, body: str) -> None:
        raise RuntimeError("smtp down")
    f = Flags(Store(":memory:"), alert_sender=boom)
    f.update({"transcription_v2": {"on": True, "percent": 5}}, "owner")
    with caplog.at_level(logging.ERROR, logger="prepzy.flags"):
        d = f.check_transcription(1000, 160)
    assert d["paused"] is True and f.get("transcription_v2")["paused"] is True
    assert any("flag alert failed" in r.message for r in caplog.records)


def test_default_sender_mails_the_alert_address(monkeypatch):
    class FakeMailer:
        sent: list[tuple] = []

        def send(self, to, subject, body, kind="account"):
            FakeMailer.sent.append((to, subject, kind))
            return True

        def flush(self):
            return True
    import prepzy_check.notifications as N
    monkeypatch.setattr(N, "Mailer", FakeMailer)
    monkeypatch.setenv("PREPZY_ALERT_EMAIL", "ops@example.test")
    F.env_alert_sender("subject", "body")
    assert FakeMailer.sent == [("ops@example.test", "subject", "ops_alert")]


def test_without_an_alert_address_it_only_logs(monkeypatch, caplog):
    monkeypatch.delenv("PREPZY_ALERT_EMAIL", raising=False)
    with caplog.at_level(logging.WARNING, logger="prepzy.flags"):
        F.env_alert_sender("subject", "body")
    assert any("PREPZY_ALERT_EMAIL is not set" in r.message for r in caplog.records)
