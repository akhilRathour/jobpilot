import hashlib
import json
import re

from . import ai
from .core import Job, Settings
from .db import config, db, expire, log, transition
from .profile import Profile, load

ALIASES = {
    "FastAPI": ["fast api"],
    "Machine Learning": ["ml"],
    "Deep Learning": ["dl"],
    "NLP": ["natural language processing"],
    "Computer Vision": ["computer vision"],
    "Scikit-learn": ["sklearn", "scikit learn"],
    "PostgreSQL": ["postgres"],
    "TensorFlow.js": ["tfjs"],
    "React.js": ["react", "reactjs"],
    "REST APIs": ["rest api", "restful"],
    "Transformers": ["transformer", "transformer architectures"],
    "YOLO26": ["yolo"],
    "Hugging Face": ["huggingface"],
    "JavaScript": ["javascript"],
    "LLMs": ["llm", "large language model", "large language models"],
    "Generative AI": ["genai", "gen ai"],
    "AWS": ["amazon web services"],
    "GCP": ["google cloud"],
    "Kubernetes": ["k8s"],
    "Python": ["python3"],
}
CATALOG = set(ALIASES) | set(
    "Python|C++|C|Java|SQL|PyTorch|TensorFlow|OpenCV|FastAPI|Docker|Git|MongoDB|Streamlit|ByteTrack|TrOCR|OCR|Object Detection|CUDA|OpenGL|RAG|LangChain|Azure|Spark|Kafka|BERT|Go|Rust|Django|Flask|NumPy|Pandas|Linux|MLOps|Airflow|Redis|TypeScript|ONNX|JAX|LangGraph|LlamaIndex|Node.js|Data Structures|Algorithms|Fine-tuning|Data Science|Statistics|SQLAlchemy|Alembic|CI/CD|ORM|n8n|Zapier|Salesforce|Blender|Data Annotation".split(
        "|"
    )
)
ROLE = r"\b(?:AI|ML|LLMs?|NLP|GenAI|machine learning|computer vision|deep learning|artificial intelligence|Python|graduate software|new grad|applied scientist|research intern|data scientist|generative ai)\b"
SENIOR = r"\b(?:senior|sr\.?|staff|principal|lead|director|head|manager|architect|vp|distinguished)\b"


def has(pattern, s):
    return bool(re.search(pattern, s, re.I))


def words(skills):
    return {
        k: re.compile(
            r"(?<![\w+])(?:"
            + "|".join(map(re.escape, [k, *ALIASES.get(k, [])]))
            + r")(?![\w+#])",
            re.I if k not in ("C", "Go") else 0,
        )
        for k in skills
    }


