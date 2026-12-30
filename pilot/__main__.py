import argparse
import json
import os
import threading
import time
import webbrowser
from pathlib import Path

from . import profile, workflow
from .core import DATA, ROOT, Settings, hardware, save
from .db import db, init


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    for k in ("doctor", "discover", "match", "open", "templates"):
        sub.add_parser(k)
    serve = sub.add_parser("serve")
    serve.add_argument("--no-open", action="store_true")
    imp = sub.add_parser("import")
    imp.add_argument("tex", type=Path)
    imp.add_argument("pdf", type=Path)
    auth = sub.add_parser("connect")
    auth.add_argument("provider", choices=["gmail", "outlook"])
    auth.add_argument("client")
    prep = sub.add_parser("prepare")
    prep.add_argument("id", type=int)
    args = parser.parse_args()
    cmd = args.action
    if cmd == "doctor":
        print(json.dumps(hardware(), indent=2))
        return
    if cmd == "templates":
        save(ROOT / "templates/config.json", Settings().model_dump())
        save(ROOT / "templates/profile.json", profile.Profile().model_dump())
        return
    if cmd == "open":
        webbrowser.open("http://127.0.0.1:8765/#" + (DATA / "session.key").read_text())
        return
    if cmd == "connect":
        from .mail import token

        token(args.provider, args.client)
        print("Connected. Enable sync in Settings.")
        return
    DATA.mkdir(exist_ok=True, parents=True)
    lock = (DATA / "worker.lock").open("a+b")
    if os.name == "nt":
        import msvcrt

        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            if cmd == "serve":
                if not args.no_open:
                    webbrowser.open(
                        "http://127.0.0.1:8765/#" + (DATA / "session.key").read_text()
                    )
                return
            raise SystemExit(
                "Stop the running server before using maintenance commands."
            )
    init()
    if cmd == "import":
        p = profile.import_pair(args.tex, args.pdf)
        with db() as c:
            c.execute("UPDATE jobs SET version='',analysis='{}' WHERE blocked=0")
            c.execute(
                "UPDATE jobs SET status='Awaiting review' WHERE status='Approved'"
            )
        print(
            "Master verified.", len(p.projects), "projects,", len(p.skills), "skills."
        )
        workflow.matching.rematch()
    elif cmd == "prepare":
        print(workflow.documents.generate(args.id))
    elif cmd == "match":
        workflow.matching.rematch()
    elif cmd == "discover":
        workflow.cycle()
    elif cmd == "serve":
        import uvicorn

        from .web import ORIGIN, TOKEN, app

        if not args.no_open:

            def launch():
                import httpx

                for _ in range(45):
                    try:
                        if httpx.get(
                            ORIGIN + "/api/pulse",
                            headers={"x-pilot": TOKEN},
                            timeout=1,
                            trust_env=False,
                        ).is_success:
                            webbrowser.open(ORIGIN + "/#" + TOKEN)
                            return
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.4)

            threading.Thread(target=launch, daemon=True).start()
        uvicorn.run(
            app, host="127.0.0.1", port=8765, access_log=False, proxy_headers=False
        )


if __name__ == "__main__":
    main()
