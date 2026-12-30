import pytest

from pilot import db, feeds, matching


def test_alternative_to_experience(job):
    job.description = "1+ year of experience in ML\nor\nstrong personal projects demonstrating ML skills."
    assert matching.experience(job.description)[0][0] == 0
    job.description = "Based in India - Karnataka, Tamil Nadu."
    assert matching.geo(job) == "Regional review"


def test_metric_integrity():
    from pilot.profile import verify_metrics

    with pytest.raises(ValueError):
        verify_metrics(["92.6% recall"], "926% recall")


def test_timezone_and_split_years(job):
    job.location = "Remote worldwide"
    job.description = "Working hours follow US Pacific time.\nExperience :\n5+ yrs"
    assert matching.geo(job) == "Time zone review"
    assert matching.experience(job.description)[0][0] == 5


@pytest.mark.parametrize("kind", ["tracking", "cross", "fresh", "changed"])
def test_identity(job, kind):
    with db.db() as c:
        i = db.upsert(c, job)
        j = job.model_copy(deep=True)
        if kind == "tracking":
            j.external = "abc"
            j.apply += "?utm_source=jobs"
        if kind in ("cross", "fresh"):
            j.source = "second"
            j.original = j.apply = "https://example.com/2"
            j.external = "2"
        if kind == "fresh":
            j.title = "Junior Python Developer"
        if kind == "changed":
            j.description += " New information"
        assert (db.upsert(c, j) == i) == (kind != "fresh")
        if kind == "changed":
            assert "New information" in db.row(c, i)["body"]


def test_partial_snapshot_does_not_expire():
    def data(n):
        return dict(
            id=n,
            title="AI " + str(n),
            location={"name": "India"},
            absolute_url=f"https://example.org/{n}",
            content="Test",
        )

    feeds.store("greenhouse/demo", [data(1), data(2)], True)
    with db.db() as c:
        c.execute("UPDATE origins SET seen='2000'")
    feeds.store("greenhouse/demo", [data(1)], False)
    with db.db() as c:
        assert c.execute("SELECT sum(active) FROM jobs").fetchone()[0] == 2
    feeds.store("greenhouse/demo", [data(1)], True)
    with db.db() as c:
        assert c.execute("SELECT sum(active) FROM jobs").fetchone()[0] == 1