def geo(j):
    loc = (j.location + " " + j.workplace).lower()
    t = (j.title + " " + j.description).lower()
    if has(r"\bhybrid\b", loc) or has(
        r"\b(?:this (?:role|position) is|work model[: ]+|must work)\s*(?:a )?hybrid\b",
        t,
    ):
        return "Hybrid"
    if has(r"\b(on[- ]?site|in[- ]office)\b", loc) or has(
        r"\b(?:must work|this role is|fully) on[- ]?site\b", t
    ):
        return "On-site"
    if not has(
        r"\b(remote|home[- ]based|work from home|worldwide|anywhere)\b",
        loc + " " + j.title,
    ) and not has(
        r"\b(?:fully remote|100% remote|this (?:position|role) is remote|work from anywhere)\b",
        t,
    ):
        return "Unknown"
    if has(
        r"\b(?:except|excluding|not (?:available |open )?(?:in|to)) (?:applicants (?:in|from) )?india\b",
        t + " " + loc,
    ):
        return "Country restricted"
    positive = has(r"\bindia\b", loc) or "IN" in j.countries
    if (
        j.countries
        and not positive
        and not has(r"\b(worldwide|anywhere|apac|asia)\b", loc)
    ):
        return "Country restricted"
    other = r"(?:u\.?s\.?a?|united states|canada|uk|united kingdom|europe|emea|americas|brazil|germany|australia|philippines|pakistan|singapore|mexico|france|poland|spain|japan|china|ireland|latam|south africa|indonesia|argentina|new york|california|london)"
    if has(
        r"\b(?:must (?:reside|live|be (?:based|located|resident)) in|only (?:open|available) to (?:applicants |candidates )?(?:in |from )?|restricted to|authorized to work in|right to work in) (?:the )?"
        + other
        + r"\b|\b"
        + other
        + r"[- ]only\b|\b(?:us|u\.s\.) citizenship required",
        t,
    ) and not has(r"\b(?:or|and) india\b", t):
        return "Country restricted"
    if not positive and has(r"\b" + other + r"\b", loc):
        return "Country restricted"
    if positive and has(
        r"(?:based in|limited to|restricted to) india\s*[-:]\s*(?:karnataka|delhi|tamil nadu|maharashtra|telangana)",
        t,
    ):
        return "Regional review"
    if has(
        r"\boverlap (?:with |during )?(?:us |the )?(?:pacific|eastern|central|pst|est|cet|utc)",
        t,
    ):
        return "Time zone review"
    if (j.zones and 5.5 not in j.zones) or has(
        r"\b(?:working hours|work schedule|must|require[ds]?|only|minimum).{0,50}(?:overlap|time ?zone|eastern time|pacific time|[ECMP]ST hours)|\b(?:utc|gmt)\s*[+-]\d",
        t + " " + loc,
    ):
        return "Time zone review"
    if positive or has(
        r"\b(?:remote (?:in|from)|based in|open to candidates in) india\b", t
    ):
        return "India remote"
    if has(r"\b(worldwide|anywhere|global|all countries)\b", loc) or has(
        r"work from anywhere in the world", t
    ):
        return "Worldwide"
    if has(r"\b(apac|asia[- ]pacific|asia)\b", loc):
        return "APAC review"
    return "Unknown"


EXPERIENCE = re.compile(
    r"\b(\d{1,2})(?:\s*[-–to]+\s*\d+)?\s*\+?\s*(?:years?|yrs?)\b(?:\s+(?:of |in )?(?:relevant |professional |industry |working |hands.on |commercial |prior |work )*(?:experience|expertise))?",
    re.I,
)


def experience(desc):
    mandatory = []
    optional = []
    for m in EXPERIENCE.finditer(desc):
        line = desc[max(0, m.start() - 45) : m.end() + 56].split("\n")
        line = next((x for x in line if m[0] in x), m[0])
        if has(r"experience\s*:?\s*$", desc[max(0, m.start() - 32) : m.start()]):
            line = "Experience: " + line
        if not has(
            r"experience|expertise|years? (?:in|of|building|developing|working|coding)|\d\+? (?:years?|yrs?) (?:required|minimum)|at least \d",
            line,
        ) or has(r"years? (?:ago|old|since)|company has|founded", line):
            continue
        alternate = has(
            r"\bor\s+(?:equivalent |strong )?(?:personal |academic |open.source )?projects?\b",
            desc[m.end() : m.end() + 135],
        )
        (
            optional
            if alternate
            or has(
                r"prefer|nice to have|bonus|ideally|flexible|not required|a plus|or equivalent",
                line,
            )
            else mandatory
        ).append((int(m[1]), line.strip()))
    return max(mandatory, default=(0, "")), max(optional, default=(0, ""))


