"""Policy boundary for future employer-authorized adapters. No live senders ship."""

from dataclasses import dataclass
from typing import Protocol

from .browser import allowed_auto, platform_for
from .core import Job
from .db import config, db, expire, log, row, transition
from .documents import validated
from .matching import assess
from .profile import load


@dataclass(frozen=True)
class Preflight:
    answers_verified: bool
    challenge_or_declaration: bool
    evidence: str


class AuthorizedAdapter(Protocol):
    def inspect(self, job: Job, folder) -> Preflight: ...
    def send_once(self, stop) -> str | None:
        """Recheck stop and challenges immediately before send. Return a verified receipt or None."""
        ...


ADAPTERS: dict[str, AuthorizedAdapter] = {}


def dispatch(i, stop):
    with db() as c:
        s = config(c)
        r = row(c, i)
        job = Job.model_validate_json(r["body"])
        site = platform_for(job.apply)
        if (
            s.mode != "automatic"
            or site not in ADAPTERS
            or site not in s.fill
            or r["status"] != "Approved"
            or stop()
        ):
            return False
        if not r["version"] or not r["active"] or r["blocked"]:
            return False
    folder = validated(i, r["version"])
    adapter = ADAPTERS[site]
    result = adapter.inspect(job, folder)
    if not result.evidence or stop():
        return False
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        expire(c)
        current = row(c, i)
        s = config(c)
        if (
            current["body"] != r["body"]
            or current["version"] != r["version"]
            or current["status"] != "Approved"
        ):
            return False
        match = assess(job, load(), s)
        attempts = c.execute(
            "SELECT count(DISTINCT job) FROM events WHERE status IN ('Application in progress','Submitted','Submission unverified') AND date(at,'localtime')=date('now','localtime')"
        ).fetchone()[0]
        if (
            not allowed_auto(
                s,
                site,
                match,
                active=current["active"],
                blocked=current["blocked"],
                verified=result.answers_verified,
                valid=bool(validated(i, r["version"])),
                challenge=result.challenge_or_declaration,
                today=attempts,
            )
            or stop()
        ):
            return False
        transition(c, i, "Application in progress", result.evidence, browser=True)
    receipt = None
    try:
        if not stop():
            receipt = adapter.send_once(stop)
    except Exception as e:
        log("browser", "Delivery uncertain • " + type(e).__name__)
    with db() as c:
        transition(
            c,
            i,
            "Submitted" if receipt else "Submission unverified",
            receipt or "No verified receipt. Never retry automatically.",
        )
    return bool(receipt)
