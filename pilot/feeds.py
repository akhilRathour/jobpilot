"""Only public GET endpoints. An interrupted snapshot cannot retire jobs."""

import html
import re
import time
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from .core import Job, now
from .db import config, db, expire, log, upsert


def plain(s):
    return re.sub(
        r"[ \t]+",
        " ",
        BeautifulSoup(html.unescape(s or ""), "html.parser").get_text("\n", strip=True),
    )[:95000]


def date(v):
    if not v:
        return ""
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(
            v / 1000 if v > 10**11 else v, timezone.utc
        ).isoformat()
    return str(v)


def pay(a, b):
    return " – ".join(str(x) for x in (a, b) if x)


def normalize(source, d):
    kind, _, board = source.partition("/")
    j = {
        "source": source,
        "company": board,
        "title": d.get("title", ""),
        "external": str(d.get("id", "")),
        "location": d.get("location") or "",
    }
    if kind == "greenhouse":
        j.update(
            company=d.get("company_name") or board,
            original=d["absolute_url"],
            location=j["location"].get("name", "")
            if isinstance(j["location"], dict)
            else "",
            description=plain(d.get("content")),
            posted=date(d.get("first_published")),
            deadline=date(d.get("application_deadline")),
        )
    elif kind == "ashby":
        if not d.get("isListed", False):
            return
        j.update(
            original=d["jobUrl"],
            apply=d["applyUrl"],
            description=d.get("descriptionPlain") or plain(d.get("descriptionHtml")),
            workplace=d.get("workplaceType") or ("Remote" if d.get("isRemote") else ""),
            employment=d.get("employmentType") or "",
            posted=date(d.get("publishedAt")),
            salary=(d.get("compensation") or {}).get(
                "scrapeableCompensationSalarySummary"
            )
            or "",
        )
    elif kind == "lever":
        cat = d["categories"]
        p = d.get("salaryRange") or {}
        j.update(
            original=d["hostedUrl"],
            apply=d["applyUrl"],
            title=d["text"],
            description="\n".join(
                [
                    d.get("descriptionPlain") or "",
                    *[
                        x["text"] + "\n" + plain(x["content"])
                        for x in d.get("lists", [])
                    ],
                    d.get("additionalPlain") or "",
                ]
            ),
            location=cat.get("location") or "",
            workplace=d.get("workplaceType") or "",
            employment=cat.get("commitment") or "",
            posted=date(d.get("createdAt")),
            salary=pay(p.get("min"), p.get("max")) + " " + str(p.get("interval", "")),
            currency=p.get("currency") or "",
        )
    elif kind == "himalayas":
        countries = d.get("locationRestrictions") or []
        j.update(
            company=d["companyName"],
            original=d["guid"],
            apply=d["applicationLink"],
            description=plain(d["description"]),
            location=", ".join(countries) or "Worldwide",
            countries=countries,
            zones=d.get("timezoneRestrictions") or [],
            workplace="Remote",
            employment=str(d.get("employmentType") or ""),
            posted=date(d.get("pubDate")),
            deadline=date(d.get("expiryDate")),
            salary=pay(d.get("minSalary"), d.get("maxSalary"))
            + " "
            + str(d.get("salaryPeriod") or ""),
            currency=d.get("currency") or "",
        )
    elif kind == "remotive":
        j.update(
            company=d["company_name"],
            original=d["url"],
            description=plain(d["description"]),
            location=d.get("candidate_required_location") or "",
            workplace="Remote",
            employment=d.get("job_type") or "",
            posted=date(d.get("publication_date")),
            salary=d.get("salary") or "",
        )
    elif kind == "remoteok":
        if "legal" in d:
            return
        j.update(
            title=d["position"],
            company=d["company"],
            original=d["url"],
            apply=d.get("apply_url") or d["url"],
            description=plain(d.get("description")),
            workplace="Remote",
            posted=date(d.get("date")),
            salary=pay(d.get("salary_min"), d.get("salary_max")),
        )
    elif kind == "arbeitnow":
        j.update(
            company=d["company_name"],
            original=d["url"],
            external=d["slug"],
            description=plain(d["description"]),
            workplace="Remote" if d["remote"] else "",
            posted=date(d.get("created_at")),
            employment=", ".join(d.get("job_types") or []),
        )
    else:
        raise ValueError("Unsupported source")
    return Job(**j)