def assess(j: Job, p: Profile, s: Settings, active=True, blocked=False):
    g = geo(j)
    d = j.description
    t = j.title
    reasons = []
    review = []
    good = []
    if blocked:
        reasons.append("Already processed or uncertain submission")
    if not active:
        reasons.append("Listing expired or unavailable")
    if g in ("Hybrid", "On-site") and s.remote_only:
        reasons.append(g)
    elif g == "Country restricted" and s.require_india:
        reasons.append("Outside India hiring area")
    elif g not in ("Worldwide", "India remote"):
        review.append(g + " • confirm eligibility")
    else:
        good.append(g)
    if not d or len(d) < 40:
        review.append("Incomplete posting")
    if has(
        r"\b(?:sponsorship|work authori[sz]ation|authorized to work|right to work|citizenship|security clearance|visa required)\b",
        d,
    ):
        review.append("Check work authorization or sponsorship")
    if has(
        r"\b(?:familiarity|experience|knowledge).{0,65}agent framework", d
    ) and not any(
        x in p.skills for x in ("LangChain", "CrewAI", "AutoGen", "LangGraph")
    ):
        review.append("Agent framework experience is not in the master")
    if has(
        r"\b(?:volunteer|commission.only|unpaid|part[- ]time)\b", j.employment + " " + t
    ):
        reasons.append("Outside target employment types")
    (minimum, ev), (pref, pev) = experience(d)
    if minimum > 2:
        reasons.append(f"Requires {minimum}+ years")
    elif minimum:
        review.append(f"Verify {minimum}+ years of experience")
    if pref > 2:
        review.append(f"{pref} years preferred")
    if has(SENIOR, t):
        (review if pref > 2 and minimum <= 2 else reasons).append("Senior title")
    role = has(ROLE, t) or any(x.casefold() in t.casefold() for x in s.keywords)
    if has(r"\b(?:III|IV|L[4-9])\b", t):
        review.append("Check role level")
    if has(
        r"\b(?:deployed systems in real.world environments|professional (?:or research )?experience|industry experience|proven experience|required expertise|experience is must|experienced technical specialists)\b",
        d,
    ):
        review.append("Verify professional experience")
    if has(
        r"\b(?:data contributor|training environment|teaching|instructor)\b",
        t + " " + j.company,
    ) or has(r"report on student progress", d):
        reasons.append("Outside engineering profile")
    if not role or has(
        r"\b(?:account executive|sales|marketer|writer|recruiter|marketing|business development|legal counsel|copywriter)\b",
        t,
    ):
        reasons.append("Outside target roles")
    if has(
        r"(?:ph\.?d\.?|doctorate|master.s degree|masters degree|completed bachelor.s degree)(?:\s+is)?\s+(?:mandatory|required)|(?:must (?:hold|have)|requires?|minimum qualification[: ]) (?:an? )?(?:ph\.?d|doctorate|master.s degree|completed bachelor)",
        d,
    ):
        reasons.append("Required degree not documented")
    elif has(
        r"\b(?:bachelor|b\.?tech|degree|graduat(?:ed|ion)|phd|master.s)\b", d
    ) and not has(
        r"currently pursuing|currently enrolled|students welcome|class of 2027|graduating in 2027|degree[^\n]{0,140}(?:not required|optional)",
        d,
    ):
        review.append("Confirm degree timing")
    verified = set(p.skills) | {x for a in p.projects for x in a.tools}
    if not p.checked:
        review.append("No checked master resume")
    if "Data Structures and Algorithms" in " ".join(p.education):
        verified.update(["Data Structures", "Algorithms"])
    patterns = words(CATALOG | verified)
    found = {k for k, r in patterns.items() if r.search(t + " " + d)}
    optional = set()
    must = set()
    for line in d.splitlines():
        if has(r"prefer|bonus|nice.to.have|a plus|optional", line):
            optional.update(k for k in found if patterns[k].search(line))
        elif has(
            r"\b(?:must (?:know|have|be proficient in)|mandatory|required skills|requires? proficiency in)\b",
            line,
        ) and not has(r"\bor\b", line):
            must.update(k for k in found if patterns[k].search(line))
    optional -= must
    missing = sorted(found - verified)
    matched = sorted(found & verified)
    if must - verified:
        review.append("Verify required skills: " + ", ".join(sorted(must - verified)))
    if has(r"\brequired (?:skills|qualifications)\b", d) and missing:
        review.append("Review mandatory skills section")
    if not matched:
        review.append("No verified technical overlap")
    similarity = {}
    if s.embeddings and not reasons and p.projects:
        try:
            similarity = ai.similarities(j, p)
        except Exception as e:
            log("inference", "MiniLM fallback • " + type(e).__name__)
    projects = sorted(
        [
            (len(set(a.tools) & found) + similarity.get(a.name, 0) * 2, a.name)
            for a in p.projects
        ],
        reverse=True,
    )
    relevant = [n for v, n in projects if v >= 0.7]
    coverage = (
        len(set(matched) - optional) + 0.35 * len(set(matched) & optional)
    ) / max(1, len(found - optional) + 0.35 * len(optional))
    parts = {
        "role": float(role),
        "skills": coverage,
        "project": min(1, (projects[0][0] if projects else 0) / 3),
        "experience": 0 if minimum > 2 else 0.5 if minimum or pref > 2 else 1,
        "education": 0
        if any("degree" in x for x in reasons)
        else 0.5
        if any("degree" in x for x in review)
        else 1,
    }
    score = round(sum(s.weights[k] * v for k, v in parts.items()))
    if reasons:
        score = min(score, 49)
    recommendation = (
        "Skip"
        if reasons
        else "Review"
        if review
        else "Shortlist"
        if score >= s.threshold
        else "Low fit"
    )
    if matched:
        good.append("Resume overlap • " + ", ".join(matched))
    evidence = [
        line[:240]
        for line in d.splitlines()
        if any(patterns[k].search(line) for k in matched)
    ][:3]
    return dict(
        score=score,
        geo=g,
        eligible=g in ("India remote", "Worldwide") and not reasons,
        minimum=minimum,
        preferred_years=pref,
        experience=ev or pev or "No explicit minimum detected",
        matching=matched,
        missing=missing,
        required=sorted(must),
        preferred=sorted(optional),
        projects=relevant,
        reasons=good,
        gaps=reasons + review,
        hard=reasons,
        recommendation=recommendation,
        confidence=max(15, 95 - 15 * len(review) - (15 if not found else 0)),
        evidence=evidence,
        resume_evidence=[a.bullets[0] for a in p.projects if a.name in relevant],
        changes=["Lead with " + relevant[0]]
        if relevant
        else ["Keep master project order"],
        similarity=similarity,
        components=parts,
    )


