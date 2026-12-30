import pytest

from pilot import core, db, documents, mail, profile, web, workflow
from pilot.core import Job
from pilot.profile import Profile, Project


@pytest.fixture(autouse=True)
def private(tmp_path, monkeypatch):
    for module in (db, core, profile, documents, web, workflow, mail):
        monkeypatch.setattr(module, "DATA", tmp_path, raising=False)
    db.init()
    workflow.cancel.clear()
    workflow.shutdown.clear()
    yield
    workflow.cancel.clear()
    workflow.shutdown.clear()


@pytest.fixture
def candidate(tmp_path):
    p = Profile(
        name="Test Person",
        email="reader@example.org",
        phone="+91 0000000000",
        summary="Final-year engineering student.",
        links=["https://github.com/example"],
        education=["Engineering undergraduate"],
        skills=["Python", "FastAPI", "Computer Vision", "PyTorch", "SQL"],
        projects=[
            Project(
                name="Detection",
                tools=["Python", "FastAPI", "PyTorch"],
                link="https://github.com/example/demo",
                bullets=[
                    "Built a detector with 92.6% recall.",
                    "Served predictions with FastAPI.",
                ],
            )
        ],
        checked=True,
        source_hash="fixture",
    )
    core.save(tmp_path / "profile.json", p.model_dump())
    return p


@pytest.fixture
def job():
    return Job(
        title="Junior AI Engineer",
        company="Test Industries",
        original="https://jobs.lever.co/example/abcdef",
        location="Remote India",
        description="Develop computer vision models using Python, PyTorch, FastAPI and SQL.",
    )
