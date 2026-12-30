"""Bounded native controls only. Live submission registry deliberately empty."""

import json
import re
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error as BrowserError
from playwright.sync_api import sync_playwright

from .core import Job
from .db import config, db, event, expire, log, row, transition
from .documents import validated
from .matching import assess
from .profile import answers, load

HOSTS = {
    "boards.greenhouse.io": "greenhouse",
    "job-boards.greenhouse.io": "greenhouse",
    "boards.eu.greenhouse.io": "greenhouse",
    "job-boards.eu.greenhouse.io": "greenhouse",
    "jobs.lever.co": "lever",
    "jobs.eu.lever.co": "lever",
    "jobs.ashbyhq.com": "ashby",
}
# Adding a platform requires independent code review, permission evidence and tests.
VALIDATED_AUTO = frozenset()
CHALLENGE = re.compile(
    r"captcha|verify (?:you are|you're) human|one.time (?:code|password)|multi.factor|two.factor|verification code|technical assessment|coding (?:assessment|challenge)|complete (?:the |this )?assessment|automation (?:is )?(?:prohibited|not permitted)|automated (?:tools|applications) (?:are )?(?:not allowed|prohibited)|i (?:hereby |solemnly )?(?:certify|declare|agree|consent|acknowledge|attest)|legal declaration",
    re.I,
)
BASIC = {
    "first name": "first",
    "given name": "first",
    "last name": "last",
    "family name": "last",
    "name": "name",
    "full name": "name",
    "email": "email",
    "email address": "email",
    "phone": "phone",
    "phone number": "phone",
    "linkedin": "linkedin",
    "linkedin profile": "linkedin",
    "linkedin url": "linkedin",
    "github": "github",
    "github url": "github",
}
NAMES = {
    "greenhouse": {
        "first_name": "first",
        "last_name": "last",
        "email": "email",
        "phone": "phone",
    },
    "lever": {"name": "name", "email": "email", "phone": "phone"},
    "ashby": {
        "_systemfield_name": "name",
        "_systemfield_email": "email",
        "_systemfield_phone": "phone",
    },
}


def platform_for(u):
    p = urlsplit(u)
    return (
        HOSTS.get(p.hostname)
        if p.scheme == "https" and p.port in (None, 443) and not p.username
        else None
    )


def allowed_auto(s, site, m, *, active, blocked, verified, valid, challenge, today):
    return all(
        [
            s.mode == "automatic",
            not s.paused,
            not s.stopped,
            site in VALIDATED_AUTO,
            site in s.fill,
            m.get("recommendation") == "Shortlist",
            m.get("score", 0) >= s.threshold,
            m.get("geo") in ("India remote", "Worldwide"),
            active,
            not blocked,
            verified,
            valid,
            not challenge,
            today < s.daily_limit,
        ]
    )


def challenge(page):
    return bool(
        CHALLENGE.search(page.locator("body").inner_text(timeout=3500))
        or page.locator(
            'iframe[src*="captcha" i], [data-sitekey], input[autocomplete="one-time-code"],input[type=password]'
        ).count()
    )


def fill(page, site, p, bank, folder, stop=lambda: False):
    if site not in NAMES:
        raise ValueError("Unsupported adapter")
    page.set_default_timeout(3500)
    if challenge(page):
        return [], ["Personal action or challenge detected"]
    if page.locator("form:has(input:not([type=hidden]))").count() != 1:
        return [], ["Expected one application form"]
    form = page.locator("form:has(input:not([type=hidden]))")
    contact = {"name": p.name, "email": p.email, "phone": p.phone}
    if len(p.name.split()) == 2:
        contact.update(first=p.name.split()[0], last=p.name.split()[1])
    for k in ("linkedin", "github"):
        contact[k] = next(
            (
                u
                for u in p.links
                if urlsplit(u).hostname in (k + ".com", "www." + k + ".com")
            ),
            "",
        )
    done = []
    review = []
    radios = set()
    fields = form.locator("input,textarea,select")
    for n in range(fields.count()):
        if stop() or challenge(page):
            return done, review + ["Stopped • personal action required"]
        el = fields.nth(n)
        kind = el.evaluate("e=>e.type")
        if (
            kind in ("submit", "reset", "button", "hidden", "image")
            or el.is_disabled()
            or (kind != "file" and not el.is_visible())
        ):
            continue
        name = (el.get_attribute("name") or el.get_attribute("id") or "").lower()
        label = el.evaluate(
            """e=>(e.getAttribute('aria-label') || e.labels?.[0]?.innerText || e.placeholder || '').trim()"""
        )
        label = " ".join(label.strip("* :\n").split())
        if kind == "radio":
            if not name or name in radios:
                continue
            radios.add(name)
            label = el.evaluate(
                "e=>e.closest('fieldset')?.querySelector('legend')?.innerText || ''"
            ).strip("* :\n")
        key = label.lower()
        if not label:
            label = name
        if CHALLENGE.search(label) or re.search(
            "declaration|certify|consent|signature|privacy policy|terms of", label, re.I
        ):
            return done, review + ["Personal confirmation required"]
        try:
            if kind == "file":
                field = key or name
                if field in (
                    "resume",
                    "resume/cv",
                    "cv",
                    "upload resume",
                    "_systemfield_resume",
                    "resume/cv attachment",
                ):
                    path = folder / "resume.pdf"
                elif field in (
                    "cover letter",
                    "cover_letter",
                    "coverletter",
                    "upload cover letter",
                ):
                    path = folder / "letter.txt"
                else:
                    review.append(label)
                    continue
                if not path.is_file() or (
                    el.get_attribute("accept")
                    and path.suffix not in el.get_attribute("accept")
                    and (
                        ".pdf" != path.suffix
                        or "application/pdf" not in el.get_attribute("accept")
                    )
                ):
                    review.append(label)
                    continue
                el.set_input_files(str(path))
            else:
                basic = BASIC.get(key) if key else NAMES[site].get(name)
                value = contact.get(basic) if basic else bank.get(label)
                if not value or kind in (
                    "checkbox",
                    "password",
                    "date",
                    "number",
                    "range",
                    "color",
                ):
                    review.append(label or "Unlabelled field")
                    continue
                if kind == "radio":
                    if not el.evaluate("e=>!!e.closest('fieldset')"):
                        review.append(label)
                        continue
                    option = el.locator("xpath=ancestor::fieldset[1]").get_by_role(
                        "radio", name=value, exact=True
                    )
                    if option.count() != 1:
                        review.append(label)
                        continue
                    option.check()
                elif kind == "select-one":
                    el.select_option(label=value)
                elif (
                    kind in ("text", "email", "tel", "url", "textarea")
                    and not el.get_attribute("role") == "combobox"
                ):
                    if el.input_value() and el.input_value() != value:
                        review.append(label)
                        continue
                    el.fill(value)
                else:
                    review.append(label)
                    continue
            done.append(label)
        except BrowserError:
            review.append(label)
    if form.locator(":invalid,[aria-invalid=true]").count():
        review.append("Check form validation errors")
    return done, review


