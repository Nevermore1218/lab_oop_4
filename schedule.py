"""Двухнедельное расписание занятий СПбГЭТУ «ЛЭТИ»."""

import json
from calendar import MONDAY, SUNDAY
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import urlopen


LETI_API_BASE_URL = "https://digital.etu.ru/api/mobile"
LETI_SCHEDULE_URL = f"{LETI_API_BASE_URL}/schedule"
LETI_TIMEOUT_SECONDS = 12

ODD_WEEK = 1
EVEN_WEEK = 2
BOTH_WEEKS = 3
WEEK_CYCLE = (ODD_WEEK, EVEN_WEEK)
DAYS_PER_WEEK = 7
CYCLE_DAYS = DAYS_PER_WEEK * len(WEEK_CYCLE)


class ScheduleError(Exception):
    """Сообщение об ошибке, которое можно показать пользователю."""


@dataclass(frozen=True)
class Lesson:
    weekday: int
    week: int
    start: time
    end: time
    name: str
    details: tuple[str, ...]

    @classmethod
    def from_api(cls, weekday, row):
        week = int(row["week"])
        if week not in (*WEEK_CYCLE, BOTH_WEEKS) or not MONDAY <= weekday <= SUNDAY:
            raise ValueError("Некорректный день или неделя")
        room = row.get("room")
        details = (row.get("subjectType"), f"ауд. {room}" if room else "",
                   row.get("teacher"), row.get("second_teacher"),
                   "дистанционно" if row.get("is_distant") else "", row.get("comment"))
        return cls(weekday, week, time.fromisoformat(row["start_time"]),
                   time.fromisoformat(row["end_time"]), row["name"],
                   tuple(str(value) for value in details if value))

    def __str__(self):
        return " · ".join((f"{self.start:%H:%M}–{self.end:%H:%M} {self.name}", *self.details))


@dataclass
class Timetable:
    lessons: list[Lesson]

    def day(self, weekday, week):
        return sorted((lesson for lesson in self.lessons
                       if lesson.weekday == weekday and lesson.week in (week, BOTH_WEEKS)),
                      key=lambda lesson: lesson.start)

    def nearest(self, now: datetime, calendar):
        # Включаем тот же день через две недели после последней пары сегодня.
        for offset in range(CYCLE_DAYS + 1):
            day = now.date() + timedelta(days=offset)
            upcoming = [lesson for lesson in self.day(day.weekday(), calendar.week(day))
                        if offset or lesson.start >= now.time()]
            if upcoming:
                return day, [lesson for lesson in upcoming if lesson.start == upcoming[0].start]
        return None


@dataclass(frozen=True)
class AcademicCalendar:
    odd_week_date: date

    def week(self, day):
        monday = self.odd_week_date - timedelta(days=self.odd_week_date.weekday())
        weeks_elapsed = (day - monday).days // DAYS_PER_WEEK
        return WEEK_CYCLE[weeks_elapsed % len(WEEK_CYCLE)]


class LetiAPI:
    def schedule(self, group):
        url = LETI_SCHEDULE_URL + "?" + urlencode({"groupNumber": group})
        try:
            with urlopen(url, timeout=LETI_TIMEOUT_SECONDS) as response:
                data = json.load(response)
            if not isinstance(data, dict):
                raise ValueError("Ожидался объект")
            if group not in data:
                raise ScheduleError(f"Для группы {group} расписание не опубликовано. Проверьте номер.")
            lessons = [Lesson.from_api(int(day), row)
                       for day, entry in data[group]["days"].items()
                       for row in entry["lessons"]]
        except (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError) as error:
            raise ScheduleError("Не удалось получить расписание ЛЭТИ. Повторите запрос позже.") from error
        return Timetable(lessons)
