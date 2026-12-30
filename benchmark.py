"""Small reproducible development set. Uses invented qualifications only in memory."""

import csv
import json
import statistics
import time

import psutil

from pilot.core import ROOT, Job, Settings
from pilot.matching import assess
from pilot.profile import Profile, Project

p = Profile(
    checked=True,
    skills=[
        "Python",
        "SQL",
        "PyTorch",
        "Computer Vision",
        "Docker",
        "FastAPI",
        "NLP",
        "Machine Learning",
    ],
    education=["Undergraduate"],
    projects=[
        Project(
            link="https://example.org/1",
            name="Vision detector",
            tools=[
                "Python",
                "SQL",
                "PyTorch",
                "Computer Vision",
                "Docker",
                "FastAPI",
                "Machine Learning",
            ],
            bullets=["Developed object detection software."],
        ),
        Project(
            link="https://example.org/2",
            name="Text model",
            tools=["Python", "NLP", "PyTorch"],
            bullets=["Tested a text classifier."],
        ),
    ],
)


def run():
    rows = list(csv.DictReader((ROOT / "tests/benchmark.csv").open(encoding="utf8")))
    observations = []
    process = psutil.Process()
    start = time.perf_counter()
    for r in rows:
        j = Job(
            title=r["title"],
            company="Benchmark",
            location=r["location"],
            description=r["description"],
            original="https://example.org/job",
        )
        t = time.perf_counter()
        m = assess(j, p, Settings())
        observations.append(
            dict(
                pred=m["recommendation"] == "Shortlist",
                label=r["shortlist"] == "1",
                geo=m["geo"] == r["geo"],
                years=m["minimum"] == int(r["minimum"]),
                score=m["score"],
                elapsed=(time.perf_counter() - t) * 1000,
            )
        )
    tp = sum(o["pred"] and o["label"] for o in observations)
    print(
        json.dumps(
            dict(
                cases=len(rows),
                tp=tp,
                predicted=sum(o["pred"] for o in observations),
                positives=sum(o["label"] for o in observations),
                geo=sum(o["geo"] for o in observations),
                years=sum(o["years"] for o in observations),
                mean_ms=round(statistics.mean(o["elapsed"] for o in observations), 2),
                wall_s=round(time.perf_counter() - start, 3),
                peak_MiB=round(
                    getattr(
                        process.memory_info(), "peak_wset", process.memory_info().rss
                    )
                    / 2**20,
                    1,
                ),
                errors=[
                    (i + 1, o["score"])
                    for i, o in enumerate(observations)
                    if not o["geo"] or not o["years"] or o["pred"] != o["label"]
                ],
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    run()
