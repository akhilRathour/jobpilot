import json
import re
import sqlite3
from contextlib import contextmanager

from .core import DATA, ROOT, STATUS, Job, Settings, canonical, now


@contextmanager
def db():
    DATA.mkdir(exist_ok=True, parents=True)
    c = sqlite3.connect(DATA / "pilot.sqlite", timeout=20, isolation_level="IMMEDIATE")
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        with c:
            yield c
    finally:
        c.close()


def init():
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        if c.execute("PRAGMA user_version").fetchone()[0] < 1:
            c.executescript((ROOT / "pilot/001.sql").read_text())
        c.execute(
            "INSERT OR IGNORE INTO settings VALUES(1,?)",
            (Settings().model_dump_json(),),
        )
        for r in c.execute(
            "SELECT id FROM jobs WHERE status='Application in progress'"
        ).fetchall():
            transition(
                c,
                r[0],
                "Submission unverified",
                "Interrupted browser session. Verify with employer before any further action.",
            )
        c.execute("UPDATE runtime SET value='' WHERE key='busy'")


def config(c=None):
    if c is None:
        with db() as cx:
            return config(cx)
    return Settings.model_validate_json(
        c.execute("SELECT body FROM settings").fetchone()[0]
    )


def log(category, message):
    with db() as c:
        c.execute(
            "INSERT INTO logs(at,category,message) VALUES(?,?,?)",
            (now(), category, message[:400]),
        )


def event(c, i, status, detail=""):
    c.execute(
        "INSERT INTO events(job,at,status,detail) VALUES(?,?,?,?)",
        (i, now(), status, detail),
    )


def row(c, i):
    r = c.execute("SELECT * FROM jobs WHERE id=?", (i,)).fetchone()
    if not r:
        raise ValueError("Unknown job")
    return r


def transition(c, i, status, detail="", *, browser=False):
    if not c.in_transaction:
        c.execute("BEGIN IMMEDIATE")
    r = row(c, i)
    if status not in STATUS:
        raise ValueError("Unknown status")
    if status == r["status"]:
        return
    if r["blocked"] and status in STATUS[:7] + ["Application failed"]:
        raise ValueError("Submission lock applies")
    if (
        status in ("Approved", "Application in progress")
        and c.execute(
            "SELECT 1 FROM jobs WHERE id<>? AND fingerprint=? AND (blocked=1 OR status='Application in progress')",
            (i, r["fingerprint"]),
        ).fetchone()
    ):
        raise ValueError("Potential duplicate already processed. Verify other listing.")
    if status == "Application in progress" and (
        not browser or r["status"] != "Approved" or not r["active"] or not r["version"]
    ):
        raise ValueError("Check approval, availability and documents")
    if status == "Submitted" and not detail.strip():
        raise ValueError("Enter employer confirmation evidence")
    if status == "Approved" and (
        not r["active"] or json.loads(r["analysis"]).get("recommendation") == "Skip"
    ):
        raise ValueError("Ineligible or unavailable")
    lock = status in STATUS[7:] and status != "Application failed"
    c.execute(
        """UPDATE jobs SET status=?,blocked=max(blocked,?),submitted=coalesce(submitted,?),confirmation=CASE WHEN ? THEN ? ELSE confirmation END,failure=? WHERE id=?""",
        (
            status,
            int(lock),
            now() if status == "Submitted" else None,
            status == "Submitted",
            detail,
            detail if status == "Application failed" else "",
            i,
        ),
    )
    event(c, i, status, detail)


def upsert(c, j: Job, stamp=None):
    if not c.in_transaction:
        c.execute("BEGIN IMMEDIATE")
    t = stamp or now()
    key = canonical(j.apply)
    fp = "|".join(
        re.sub(r"\W+", "", x.casefold()) for x in [j.company, j.title, j.location]
    )
    r = c.execute(
        "SELECT jobs.* FROM jobs JOIN origins ON origins.job=jobs.id WHERE origins.source=? AND origins.external=?",
        (j.source, j.external),
    ).fetchone()
    r = r or c.execute("SELECT * FROM jobs WHERE canonical=?", (key,)).fetchone()
    if not r:
        for candidate in c.execute("SELECT * FROM jobs WHERE fingerprint=?", (fp,)):
            old = Job.model_validate_json(candidate["body"])
            if (
                len(j.description) > 50
                and re.sub(r"\s+", "", old.description).casefold()
                == re.sub(r"\s+", "", j.description).casefold()
            ):
                r = candidate
                break
    if not r:
        i = c.execute(
            "INSERT INTO jobs(canonical,fingerprint,body,discovered,seen) VALUES(?,?,?,?,?)",
            (key, fp, j.model_dump_json(), t, t),
        ).lastrowid
        event(c, i, "Discovered", j.source)
    else:
        i = r["id"]
        if (
            j.source == json.loads(r["body"])["source"]
            and j.model_dump_json() != r["body"]
            and not r["blocked"]
            and r["status"] != "Application in progress"
        ):
            c.execute(
                "UPDATE jobs SET body=?,analysis='{}',version='',canonical=?,fingerprint=? WHERE id=?",
                (j.model_dump_json(), key, fp, i),
            )
            if r["status"] in ("Approved", "Resume generated"):
                transition(c, i, "Awaiting review", "Posting changed")
        c.execute("UPDATE jobs SET seen=?,active=1 WHERE id=?", (t, i))
    c.execute(
        "INSERT INTO origins VALUES(?,?,?,?,?,1) ON CONFLICT(source,external) DO UPDATE SET seen=excluded.seen,active=1,original=excluded.original",
        (j.source, j.external, i, j.original, t),
    )
    return i


def expire(c):
    c.execute(
        """UPDATE jobs SET active=0 WHERE (json_extract(body,'$.deadline')!='' AND julianday(json_extract(body,'$.deadline'))<julianday('now')) OR NOT EXISTS(SELECT 1 FROM origins WHERE job=jobs.id AND active=1)"""
    )
    for r in c.execute(
        "SELECT id FROM jobs WHERE active=0 AND status='Approved'"
    ).fetchall():
        transition(c, r[0], "Awaiting review", "Listing expired")
