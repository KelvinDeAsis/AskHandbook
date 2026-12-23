"""Tests for the question limits, mostly through POST /api/ask with a clock the tests control."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fakes import EXAMPLES, INVITE, FakeChat, FakeEmbeddings, fake_settings, reply
from fastapi.testclient import TestClient

from app import config
from app.config import load_settings
from app.limits import QuestionLimiter, TooManyQuestions
from app.main import create_app

NOON = datetime(2026, 12, 24, 4, tzinfo=UTC)  # 12:00 noon in Manila, 8:00 PM on the 23rd in LA


class FakeClock:
    def __init__(self, now=NOON):
        self.now = now  # the date and time, which someone can change
        self.seconds = 1000.0  # the timer, which only goes forward

    def wait(self, seconds):
        self.now += timedelta(seconds=seconds)
        self.seconds += seconds

    def limiter(self, per_minute, per_day):
        return QuestionLimiter(per_minute, per_day, now=lambda: self.now,
                               timer=lambda: self.seconds)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def site(index_path):
    """Start the app with this limiter and return a function that asks it a question."""
    clients = []

    def start(limiter=None, chat_reply=None, **settings):
        app = create_app(fake_settings(index_path, invite_code=INVITE, **settings),
                         [FakeChat(chat_reply or reply())], FakeEmbeddings(), limiter)
        client = TestClient(app)
        client.__enter__()
        clients.append(client)

        def ask(question="When is tea?", code=INVITE):
            return client.post("/api/ask", json={"question": question},
                               headers={"X-Invite-Code": code})

        ask.client = client
        return ask

    yield start
    for client in clients:
        client.__exit__(None, None, None)


def test_question_over_the_minute_limit_is_refused(site, clock):
    ask = site(clock.limiter(2, 50))
    assert [ask().status_code for _ in range(3)] == [200, 200, 429]
    response = ask()
    assert response.json() == {
        "detail": "Too many questions are being asked right now. Please try again in 60 seconds. "
                  "You can still read the saved examples on this page."
    }
    assert response.headers["Retry-After"] == "60"


def test_the_minute_slides(site, clock):
    ask = site(clock.limiter(2, 50))
    ask()
    clock.wait(40)
    ask()
    clock.wait(19.5)
    response = ask()
    assert response.status_code == 429
    assert "in 1 second. " in response.json()["detail"]
    assert response.headers["Retry-After"] == "1"
    clock.wait(0.5)  # the first question is now 60 seconds old, the second is only 20
    assert [ask().status_code for _ in range(2)] == [200, 429]
    assert ask().headers["Retry-After"] == "40"


@pytest.mark.parametrize(("now", "when", "retry_after"), [
    # Winter in Los Angeles: midnight there is 4:00 PM in Manila.
    (datetime(2026, 12, 24, 4, tzinfo=UTC), "4:00 PM Philippine time today", 4 * 3600),
    (datetime(2026, 12, 24, 7, 59, 59, tzinfo=UTC), "4:00 PM Philippine time today", 1),
    (datetime(2026, 12, 24, 8, tzinfo=UTC), "4:00 PM Philippine time tomorrow", 24 * 3600),
    # Late evening and just after midnight in Manila.
    (datetime(2026, 12, 24, 15, 59, tzinfo=UTC), "4:00 PM Philippine time tomorrow", 57660),
    (datetime(2026, 12, 24, 16, tzinfo=UTC), "4:00 PM Philippine time today", 16 * 3600),
    # Summer: 3:00 PM.
    (datetime(2026, 7, 1, 6, tzinfo=UTC), "3:00 PM Philippine time today", 3600),
    (datetime(2026, 7, 1, 7, tzinfo=UTC), "3:00 PM Philippine time tomorrow", 24 * 3600),
    # The days the clocks change in Los Angeles have 23 and 25 hours.
    (datetime(2026, 3, 8, 8, tzinfo=UTC), "3:00 PM Philippine time tomorrow", 23 * 3600),
    (datetime(2026, 11, 1, 7, tzinfo=UTC), "4:00 PM Philippine time tomorrow", 25 * 3600),
])
def test_day_limit_says_when_to_come_back(site, now, when, retry_after):
    clock = FakeClock(now)
    ask = site(clock.limiter(5, 1))
    assert ask().status_code == 200
    response = ask()
    assert response.status_code == 429
    assert response.json() == {
        "detail": f"Today's free questions are used up. Please try again at {when}. "
                  "You can still read the saved examples on this page."
    }
    assert response.headers["Retry-After"] == str(retry_after)
    clock.wait(retry_after - 0.5)
    assert ask().status_code == 429
    clock.wait(0.5)
    assert [ask().status_code for _ in range(2)] == [200, 429]


def test_day_message_wins_when_both_limits_are_hit(site, clock):
    ask = site(clock.limiter(1, 1))
    ask()
    assert "used up" in ask().json()["detail"]


def test_refused_requests_use_nothing(site, clock):
    ask = site(clock.limiter(1, 2))
    assert ask(code="wrong").status_code == 401
    assert ask(question=" ").status_code == 422
    assert ask(question="x" * 301).status_code == 422
    assert ask(question="x" * 5000).status_code == 413
    assert ask().status_code == 200
    assert [ask().status_code for _ in range(5)] == [429] * 5  # the minute limit
    clock.wait(60)
    assert ask().status_code == 200  # so those five did not use the day's second question
    clock.wait(60)
    assert "used up" in ask().json()["detail"]


def test_invite_and_question_are_checked_before_the_limits(site, clock):
    ask = site(clock.limiter(1, 1))
    ask()
    assert ask(code="wrong").status_code == 401
    assert ask(question="").status_code == 422


def test_question_counts_even_if_the_ai_service_fails(site, clock):
    ask = site(clock.limiter(1, 50), chat_reply=RuntimeError("busy"))
    assert [ask().status_code for _ in range(2)] == [503, 429]


def test_examples_work_without_an_invite_a_limit_or_the_ai_service(site, clock):
    ask = site(clock.limiter(1, 1), chat_reply=RuntimeError("busy"))
    for expected in (503, 429):
        assert ask().status_code == expected
        response = ask.client.get("/api/examples")
        assert response.status_code == 200
        assert response.json() == EXAMPLES


@pytest.mark.parametrize(("changes", "message"), [
    ({"questions_per_minute": 2}, "right now"), ({"questions_per_day": 2}, "used up"),
])
def test_limits_come_from_the_settings(site, changes, message):
    ask = site(**changes)
    assert [ask().status_code for _ in range(2)] == [200, 200]
    assert message in ask().json()["detail"]


def test_many_questions_at_once_never_pass_the_limit(site, clock):
    ask = site(clock.limiter(7, 50))
    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(lambda _: ask().status_code, range(40)))
    assert codes.count(200) == 7
    assert codes.count(429) == 33


def test_checking_and_counting_is_one_step():
    def slow_timer():  # gives other threads time to get in between, if nothing stops them
        time.sleep(0.005)
        return 1000.0

    limiter = QuestionLimiter(50, 7, now=lambda: NOON, timer=slow_timer)

    def try_one(_):
        try:
            limiter.count()
        except TooManyQuestions:
            return False
        return True

    with ThreadPoolExecutor(20) as pool:
        assert sum(pool.map(try_one, range(40))) == 7


@pytest.mark.parametrize("change", [timedelta(seconds=-30), timedelta(days=-400)])
def test_computer_clock_set_back(clock, change):
    limiter = clock.limiter(1, 2)
    limiter.count()
    clock.now += change
    with pytest.raises(TooManyQuestions) as refused:
        limiter.count()
    assert refused.value.retry_after == 60
    clock.wait(60)
    limiter.count()


def test_wrong_date_in_the_future_does_not_block_after_it_is_fixed(clock):
    limiter = clock.limiter(5, 1)
    clock.now += timedelta(days=400)
    limiter.count()
    clock.now -= timedelta(days=400)
    limiter.count()
    with pytest.raises(TooManyQuestions) as refused:
        limiter.count()
    assert refused.value.retry_after <= 24 * 3600


@pytest.fixture
def no_env_file(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    for name in ("QUESTIONS_PER_MINUTE", "QUESTIONS_PER_DAY"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize(("value", "expected"), [
    (None, (5, 50)), ("", (5, 50)), ("1", (1, 1)), ("12", (12, 12)),
])
def test_limit_settings(no_env_file, monkeypatch, value, expected):
    if value is not None:
        monkeypatch.setenv("QUESTIONS_PER_MINUTE", value)
        monkeypatch.setenv("QUESTIONS_PER_DAY", value)
    settings = load_settings()
    assert (settings.questions_per_minute, settings.questions_per_day) == expected


@pytest.mark.parametrize("name", ["QUESTIONS_PER_MINUTE", "QUESTIONS_PER_DAY"])
@pytest.mark.parametrize("value", ["0", "-1", "2.5", "five", "1_000", "²"])
def test_app_does_not_start_with_a_bad_limit(no_env_file, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match=f"{name} must be a whole number of 1 or more"):
        with TestClient(create_app(None, [FakeChat("")], FakeEmbeddings())):
            pass