def confirmed(page):
    return (
        bool(
            re.search(
                r"(?:your application (?:has been |was )?(?:received|submitted successfully)|thank you for applying|application successfully submitted)",
                page.locator("body").inner_text(),
                re.I,
            )
        )
        and not page.locator("form:has(input:not([type=hidden]))").count()
    )


def supervised(i, stop):
    p = load()
    bank = answers()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        expire(c)
        s = config(c)
        r = row(c, i)
        j = Job.model_validate_json(r["body"])
        site = platform_for(j.apply)
        if s.stopped or s.paused or s.mode != "supervised" or site not in s.fill:
            raise ValueError("Supervised adapter unavailable or disabled")
        m = assess(j, p, s, bool(r["active"]), bool(r["blocked"]))
        if m["hard"]:
            raise ValueError("Blocked by matching policy")
        folder = validated(i, r["version"])
        if (
            c.execute(
                "SELECT count(DISTINCT job) FROM events WHERE status IN ('Application in progress','Submitted','Submission unverified') AND date(at,'localtime')=date('now','localtime')"
            ).fetchone()[0]
            >= s.daily_limit
        ):
            raise ValueError("Daily cap reached")
        transition(
            c, i, "Application in progress", "Supervised browser opened", browser=True
        )
    touched = False
    result = "Application failed"
    reason = "No supported form found"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=False)
            ctx = browser.new_context(accept_downloads=False, service_workers="block")
            page = ctx.new_page()
            host = urlsplit(j.apply).hostname

            def guard(route):
                req = route.request
                if (
                    req.is_navigation_request()
                    and req.frame == page.main_frame
                    and (
                        urlsplit(req.url).hostname != host
                        or platform_for(req.url) != site
                    )
                ):
                    route.abort()
                else:
                    route.continue_()

            ctx.route("**/*", guard)
            for attempt in range(2):
                try:
                    page.goto(j.apply, wait_until="domcontentloaded", timeout=25000)
                    break
                except BrowserError:
                    if attempt or stop():
                        raise
                    time.sleep(1)
            last = ""
            until = time.monotonic() + 900
            stored = {}
            review = []
            while not page.is_closed() and not stop() and time.monotonic() < until:
                page.wait_for_timeout(650)
                if platform_for(page.url) != site or challenge(page):
                    reason = "Challenge or declaration. Continue manually."
                    break
                if touched and confirmed(page):
                    result = "Submission unverified"
                    reason = "Confirmation screen detected. Check screenshot before marking submitted."
                    page.screenshot(path=str(folder / "confirmation.png"))
                    break
                token = page.evaluate(
                    """()=>[location.href,...Array.from(document.querySelectorAll('form input:not([type=hidden]),form select,form textarea')).filter(x=>x.offsetWidth||x.type==='file').map(x=>x.name||x.id)].join('|')"""
                )
                if token == last or "|" not in token:
                    continue
                if stop():
                    break
                last = token
                touched = True
                done, review = fill(page, site, p, bank, folder, stop)
                stored.update({k: bank[k] for k in done if k in bank})
                with db() as c:
                    c.execute(
                        "UPDATE jobs SET answers=? WHERE id=?", (json.dumps(stored), i)
                    )
                    event(
                        c,
                        i,
                        "Application in progress",
                        f"Filled {len(done)} fields. Check {len(review)} unresolved fields. Review and advance or submit personally in Edge.",
                    )
                if review:
                    break
            if touched and not stop() and not page.is_closed() and review:
                while not stop() and not page.is_closed() and time.monotonic() < until:
                    page.wait_for_timeout(700)
                    if confirmed(page):
                        page.screenshot(path=str(folder / "confirmation.png"))
                        reason = "Confirmation screen captured. Verify receipt."
                        break
            browser.close()
    except Exception as e:
        reason = "Browser ended • " + type(e).__name__
    finally:
        if touched:
            result = "Submission unverified"
            reason = "Check employer receipt before any retry. " + (
                "" if reason == "No supported form found" else reason
            )
        with db() as c:
            transition(c, i, result, reason)
        log("browser", f"Job {i} • {result}")
