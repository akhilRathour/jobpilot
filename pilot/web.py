import csv
import io
import json
import secrets
import threading
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import browser, documents, mail
from . import workflow as flow
from .core import DATA, ROOT, STATUS, Job, Settings, hardware, save
from .db import config, db, event, init, log, row, transition, upsert
from .profile import answers, load

TOKEN = secrets.token_urlsafe(32)
ORIGIN = "http://127.0.0.1:8765"


@asynccontextmanager
async def lifespan(app):
    init()
    flow.shutdown.clear()
    (DATA / "session.key").write_text(TOKEN)
    threading.Thread(target=flow.scheduler, daemon=True).start()
    yield
    flow.shutdown.set()
    flow.cancel.set()
    if flow.gate.acquire(timeout=6):
        flow.gate.release()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def secure(request: Request, call_next):
    if (
        request.headers.get("host") != "127.0.0.1:8765"
        or request.headers.get("origin", ORIGIN) != ORIGIN
    ):
        return Response(status_code=403)
    if request.url.path.startswith("/api/") and not secrets.compare_digest(
        request.headers.get("x-pilot", "").encode(), TOKEN.encode()
    ):
        return Response(status_code=401)
    if request.method == "POST" and (
        "application/json" not in request.headers.get("content-type", "")
        or int(request.headers.get("content-length", "0")) > 300000
    ):
        return Response(status_code=413)
    res = await call_next(request)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; connect-src 'self'",
        }
    )
    return res


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse(
        {"detail": str(exc)[:160] if type(exc) == ValueError else "Check your input"},
        400,
    )


@app.exception_handler(RequestValidationError)
async def bad(request, exc):
    return JSONResponse(
        {"detail": "Invalid fields. Check URLs, numeric ranges and required fields."},
        422,
    )


@app.get("/api/pulse")
def pulse():
    return {
        "busy": flow.state("busy"),
        "last": flow.state("last"),
        "retry": flow.state("retry"),
    }


def listing(r):
    j = json.loads(r["body"])
    m = json.loads(r["analysis"])
    return {
        **{
            k: r[k]
            for k in [
                "id",
                "discovered",
                "status",
                "active",
                "followup",
                "interview",
                "submitted",
                "blocked",
                "version",
            ]
        },
        **{
            k: j[k]
            for k in [
                "title",
                "company",
                "source",
                "location",
                "original",
                "posted",
                "employment",
            ]
        },
        **{
            k: m.get(k)
            for k in [
                "score",
                "geo",
                "eligible",
                "recommendation",
                "missing",
                "matching",
                "gaps",
            ]
        },
    }


@app.get("/api/state")
def dashboard():
    with db() as c:
        s = config(c)
        jobs = [
            listing(r)
            for r in c.execute(
                "SELECT * FROM jobs ORDER BY active DESC,json_extract(analysis,'$.score') DESC,id DESC"
            )
        ]
        history = [
            tuple(r) for r in c.execute("SELECT DISTINCT job,status FROM events")
        ]
        health = [dict(r) for r in c.execute("SELECT * FROM health ORDER BY source")]
        logs = [
            dict(r) for r in c.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 140")
        ]
        inbox = [
            dict(r)
            for r in c.execute(
                "SELECT * FROM mail ORDER BY review DESC,at DESC LIMIT 100"
            )
        ]
        lat = [
            r[0]
            for r in c.execute(
                "SELECT json_extract(analysis,'$.advice.ms') FROM jobs WHERE json_extract(analysis,'$.advice.ms') IS NOT NULL"
            )
        ]
    p = load()
    return dict(
        jobs=jobs,
        settings=s,
        health=health,
        logs=logs,
        inbox=inbox,
        history=history,
        statuses=STATUS,
        profile=dict(
            first=p.name.split()[0] if p.name else "",
            checked=p.checked,
            skills=p.skills,
            projects=[x.name for x in p.projects],
        ),
        answers=answers(),
        latency=lat,
        auto=list(browser.VALIDATED_AUTO),
        today=date.today().isoformat(),
        **pulse(),
    )


@app.get("/api/hardware")
def info():
    return hardware()


@app.get("/api/jobs/{i}")
def detail(i: int):
    with db() as c:
        r = dict(row(c, i))
        for k in ("body", "analysis", "answers"):
            r[k] = json.loads(r[k])
        r["events"] = [
            dict(x)
            for x in c.execute(
                "SELECT * FROM events WHERE job=? ORDER BY id DESC", (i,)
            )
        ]
        r["origins"] = [
            dict(x) for x in c.execute("SELECT * FROM origins WHERE job=?", (i,))
        ]
        r["adapter"] = browser.platform_for(r["body"]["apply"])
        r["versions"] = [
            a["detail"]
            for a in r["events"]
            if a["status"] == "Resume generated" and len(a["detail"]) == 32
        ]
        r["files"] = {
            v: [
                name
                for name in (
                    "resume.pdf",
                    "resume.tex",
                    "resume.txt",
                    "letter.txt",
                    "changes.json",
                    "confirmation.png",
                )
                if (documents.base(i, v) / name).is_file()
            ]
            for v in r["versions"]
        }
        return r


