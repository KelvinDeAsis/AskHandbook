"""How many live questions the whole site may send to the free AI service.

There is one count for everyone, and nothing about any visitor is kept. The count is in memory, so
it starts again at zero when the app restarts, and the app must run as a single process.
"""

import math
import threading
import time
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

GOOGLE_TIME = ZoneInfo("America/Los_Angeles")  # the free daily quota starts again at midnight here
VISITOR_TIME = ZoneInfo("Asia/Manila")
MINUTE = 60


class TooManyQuestions(Exception):
    def __init__(self, message: str, retry_after: int):
        super().__init__(f"{message} You can still read the saved examples on this page.")
        self.retry_after = retry_after  # seconds


class QuestionLimiter:
    def __init__(self, per_minute: int, per_day: int, now=lambda: datetime.now(UTC),
                 timer=time.monotonic):
        """Tests pass in their own now and timer."""
        self.per_minute = per_minute
        self.per_day = per_day
        self.now = now
        self.timer = timer  # only goes forward, even if the computer's clock is changed
        self.lock = threading.Lock()  # questions run in several threads
        self.recent = []  # when each question of the last minute was counted
        self.day = None
        self.used_today = 0

    def count(self) -> None:
        """Count one question, or raise TooManyQuestions and count nothing."""
        with self.lock:
            now = self.now()
            day = now.astimezone(GOOGLE_TIME).date()
            # Not ">": after a wrong date in the future, that would block until the date comes.
            if day != self.day:
                self.day, self.used_today = day, 0
            if self.used_today >= self.per_day:
                raise day_is_used_up(now)

            seconds = self.timer()
            self.recent = [t for t in self.recent if seconds - t < MINUTE]
            if len(self.recent) >= self.per_minute:
                wait = math.ceil(MINUTE - (seconds - self.recent[0]))
                raise TooManyQuestions(
                    "Too many questions are being asked right now. Please try again in "
                    f"{wait} second{'' if wait == 1 else 's'}.", wait)

            self.recent.append(seconds)
            self.used_today += 1


def day_is_used_up(now: datetime) -> TooManyQuestions:
    tomorrow = now.astimezone(GOOGLE_TIME).date() + timedelta(days=1)
    reset = datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=GOOGLE_TIME)
    # Subtract in UTC: some days in Los Angeles have 23 or 25 hours.
    wait = math.ceil((reset.astimezone(UTC) - now.astimezone(UTC)).total_seconds())
    local = reset.astimezone(VISITOR_TIME)
    when = "today" if local.date() == now.astimezone(VISITOR_TIME).date() else "tomorrow"
    clock_time = f"{local:%I:%M %p}".lstrip("0")
    return TooManyQuestions("Today's free questions are used up. Please try again at "
                            f"{clock_time} Philippine time {when}.", wait)
