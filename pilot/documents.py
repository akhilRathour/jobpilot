import hashlib
import json
import os
import re
import subprocess
import uuid

from pypdf import PdfReader

from .core import DATA, ROOT, Job, save
from .db import config, db, event, row
from .profile import folded, load, verify_metrics

ESC = {c: "\\" + c for c in r"#$%&_{}"}
ESC.update(
    {
        "\\": r"\textbackslash{}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "<": r"\textless{}",
        ">": r"\textgreater{}",
    }
)


def esc(t):
    return "".join(ESC.get(c, c) for c in " ".join(t.split()))


def link(target, label):
    if not re.fullmatch(r"(?:https://|mailto:)[\w.:/@+-]+", target):
        raise ValueError("Unsafe or unsupported resume link")
    return r"\href{" + target.replace("_", r"\_") + "}{" + esc(label) + "}"


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def base(i, v):
    if not re.fullmatch("[a-f0-9]{32}", v):
        raise ValueError("No documents for this version")
    return DATA / "documents" / str(int(i)) / v


def compose(j, p, m):
    if not p.checked or not p.projects or not p.education or not p.email:
        raise ValueError("Import a verified master first")
    matches = m["matching"]
    rank = lambda x: 0 if x in matches else 1
    skills = sorted(p.skills, key=rank)
    order = m["projects"]
    projects = sorted(
        p.projects, key=lambda a: order.index(a.name) if a.name in order else len(order)
    )
    highlight = [k for k in skills if k in matches][:5]
    summary = p.summary.split(". ")[0].rstrip(".") + "."
    if highlight:
        summary += " Technical focus: " + ", ".join(highlight) + "."
    else:
        summary = p.summary
    links = ["mailto:" + p.email, *p.links]
    lines = [
        r"\begin{center}{\LARGE\bfseries " + esc(p.name) + r"}\par",
        r"India \enspace | \enspace "
        + esc(p.phone)
        + r" \enspace | \enspace "
        + link(links[0], p.email),
    ]
    for l in p.links:
        lines.append(
            r"\enspace | \enspace "
            + link(l, "LinkedIn" if "linkedin." in l else l.split("://")[1])
        )
    lines.append(r"\end{center}")
    text = [p.name, p.phone, p.email, *p.links]
    checks = [p.name, p.email, p.phone]

    def heading(title):
        text.extend(["", title])
        lines.append(r"\heading{" + esc(title) + "}")
        checks.append(title)

    def para(t):
        lines.append(esc(t) + r"\par")
        text.append(t)
        checks.append(t)

    heading("Profile")
    para(summary)
    heading("Technical skills")
    para(", ".join(skills))
    heading("Selected projects")
    for x in projects:
        tools = ", ".join(sorted(x.tools, key=rank))
        lines.append(
            r"\vspace{3pt}\textbf{"
            + esc(x.name)
            + r"}\hfill "
            + link(x.link, "GitHub")
            + r"\par{\small\itshape "
            + esc(tools)
            + r"}\par"
        )
        text.extend([x.name, x.link, tools])
        links.append(x.link)
        checks.extend([x.name, tools])
        for b in sorted(
            x.bullets, key=lambda b: -sum(k.lower() in b.lower() for k in matches)
        ):
            text.append("- " + b)
            checks.append(b)
            lines.append(
                r"{\hangindent=1em\hangafter=1\makebox[1em][l]{\textbullet}"
                + esc(b)
                + r"\par}"
            )
    heading("Education")
    for line in p.education:
        para(line)
    if p.leadership:
        heading("Leadership")
        for line in p.leadership:
            para(line)
    template = (ROOT / "templates/resume.tex").read_text("utf8")
    return (
        template.replace("@@BODY@@", "\n".join(lines)),
        "\n".join(text),
        checks,
        links,
        projects,
        highlight,
    )


