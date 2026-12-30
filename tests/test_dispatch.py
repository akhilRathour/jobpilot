import pytest

from pilot import browser, db, dispatch
from pilot.core import Settings


@pytest.mark.parametrize(
    "kind", ["success", "ambiguous", "challenge", "unknown", "stop", "limit", "dry"]
)
def test_dispatch_boundary(kind, job, candidate, monkeypatch):
    # An in-memory sink only. Never open a browser or connect to a site.
    calls = []

    class Sink:
        def inspect(self, j, folder):
            return dispatch.Preflight(
                kind != "unknown", kind == "challenge", "Local fixture"
            )

        def send_once(self, stop):
            calls.append(1)
            if kind == "ambiguous":
                raise TimeoutError
            return "Fixture receipt"

    monkeypatch.setattr(browser, "VALIDATED_AUTO", frozenset(["lever"]))
    monkeypatch.setattr(dispatch, "ADAPTERS", {"lever": Sink()})
    monkeypatch.setattr(dispatch, "validated", lambda i, v: True)
    with db.db() as c:
        s = Settings(
            mode="dry" if kind == "dry" else "automatic",
            daily_limit=1,
            fill=["lever"],
            embeddings=False,
        )
        c.execute("UPDATE settings SET body=?", (s.model_dump_json(),))
        i = db.upsert(c, job)
        db.transition(c, i, "Approved")
        c.execute("UPDATE jobs SET version='local'")
        if kind == "limit":
            db.event(c, i, "Submitted", "Daily cap fixture")
    assert dispatch.dispatch(i, lambda: kind == "stop") == (kind == "success")
    assert len(calls) == int(kind in ("success", "ambiguous"))
    if calls:
        assert not dispatch.dispatch(i, lambda: False)
        with db.db() as c:
            assert db.row(c, i)["status"] == (
                "Submitted" if kind == "success" else "Submission unverified"
            )
        assert calls == [1]