@app.get("/api/file/{i}/{v}/{name}")
def document(i: int, v: str, name: str):
    if name not in (
        "resume.pdf",
        "resume.tex",
        "resume.txt",
        "letter.txt",
        "changes.json",
        "confirmation.png",
    ):
        raise HTTPException(404)
    if v not in detail(i)["versions"]:
        raise HTTPException(404)
    f = documents.base(i, v) / name
    if not f.is_file() or not f.resolve().is_relative_to(DATA):
        raise HTTPException(404)
    return FileResponse(f, filename=name)


@app.post("/api/settings")
def settings(s: Settings):
    with db() as c:
        old = config(c)
        if old.stopped != s.stopped or old.paused != s.paused:
            raise ValueError("Use the run controls")
        c.execute("UPDATE settings SET body=?", (s.model_dump_json(),))
    log("policy", "Settings saved • " + s.mode)
    return {"ok": True}


@app.post("/api/control/{action}")
def control(action: str):
    if action not in ("pause", "resume", "stop", "cancel"):
        raise ValueError("Invalid control")
    if action != "resume":
        flow.cancel.set()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        s = config(c)
        if action == "stop":
            s.stopped = True
        if action == "pause":
            s.paused = True
        if action == "resume":
            s.stopped = s.paused = False
        c.execute("UPDATE settings SET body=?", (s.model_dump_json(),))
    log("control", action)
    return {"ok": True}


@app.post("/api/run/{kind}/{i}")
def run(kind: str, i: int, body: dict):
    if kind == "browser":
        if body.get("consent") is not True:
            raise ValueError("Confirm employer permission and personal data upload")
        with db() as c:
            r = row(c, i)
            s = config(c)
            if (
                r["status"] != "Approved"
                or not r["version"]
                or s.mode != "supervised"
                or browser.platform_for(json.loads(r["body"])["apply"]) not in s.fill
            ):
                raise ValueError(
                    "Approve, prepare documents and enable a supported supervised adapter"
                )
    flow.submit(kind, i)
    return {"ok": True}


@app.post("/api/import")
def manual(j: Job):
    j.source = "manual"
    j.external = j.original
    with db() as c:
        i = upsert(c, j)
    if not flow.gate.locked() and not config().paused and not config().stopped:
        flow.submit("match")
    return {"id": i}


@app.post("/api/jobs/{i}")
def edit(i: int, b: dict):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        r = row(c, i)
        if r["status"] == "Application in progress":
            raise ValueError("Close the browser first")
        if "status" in b:
            if b["status"] in ("Resume generated", "Application in progress"):
                raise ValueError("Use preparation or browser actions")
            transition(c, i, b["status"], str(b.get("detail", ""))[:1000])
        for k in ("notes", "followup", "interview"):
            if k in b:
                v = str(b[k])[:4000]
                if k != "notes" and v:
                    date.fromisoformat(v)
                c.execute(f"UPDATE jobs SET {k}=? WHERE id=?", (v, i))
        if any(x in b for x in ("notes", "interview", "followup")):
            event(c, i, "Updated", "Notes or dates saved")
    return {"ok": True}


@app.post("/api/answers")
def bank(b: dict[str, str]):
    if any(not k.strip() or not v.strip() or len(v) > 1000 for k, v in b.items()):
        raise ValueError("Empty or long answer")
    save(DATA / "answers.json", b)
    log("policy", "Screening answers updated")
    return {"ok": True}


@app.post("/api/associate")
def associate(b: dict):
    mail.associate(b["uid"], int(b["job"]))
    return {"ok": True}


@app.get("/api/export/{fmt}")
def export(fmt: str):
    with db() as c:
        items = [
            {
                **listing(r),
                "application_url": json.loads(r["body"])["apply"],
                "notes": r["notes"],
            }
            for r in c.execute("SELECT * FROM jobs")
        ]
    if fmt == "json":
        return items
    if fmt != "csv":
        raise HTTPException(404)
    buf = io.StringIO()
    if items:
        w = csv.writer(buf)
        w.writerow(items[0])
        for item in items:
            w.writerow(
                [
                    ("'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v)
                    for v in map(str, item.values())
                ]
            )
    return Response(buf.getvalue(), media_type="text/csv")


app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="dashboard")
