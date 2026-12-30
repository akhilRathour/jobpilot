import json
import os
import platform
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import psutil
from pydantic import BaseModel, ConfigDict, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("JOBPILOT_DATA", ROOT / "data")).resolve()
STATUS = "Discovered|Filtered|Shortlisted|Awaiting review|Approved|Resume generated|Application in progress|Submitted|Submission unverified|Application failed|Recruiter responded|Assessment received|Interview scheduled|Interview completed|Rejected|Offer received|Withdrawn|Closed".split(
    "|"
)
ATS = ("greenhouse", "lever", "ashby")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def url(v):
    if re.search(r"[\s\\\x00-\x1f]", v):
        raise ValueError("Invalid link")
    u = urlsplit(v)
    if (
        u.scheme != "https"
        or u.username is not None
        or not u.hostname
        or u.port not in (None, 443)
        or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", u.hostname)
    ):
        raise ValueError("Expected public HTTPS link")
    return v


def canonical(v):
    u = urlsplit(url(v))
    return urlunsplit(
        (
            "https",
            u.hostname,
            u.path.rstrip("/"),
            urlencode(
                sorted(
                    (k, v)
                    for k, v in parse_qsl(u.query)
                    if not k.lower().startswith(
                        ("utm_", "gh_src", "lever-source", "referrer", "fbclid")
                    )
                )
            ),
            "",
        )
    )


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Settings(Schema):
    mode: Literal["supervised", "dry", "automatic"] = "supervised"
    threshold: int = Field(80, ge=0, le=100)
    daily_limit: int = Field(10, ge=1, le=100)
    interval: int = Field(3, ge=1, le=168)
    remote_only: bool = True
    require_india: bool = True
    paused: bool = False
    stopped: bool = False
    keywords: list[str] = [
        "machine learning",
        "AI engineer",
        "Python",
        "computer vision",
        "AI intern",
    ]
    boards: dict[str, list[str]] = {
        "greenhouse": ["canonical", "elastic"],
        "lever": ["ciandt"],
        "ashby": ["mercor"],
    }
    feeds: list[Literal["himalayas", "remoteok", "remotive", "arbeitnow"]] = [
        "himalayas",
        "remoteok",
        "remotive",
        "arbeitnow",
    ]
    pages: int = Field(2, ge=1, le=8)
    weights: dict[str, int] = {
        "role": 30,
        "skills": 30,
        "project": 15,
        "experience": 15,
        "education": 10,
    }
    fill: list[Literal["greenhouse", "lever", "ashby"]] = []
    runtime: Literal["off", "llama", "ollama"] = "off"
    model: str = Field("qwen3:1.7b", pattern=r"^[\w.-]+(:[\w.-]+)?$")
    embeddings: bool = True
    letter: bool = True
    max_pages: int = Field(1, ge=1, le=3)
    mail: list[Literal["gmail", "outlook"]] = []

    @field_validator("keywords")
    @classmethod
    def terms(cls, v):
        if not v or len(v) > 12 or any(not k or len(k) > 80 for k in v):
            raise ValueError("Use 1 to 12 keywords")
        return list(dict.fromkeys(v))

    @field_validator("boards")
    @classmethod
    def watch(cls, v):
        if set(v) - set(ATS) or any(
            len(x) > 50 or any(not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", s) for s in x)
            for x in v.values()
        ):
            raise ValueError("Invalid board slug")
        return v

    @field_validator("weights")
    @classmethod
    def weight(cls, v):
        if (
            set(v) != {"role", "skills", "project", "experience", "education"}
            or sum(v.values()) != 100
            or min(v.values()) < 0
        ):
            raise ValueError("Weights must total 100")
        return v


class Job(Schema):
    source: str = "manual"
    external: str = ""
    title: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=220)
    description: str = Field(max_length=100000)
    original: str
    apply: str = ""
    location: str = ""
    countries: list[str] = []
    zones: list[float] = []
    workplace: str = ""
    employment: str = ""
    salary: str = ""
    currency: str = ""
    posted: str = ""
    deadline: str = ""

    @field_validator("original", "apply")
    @classmethod
    def check(cls, v):
        return url(v) if v else v

    def model_post_init(self, context):
        if not self.original:
            raise ValueError("URL required")
        self.apply = self.apply or self.original
        self.external = self.external or canonical(self.original)


def hardware():
    def run(cmd):
        try:
            return subprocess.check_output(
                cmd, timeout=5, stderr=subprocess.DEVNULL, text=True
            ).strip()
        except Exception:
            return ""

    mem = psutil.virtual_memory()
    gpu = run(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.free",
            "--format=csv,noheader",
        ]
    )
    if os.name == "nt" and not gpu:
        gpu = run(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM | ConvertTo-Json -Compress",
            ]
        )
    return dict(
        os=platform.platform(),
        cpu=platform.processor(),
        gpu=gpu or "unknown",
        ram_GiB=round(mem.total / 2**30, 1),
        free_GiB=round(mem.available / 2**30, 1),
        disk_GiB=round(shutil.disk_usage(ROOT).free / 2**30, 1),
        python=run(["py", "-0p"]) or platform.python_version(),
        runtimes=[n for n in ["ollama", "llama-server", "lms"] if shutil.which(n)]
        + (
            ["portable llama.cpp"]
            if (ROOT / ".tools/llama/llama-server.exe").exists()
            else []
        ),
        recommended="Qwen3 1.7B Q4_K_M"
        if mem.available > 2.1 * 2**30
        else "rules + MiniLM until RAM is available",
    )


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), "utf8")
    tmp.replace(path)
