import json
import threading
import time

from . import ai, browser, documents, feeds, mail, matching
from .core import Job
from .db import config, db, log, row
from .profile import load

gate = threading.Lock()
cancel = threading.Event()
shutdown = threading.Event()


def halted():
    if shutdown.is_set() or cancel.is_set():
        return True
    s = config()
    return s.paused or s.stopped


def state(k, v=None):
    with db() as c:
        if v is not None:
            c.execute("INSERT OR REPLACE INTO runtime VALUES(?,?)", (k, v))
        r = c.execute("SELECT value FROM runtime WHERE key=?", (k,)).fetchone()
        return r[0] if r else ""


def explain(i):
    with db() as c:
        r = row(c, i)
    guidance = ai.advise(
        Job.model_validate_json(r["body"]), load(), config(), json.loads(r["analysis"])
    )
    if guidance:
        with db() as c:
            c.execute(
                "UPDATE jobs SET analysis=json_set(analysis,'$.advice',json(?)) WHERE id=? AND body=?",
                (json.dumps(guidance), i, r["body"]),
            )
        log("inference", f"Job {i} • {guidance['ms']} ms")
    else:
        log("inference", f"Job {i} • local model unavailable or no supported evidence")


def cycle():
    feeds.discover(halted)
    if halted():
        return
    matching.rematch(halted)
    s = config()
    with db() as c:
        ids = [
            r[0]
            for r in c.execute(
                "SELECT id FROM jobs WHERE status='Approved' AND version='' AND active=1 AND blocked=0 ORDER BY id LIMIT ?",
                (s.daily_limit,),
            )
        ]
    for i in ids:
        if halted():
            return
        try:
            documents.generate(i)
        except Exception as e:
            log("documents", f"Job {i} • {type(e).__name__}")
    if s.runtime != "off":
        with db() as c:
            picks = [
                r[0]
                for r in c.execute(
                    "SELECT id FROM jobs WHERE active=1 AND blocked=0 AND json_extract(analysis,'$.recommendation')='Shortlist' AND json_extract(analysis,'$.advice') IS NULL ORDER BY json_extract(analysis,'$.score') DESC LIMIT 3"
                )
            ]
        for i in picks:
            if halted():
                return
            explain(i)
    for name in s.mail:
        if halted():
            return
        try:
            mail.sync(name, halted)
        except Exception as e:
            log("mail", name + " • " + type(e).__name__)
    if s.mode == "automatic":
        from .dispatch import ADAPTERS, dispatch

        if not ADAPTERS:
            log("policy", "No approved automatic submission adapters. Review manually.")
        else:
            with db() as c:
                pending = [
                    x[0]
                    for x in c.execute(
                        "SELECT id FROM jobs WHERE status='Approved' AND active=1 AND blocked=0"
                    )
                ]
            for i in pending:
                if halted():
                    return
                dispatch(i, halted)
    if not halted():
        state("last", str(time.time()))


def submit(kind, i=0):
    actions = {
        "discover": cycle,
        "match": lambda: matching.rematch(halted),
        "prepare": lambda: documents.generate(i),
        "explain": lambda: explain(i),
        "browser": lambda: browser.supervised(i, halted),
    }
    if kind not in actions:
        raise ValueError("Unknown action")
    if not gate.acquire(blocking=False):
        raise ValueError("Another task is running")
    cancel.clear()
    if halted():
        gate.release()
        raise ValueError("Resume operation first")
    state("busy", kind)

    def worker():
        try:
            log(kind, "Started" + (f" • job {i}" if i else ""))
            if not halted():
                actions[kind]()
            log(kind, "Stopped" if halted() else "Finished")
        except Exception as e:
            log(kind, "Failed • " + type(e).__name__ + (f" • job {i}" if i else ""))
            if kind == "discover":
                state("retry", str(time.time() + 600))
        finally:
            state("busy", "")
            gate.release()

    threading.Thread(target=worker, daemon=True).start()


def scheduler():
    while not shutdown.wait(5):
        try:
            if gate.locked() or halted():
                continue
            s = config()
            if time.time() >= max(
                float(state("last") or 0) + 3600 * s.interval,
                float(state("retry") or 0),
            ):
                submit("discover")
        except Exception as e:
            log("scheduler", type(e).__name__)
            shutdown.wait(60)
