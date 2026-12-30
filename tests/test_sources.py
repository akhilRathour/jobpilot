import pytest

from pilot.feeds import normalize, store

U = "https://example.org/jobs/1"


@pytest.mark.parametrize(
    "s,d",
    [
        (
            "greenhouse/example",
            dict(
                title="AI",
                location={"name": "India"},
                absolute_url=U,
                content="&lt;p&gt;Python&lt;/p&gt;",
            ),
        ),
        (
            "lever/example",
            dict(
                text="AI",
                categories={},
                hostedUrl=U,
                applyUrl=U,
                descriptionPlain="Python",
            ),
        ),
        (
            "ashby/example",
            dict(
                title="AI",
                isListed=True,
                jobUrl=U,
                applyUrl=U,
                descriptionPlain="Python",
            ),
        ),
        (
            "himalayas",
            dict(
                title="AI",
                companyName="Example",
                guid=U,
                applicationLink=U,
                description="Python",
            ),
        ),
        (
            "remotive",
            dict(title="AI", company_name="Example", url=U, description="Python"),
        ),
        (
            "remoteok",
            dict(position="AI", company="Example", url=U, description="Python"),
        ),
        (
            "arbeitnow",
            dict(
                title="AI",
                slug="1",
                company_name="Example",
                url=U,
                remote=True,
                description="Python",
            ),
        ),
    ],
)
def test_adapters(s, d):
    j = normalize(s, d)
    assert j.title == "AI" and j.description == "Python" and j.apply == U
    assert store(s, [d, d], False) == 1


def test_not_public():
    assert normalize("ashby/x", {"isListed": False}) is None
    assert normalize("remoteok", {"legal": "Attribution"}) is None
