import os
import re

import pytest

os.environ["DATABASE_PATH"] = ":memory:"  # Importing the app must not create data/polls.db.

from app import app, init_db  # noqa: E402

ANN = {"X-SmallRun-User-Id": "ann", "X-SmallRun-User-Name": "Ann"}
BOB = {"X-SmallRun-User-Id": "bob", "X-SmallRun-User-Name": "Bob"}


@pytest.fixture
def client(tmp_path):
    app.config.update(TESTING=True, DATABASE=str(tmp_path / "polls.db"))
    init_db()
    return app.test_client()


def token(client, user):
    page = client.get("/polls/new", headers=user).text
    return re.search(r'name="csrf_token" value="(\w+)"', page)[1]


def post(client, path, user, **form):
    return client.post(path, headers=user, data={"csrf_token": token(client, user), **form})


def create(client, user=ANN, question="Tea or coffee?", options=("Tea", "Coffee")):
    return post(client, "/polls/new", user, question=question, option=list(options))


def results(client, path="/polls/1"):
    """Return the results a visitor sees, such as ["1 · 50%", "1 · 50%"]."""
    return re.findall(r'class="count">(.*?)<', client.get(path).text)


def test_health_check(client):
    assert client.get("/healthz").status_code == 200


def test_home_lists_newest_first(client):
    assert "no polls yet" in client.get("/").text
    create(client, question="First?")
    create(client, question="Second?")
    page = client.get("/").text
    assert page.index("Second?") < page.index("First?")


def test_visitor_sees_results_and_sign_in_link(client):
    create(client)
    page = client.get("/polls/1").text
    assert results(client) == ["0 · 0%", "0 · 0%"]
    assert 'href="/.smallrun/login?next=/polls/1"' in page
    assert "<form" not in page


def test_visitor_cannot_create_vote_or_close(client):
    create(client)
    assert client.get("/polls/new").status_code == 401
    for path in ("/polls/new", "/polls/1/vote", "/polls/1/close"):
        assert client.post(path, data={"option": "1"}).status_code == 401
    assert results(client) == ["0 · 0%", "0 · 0%"]


def test_create_poll(client):
    response = create(client, options=["One", " Two ", "", "", "", ""])
    assert response.status_code == 303
    assert response.location == "/polls/1"
    assert len(results(client)) == 2


@pytest.mark.parametrize(
    "question, options",
    [
        ("  ", ["A", "B"]),
        ("x" * 201, ["A", "B"]),
        ("Q?", ["A"]),
        ("Q?", ["A", " "]),
        ("Q?", list("ABCDEFG")),
        ("Q?", ["A", "x" * 101]),
        ("Q?", ["Same", "same "]),
    ],
)
def test_create_refuses_bad_input(client, question, options):
    response = create(client, question=question, options=options)
    assert response.status_code == 400
    assert 'class="error"' in response.text
    assert "no polls yet" in client.get("/").text


def test_vote_once_and_change_it(client):
    create(client)
    assert post(client, "/polls/1/vote", ANN, option="1").status_code == 303
    post(client, "/polls/1/vote", ANN, option="1")
    assert results(client) == ["1 · 100%", "0 · 0%"]
    post(client, "/polls/1/vote", BOB, option="2")
    assert results(client) == ["1 · 50%", "1 · 50%"]
    post(client, "/polls/1/vote", ANN, option="2")
    assert results(client) == ["0 · 0%", "2 · 100%"]


@pytest.mark.parametrize("option", ["", "x", "3", "-1", "9" * 30])
def test_vote_refuses_options_of_other_polls_and_bad_input(client, option):
    create(client)
    create(client, question="Another?")  # Its options are 3 and 4.
    assert post(client, "/polls/1/vote", ANN, option=option).status_code == 400
    assert results(client) == ["0 · 0%", "0 · 0%"]


def test_only_the_creator_closes_a_poll(client):
    create(client, user=ANN)
    assert "Close poll" not in client.get("/polls/1", headers=BOB).text
    assert post(client, "/polls/1/close", BOB).status_code == 403
    assert post(client, "/polls/1/vote", BOB, option="1").status_code == 303

    assert "Close poll" in client.get("/polls/1", headers=ANN).text
    assert post(client, "/polls/1/close", ANN).status_code == 303
    assert post(client, "/polls/1/vote", BOB, option="2").status_code == 409
    assert results(client) == ["1 · 100%", "0 · 0%"]
    assert "<form" not in client.get("/polls/1", headers=ANN).text


def test_forms_need_the_csrf_token_of_the_person(client):
    create(client)
    for path in ("/polls/new", "/polls/1/vote", "/polls/1/close"):
        for bad in ("", "wrong", "é", token(client, BOB)):
            data = {"csrf_token": bad, "option": "1"}
            assert client.post(path, headers=ANN, data=data).status_code == 400
    assert results(client) == ["0 · 0%", "0 · 0%"]
    assert "Closed" not in client.get("/").text


def test_text_is_escaped(client):
    create(client, question="<script>alert(1)</script>")
    assert "<script>" not in client.get("/").text
    assert "<script>" not in client.get("/polls/1").text


@pytest.mark.parametrize("path", ["/polls/99", "/polls/" + "9" * 30, "/nothing"])
def test_unknown_pages(client, path):
    assert client.get(path).status_code == 404