def rematch(stop=lambda: False):
    p = load()
    s = config()
    version = hashlib.sha256(
        (
            p.model_dump_json()
            + str(
                (
                    s.threshold,
                    s.keywords,
                    s.remote_only,
                    s.require_india,
                    s.weights,
                    s.embeddings,
                    (ai.ROOT / ".models/mini.onnx").exists(),
                )
            )
            + "v6"
        ).encode()
    ).hexdigest()
    with db() as c:
        expire(c)
        rows = c.execute("SELECT * FROM jobs").fetchall()
    count = 0
    for r in rows:
        m = json.loads(r["analysis"])
        signature = version + str(r["active"])
        if m.get("signature") == signature or r["blocked"]:
            continue
        if count % 10 == 0 and stop():
            return
        j = Job.model_validate_json(r["body"])
        previous = m
        m = assess(j, p, s, bool(r["active"]))
        m["signature"] = signature
        if previous.get("advice") and previous["advice"]["skill"] in m["matching"]:
            m["advice"] = previous["advice"]
        with db() as c:
            if c.execute(
                "UPDATE jobs SET analysis=? WHERE id=? AND body=? AND blocked=0",
                (json.dumps(m), r["id"], r["body"]),
            ).rowcount:
                status = c.execute(
                    "SELECT status FROM jobs WHERE id=?", (r["id"],)
                ).fetchone()[0]
                if status in (
                    "Filtered",
                    "Discovered",
                    "Shortlisted",
                    "Awaiting review",
                ):
                    transition(
                        c,
                        r["id"],
                        {
                            "Skip": "Filtered",
                            "Low fit": "Filtered",
                            "Shortlist": "Shortlisted",
                            "Review": "Awaiting review",
                        }[m["recommendation"]],
                        "Local match",
                    )
                if status == "Approved" and m["recommendation"] != "Shortlist":
                    transition(c, r["id"], "Awaiting review", "Recheck eligibility")
        count += 1
    log("matching", f"Scored {count} changed listings")
