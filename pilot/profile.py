"""Read the supported master syntax as data. Never execute an imported document."""

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from pydantic import Field
from pypdf import PdfReader

from .core import DATA, Schema, save, url


class Project(Schema):
    name: str
    link: str
    tools: list[str]
    bullets: list[str] = Field(min_length=1)


class Profile(Schema):
    name: str = ""
    email: str = ""
    phone: str = ""
    links: list[str] = []
    summary: str = ""
    education: list[str] = []
    leadership: list[str] = []
    skills: list[str] = []
    projects: list[Project] = []
    source_hash: str = ""
    checked: bool = False


def load():
    p = DATA / "profile.json"
    return Profile.model_validate_json(p.read_bytes()) if p.exists() else Profile()


def answers():
    f = DATA / "answers.json"
    return json.loads(f.read_text("utf8")) if f.exists() else {}


def clean(t):
    t = re.sub(r"\\(?:textbf|textit)\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"\\\\(?:\[[^\]]*\])?|\\hfill", " ", t)
    return " ".join(re.sub(r"\\([_%&#$])", r"\1", t).replace("--", "–").split())


def folded(t):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", t).lower())


def facts(p):
    return [
        p.name,
        p.email,
        p.phone,
        p.summary,
        *p.skills,
        *p.education,
        *p.leadership,
        *[v for x in p.projects for v in [x.name, *x.tools, *x.bullets]],
    ]


def verify_metrics(expected, actual):
    from collections import Counter

    metrics = lambda s: Counter(
        re.findall(r"(?<![\d.])\d+(?:\.\d+)?%|\b\d+\.\d+/\d+\b", s)
    )
    if metrics(" ".join(expected)) - metrics(actual):
        raise ValueError("Numerical achievement mismatch")


def import_pair(tex: Path, pdf: Path):
    if (
        tex.suffix.lower() != ".tex"
        or pdf.suffix.lower() != ".pdf"
        or tex.stat().st_size > 500000
        or pdf.stat().st_size > 6000000
    ):
        raise ValueError("Invalid file type or size")
    t = tex.read_text("utf-8-sig")
    if not pdf.read_bytes().startswith(b"%PDF-"):
        raise ValueError("Invalid PDF")
    book = PdfReader(pdf)
    if len(book.pages) > 5:
        raise ValueError("Unsupported page count")
    raw = " ".join(page.extract_text() for page in book.pages)
    text = folded(raw)

    def one(pattern):
        m = re.search(pattern, t)
        if not m:
            raise ValueError("Unsupported master layout. See README.")
        return clean(m.group(1))

    def section(name):
        return re.split(
            r"\\section|\\end\{document\}", t.split("\\section{" + name + "}", 1)[1]
        )[0].strip()

    skills = [
        s.strip()
        for line in section("Technical Skills").splitlines()
        for s in clean(line).split(":", 1)[1].split(",")
    ]
    projects = []
    for a, b, c, d in re.findall(
        r"\\project\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}\s*\\begin\{itemize\}(.*?)\\end\{itemize\}",
        t,
        re.S,
    ):
        projects.append(
            Project(
                name=clean(a),
                link=url(b),
                tools=[x.strip() for x in c.split(",")],
                bullets=[clean(x) for x in d.split("\\item")[1:]],
            )
        )
    p = Profile(
        name=one(r"\\LARGE\\bfseries ([^}]+)"),
        email=one(r"\\href\{mailto:([^}]+)"),
        phone=one(r"(\+\d+ [\d -]+)"),
        links=[url(v) for v in re.findall(r"\\href\{(https://[^}]+)", t)],
        summary=clean(section("Professional Summary")),
        education=[clean(x) for x in section("Education").splitlines()],
        leadership=[clean(x) for x in section("Leadership").splitlines()],
        skills=skills,
        projects=projects,
        source_hash=hashlib.sha256(tex.read_bytes() + pdf.read_bytes()).hexdigest(),
    )
    missing = [
        i for i, v in enumerate(facts(p)) if not folded(v) or folded(v) not in text
    ]
    if missing or not projects:
        raise ValueError(f"Master PDF mismatch at fact indices {missing}")
    verify_metrics(facts(p), raw)
    targets = {
        a.get_object().get("/A", {}).get("/URI")
        for pg in book.pages
        for a in pg.get("/Annots", [])
    }
    if set(["mailto:" + p.email, *p.links, *[a.link for a in p.projects]]) - targets:
        raise ValueError("Master link mismatch")
    p.checked = True
    DATA.mkdir(exist_ok=True, parents=True)
    save(DATA / "profile.json", p.model_dump())
    return p
