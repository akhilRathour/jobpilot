"""Explicit OAuth, read only. Messages are data and never enter prompts."""

import base64
import json
import os
import re
from email import policy
from email.parser import BytesParser

import httpx

from .core import DATA, now
from .db import db, event, log, row

RULES = [
    (
        "Rejected",
        r"regret to inform|not (?:be )?(?:moving|proceeding|selected)|other candidates|unsuccessful|decided not to",
    ),
    ("Offer received", r"offer letter|pleased to offer|offer of employment|job offer"),
    ("Interview rescheduling", r"reschedul|change.*interview time"),
    ("Assessment received", r"assessment|coding test|take.home challenge"),
    ("Interview scheduled", r"interview|schedule a call"),
    (
        "Application confirmation",
        r"application (?:has been |was )?(?:received|submitted)|thank you for (?:applying|your application)|received your application",
    ),
    ("Follow-up requested", r"follow.up|following up|please (?:provide|share|send)"),
    (
        "Recruiter responded",
        r"recruiter|your application|your candidacy|your profile|hiring team",
    ),
]
DATES = r"\b(?:20\d\d[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}(?:,? 20\d\d)?|\d{1,2}:\d\d\s*(?:AM|PM)?(?:\s*(?:IST|UTC|GMT|PST|ET))?)\b"


def ingest(uid, thread, subject, body):
    text = (subject + "\n" + body)[:16000]
    kind = next((k for k, r in RULES if re.search(r, text, re.I)), "")
    if not kind:
        return
    dates = re.findall(DATES, text, re.I)
    draft = {
        "Rejected": "Thank you for letting me know. I would appreciate any feedback you can share.",
        "Offer received": "Thank you for sending the offer. I’ll review the terms and follow up with any questions.",
        "Interview scheduled": "Thank you for the invitation. I’ll check the proposed time and confirm my availability.",
        "Application confirmation": "I’m following up on my application. Could you share an update on the next steps?",
    }.get(
        kind,
        "Thank you for the update. Could you confirm the next steps and any deadlines?",
    )
    with db() as c:
        candidates = set()
        if thread:
            candidates.update(
                x[0]
                for x in c.execute(
                    "SELECT job FROM mail WHERE thread=? AND job IS NOT NULL AND review=0",
                    (thread,),
                )
            )
        for r in c.execute(
            "SELECT id,body FROM jobs WHERE blocked=1 OR status='Application in progress'"
        ):
            j = json.loads(r["body"])
            if (
                len(j["company"]) >= 3
                and j["company"].casefold() in text.casefold()
                and (
                    j["title"].casefold() in text.casefold()
                    or (len(j["external"]) >= 5 and j["external"] in text)
                )
            ):
                candidates.add(r["id"])
        job = next(iter(candidates)) if len(candidates) == 1 else None
        c.execute(
            "INSERT OR IGNORE INTO mail VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                uid,
                thread,
                now(),
                subject[:300],
                kind,
                json.dumps(dates[:8]),
                draft,
                job,
                1,
                body[:650],
            ),
        )
    return kind


def associate(uid, i):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row(c, i)
        r = c.execute("SELECT * FROM mail WHERE uid=? AND review=1", (uid,)).fetchone()
        if not r:
            raise ValueError("Message already reviewed or missing")
        c.execute("UPDATE mail SET job=?,review=0 WHERE uid=?", (i, uid))
        event(c, i, "Communication", r["kind"] + " • " + r["subject"])


def vault(name, value=None):
    import keyring
    from cryptography.fernet import Fernet

    if os.name != "nt" or "Windows" not in type(keyring.get_keyring()).__module__:
        raise RuntimeError("Windows Credential Manager required")
    key = keyring.get_password("AIJobPilot", name)
    f = DATA / (name + ".enc")
    if value is None:
        if not key or not f.exists():
            raise RuntimeError("Connect email first")
        return json.loads(Fernet(key.encode()).decrypt(f.read_bytes()))
    if not key:
        key = Fernet.generate_key().decode()
        keyring.set_password("AIJobPilot", name, key)
    DATA.mkdir(exist_ok=True)
    tmp = f.with_suffix(".new")
    tmp.write_bytes(Fernet(key.encode()).encrypt(json.dumps(value).encode()))
    tmp.replace(f)


def token(provider, setup=None):
    if provider == "gmail":
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow

        if setup:
            flow = InstalledAppFlow.from_client_secrets_file(
                setup, ["https://www.googleapis.com/auth/gmail.readonly"]
            )
            cred = flow.run_local_server(
                host="127.0.0.1", port=0, access_type="offline", prompt="consent"
            )
        else:
            cred = Credentials.from_authorized_user_info(vault(provider))
            cred.refresh(Request())
        vault(provider, json.loads(cred.to_json()))
        return cred.token
    if provider != "outlook":
        raise ValueError("Unsupported mailbox")
    import msal

    data = {"client": setup} if setup else vault(provider)
    cache = msal.SerializableTokenCache()
    if data.get("cache"):
        cache.deserialize(data["cache"])
    app = msal.PublicClientApplication(
        data["client"],
        authority="https://login.microsoftonline.com/common",
        token_cache=cache,
    )
    if setup:
        flow = app.initiate_device_flow(scopes=["Mail.Read"])
        print(flow["message"])
        result = app.acquire_token_by_device_flow(flow)
    else:
        result = app.acquire_token_silent(["Mail.Read"], account=app.get_accounts()[0])
    if not result or "access_token" not in result:
        raise RuntimeError("Reconnect Outlook")
    vault(provider, dict(client=data["client"], cache=cache.serialize()))
    return result["access_token"]


def sync(provider, stop=lambda: False):
    with httpx.Client(
        headers={"Authorization": "Bearer " + token(provider)},
        trust_env=False,
        timeout=20,
    ) as h:
        if provider == "gmail":
            base = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
            rows = (
                h.get(
                    base,
                    params={
                        "maxResults": 40,
                        "q": "newer_than:30d {application interview assessment recruiter hiring offer}",
                    },
                )
                .raise_for_status()
                .json()
                .get("messages", [])
            )
        else:
            rows = (
                h.get(
                    "https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages",
                    params={
                        "$top": 50,
                        "$select": "id,conversationId,subject,bodyPreview",
                        "$orderby": "receivedDateTime desc",
                    },
                )
                .raise_for_status()
                .json()["value"]
            )
        for m in rows:
            if stop():
                return
            uid = provider + ":" + m["id"]
            with db() as c:
                if c.execute("SELECT 1 FROM mail WHERE uid=?", (uid,)).fetchone():
                    continue
            if provider == "gmail":
                if not re.fullmatch("[a-zA-Z0-9_-]+", m["id"]):
                    continue
                raw = (
                    h.get(base + "/" + m["id"], params={"format": "raw"})
                    .raise_for_status()
                    .json()["raw"]
                )
                if len(raw) > 4_000_000:
                    continue
                msg = BytesParser(policy=policy.default).parsebytes(
                    base64.urlsafe_b64decode(raw)
                )
                b = msg.get_body(preferencelist=("plain",))
                ingest(
                    uid,
                    provider + ":" + m["threadId"],
                    str(msg.get("Subject", "")),
                    b.get_content() if b else "",
                )
            else:
                ingest(
                    uid,
                    provider + ":" + m["conversationId"],
                    m["subject"] or "",
                    m["bodyPreview"] or "",
                )
    log("mail", provider + " • checked " + str(len(rows)) + " recent messages")