def letter(j, p, m, projects):
    a = projects[0]
    focus = [
        k
        for k in a.tools
        if k in m["matching"] and k.casefold() in j.description.casefold()
    ]
    if not focus:
        focus = [k for k in m["matching"] if k.casefold() in j.description.casefold()][
            :2
        ]
    skills = " and ".join(focus[:2])
    why = (
        f"The role’s focus on {skills} connects directly to my project work. "
        if skills
        else ""
    )
    if (
        "strong personal projects" in j.description.lower()
        and "TensorFlow.js" in a.tools
    ):
        why = "I was glad to see that you consider personal projects as evidence of engineering experience. One challenge I tackled was running a trained model directly in the browser. "
    elif "business challenges" in j.description.lower() and "PyTorch" in a.tools:
        why = "Your team is looking for someone who can turn a practical problem into a measurable modeling task. I took that approach to vehicle monitoring. "
    elif (
        re.search(
            r"image and text|image processing|computer vision", j.description, re.I
        )
        and "Computer Vision" in p.skills
    ):
        why = "The image-processing work in the role is close to the problems I explored in computer vision. "
    elif (
        re.search(r"benchmark datasets|evaluate agent", j.description, re.I)
        and "computer vision" in p.summary.lower()
        and any("unseen" in x for x in a.bullets)
    ):
        why = "I’m particularly interested in the evaluation work described in the posting. In computer vision, I’ve had to measure how models perform on unseen inputs. "
    detail = max(
        a.bullets,
        key=lambda b: (
            sum(k.lower() in b.lower() for k in focus)
            + int("%" in b)
            + 2 * int("unseen" in b)
        ),
    )
    second = next((b for b in a.bullets if b != detail), None)
    return (
        f"Dear {j.company} hiring team,\n\nI’m applying for the {j.title} position. "
        + p.summary.split(". ")[0].replace("Final-year", "I’m a final-year")
        + ".\n\n"
        + why
        + f"For my {a.name} project, I "
        + detail[0].lower()
        + detail[1:]
        + (" I " + second[0].lower() + second[1:] if second else "")
        + f"\n\nI’d welcome a conversation about the design decisions behind this project and how I could contribute to {j.company}.\n\nRegards,\n{p.name}\n{p.email}\n"
    )


def compile_pdf(folder, checks, links, max_pages):
    exe = ROOT / ".tools/tectonic.exe"
    if not exe.exists():
        raise ValueError("Run setup.ps1 to install Tectonic")
    r = subprocess.run(
        [str(exe), "--untrusted", "--only-cached", "--keep-logs", "resume.tex"],
        cwd=folder,
        capture_output=True,
        timeout=90,
        env={**os.environ, "TECTONIC_UNTRUSTED_MODE": "1"},
    )
    if r.returncode:
        raise ValueError("Compilation failed. Warm the cache with setup.ps1")
    pdf = PdfReader(folder / "resume.pdf")
    if not 1 <= len(pdf.pages) <= max_pages:
        raise ValueError("Page limit exceeded")
    raw = " ".join(page.extract_text() for page in pdf.pages)
    verify_metrics(checks, raw)
    txt = folded(raw)
    misses = [i for i, x in enumerate(checks) if folded(x) not in txt]
    if misses:
        raise ValueError(f"PDF text missing at indices {misses}")
    targets = {
        a.get_object().get("/A", {}).get("/URI")
        for page in pdf.pages
        for a in page.get("/Annots", [])
    }
    if set(links) - targets:
        raise ValueError("PDF link validation failed")
    if re.search(
        r"Overfull \\[hv]box",
        (folder / "resume.log").read_text("utf8", errors="ignore"),
    ):
        raise ValueError("Layout overflow")
    return len(pdf.pages)


def generate(i):
    with db() as c:
        r = row(c, i)
        s = config(c)
    if r["blocked"] or not r["active"] or r["status"] == "Application in progress":
        raise ValueError("Unavailable or locked")
    p = load()
    j = Job.model_validate_json(r["body"])
    m = json.loads(r["analysis"])
    if not m:
        raise ValueError("Run matching first")
    tex, txt, checks, links, projects, highlight = compose(j, p, m)
    v = uuid.uuid4().hex
    folder = base(i, v)
    folder.mkdir(parents=True)
    (folder / "resume.tex").write_text(tex, "utf8")
    (folder / "resume.txt").write_text(txt, "utf8")
    if s.letter:
        (folder / "letter.txt").write_text(letter(j, p, m, projects), "utf8")
    pages = compile_pdf(folder, checks, links, s.max_pages)
    report = dict(
        pages=pages,
        project_order=[x.name for x in projects],
        emphasized=highlight,
        matched=m["matching"],
        missing=m["missing"],
        added_claims=[],
        master=p.source_hash,
        changes=[
            "Reordered skills, projects and bullets",
            "Condensed summary using documented skills",
            "Kept metrics and project wording",
        ],
        files={
            x.name: digest(x)
            for x in folder.iterdir()
            if x.suffix in (".txt", ".tex", ".pdf")
        },
    )
    save(folder / "changes.json", report)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        latest = row(c, i)
        if (
            latest["body"] != r["body"]
            or latest["blocked"]
            or latest["status"] == "Application in progress"
        ):
            raise ValueError("Job changed during preparation")
        c.execute("UPDATE jobs SET version=? WHERE id=?", (v, i))
        event(c, i, "Resume generated", v)
        if latest["status"] != "Approved":
            c.execute("UPDATE jobs SET status='Resume generated' WHERE id=?", (i,))
    return report


def validated(i, v):
    folder = base(i, v)
    report = json.loads((folder / "changes.json").read_text("utf8"))
    if report["master"] != load().source_hash or not all(
        digest(folder / n) == report["files"].get(n)
        for n in ["resume.pdf", "resume.tex", "resume.txt"]
        + (["letter.txt"] if (folder / "letter.txt").exists() else [])
    ):
        raise ValueError("Regenerate documents after changes")
    return folder
