"""Двухнедельное расписание занятий СПбГЭТУ «ЛЭТИ»."""

import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import urlopen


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
        if week not in (1, 2, 3) or not 0 <= weekday <= 6:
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
                       if lesson.weekday == weekday and lesson.week in (week, 3)),
                      key=lambda lesson: lesson.start)

    def nearest(self, now: datetime, calendar):
        # Включаем тот же день через две недели после последней пары сегодня.
        for offset in range(15):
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
        return (day - monday).days // 7 % 2 + 1


class LetiAPI:
    endpoint = "https://digital.etu.ru/api/mobile/schedule"

    def schedule(self, group):
        url = self.endpoint + "?" + urlencode({"groupNumber": group})
        try:
            with urlopen(url, timeout=12) as response:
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