def fetch(client, endpoint, params, source):
    for n in range(3):
        try:
            r = client.get(endpoint, params=params)
            if r.status_code == 429:
                raise RuntimeError("Rate limited")
            r.raise_for_status()
            if len(r.content) > 45_000_000:
                raise ValueError("Response too large")
            return r.json()
        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            if (
                n == 2
                or source == "remotive"
                or (hasattr(e, "response") and e.response.status_code < 500)
            ):
                raise
            log("retry", f"{source} • retry {n + 1} after {type(e).__name__}")
            time.sleep(2 ** (n + 1))


def collect(client, source, s, stop):
    k, _, b = source.partition("/")
    if k == "greenhouse":
        a = fetch(
            client,
            f"https://boards-api.greenhouse.io/v1/boards/{b}/jobs",
            {"content": "true"},
            source,
        )
        return a["jobs"], len(a["jobs"]) == a.get("meta", {}).get("total")
    if k == "ashby":
        return fetch(
            client,
            f"https://api.ashbyhq.com/posting-api/job-board/{b}",
            {"includeCompensation": "true"},
            source,
        )["jobs"], True
    if k == "remoteok":
        return fetch(client, "https://remoteok.com/api", {}, source), False
    if k == "remotive":
        return fetch(
            client,
            "https://remotive.com/api/remote-jobs",
            {"category": "software-dev"},
            source,
        )["jobs"], False
    rows = []
    for q in s.keywords if k == "himalayas" else [""]:
        for page in range(1, s.pages + 1):
            if stop():
                raise InterruptedError
            if rows:
                time.sleep(1.2)
            if k == "lever":
                a = fetch(
                    client,
                    f"https://api.lever.co/v0/postings/{b}",
                    {"mode": "json", "skip": 100 * (page - 1), "limit": 100},
                    source,
                )
                rows.extend(a)
                if len(a) < 100:
                    return rows, True
            elif k == "arbeitnow":
                a = fetch(
                    client,
                    "https://www.arbeitnow.com/api/job-board-api",
                    {"page": page},
                    source,
                )
                rows.extend(a["data"])
                if not a.get("links", {}).get("next"):
                    break
            elif k == "himalayas":
                a = fetch(
                    client,
                    "https://himalayas.app/jobs/api/search",
                    {"country": "IN", "q": q, "page": page},
                    source,
                )
                rows.extend(a["jobs"])
                if len(a["jobs"]) < 20:
                    break
    return rows, False


def store(source, items, complete):
    jobs = []
    bad = 0
    for d in items:
        try:
            j = normalize(source, d)
            if j:
                jobs.append(j)
        except (ValueError, TypeError, KeyError, AttributeError):
            bad += 1
    if bad and not jobs:
        raise ValueError("Invalid feed")
    stamp = now()
    with db() as c:
        ids = {upsert(c, j, stamp) for j in jobs}
        if complete and jobs and not bad:
            c.execute(
                "UPDATE origins SET active=0 WHERE source=? AND seen<>?",
                (source, stamp),
            )
        expire(c)
    if bad:
        log("discovery", f"{source} • skipped {bad} invalid records")
    return len(ids)


def discover(stop=lambda: False):
    s = config()
    sources = [f"{k}/{b}" for k, boards in s.boards.items() for b in boards] + s.feeds
    with httpx.Client(
        timeout=22,
        trust_env=False,
        headers={"User-Agent": "AIJobPilot/1.0 personal job search"},
    ) as client:
        for src in sources:
            if stop():
                return
            with db() as c:
                old = c.execute(
                    "SELECT * FROM health WHERE source=?", (src,)
                ).fetchone()
                if old and old["next_run"] > time.time():
                    continue
            err = ""
            n = 0
            try:
                items, complete = collect(client, src, s, stop)
                if stop():
                    return
                n = store(src, items, complete)
            except InterruptedError:
                return
            except Exception as e:
                err = type(e).__name__ + (
                    f" HTTP {e.response.status_code}"
                    if hasattr(e, "response")
                    else " 429"
                    if str(e) == "Rate limited"
                    else ""
                )
            delay = (
                21600
                if src == "remotive"
                else 3600
                if src in ("remoteok", "arbeitnow", "himalayas") or err
                else 900
            )
            with db() as c:
                c.execute(
                    "INSERT OR REPLACE INTO health VALUES(?,?,?,?,?,?)",
                    (
                        src,
                        now(),
                        (old["success"] if old else None) if err else now(),
                        n,
                        err,
                        time.time() + delay,
                    ),
                )
            log("discovery", f"{src} • {err or str(n) + ' records'}")
            time.sleep(1)
