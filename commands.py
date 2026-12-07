"""Команды бота, общие для Telegram и консоли."""

import re
from datetime import datetime, timedelta, timezone

from schedule import AcademicCalendar, LetiAPI, ScheduleError

MOSCOW = timezone(timedelta(hours=3))
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DAY_NAMES = ("Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье")
WEEKS = {"1": 1, "odd": 1, "нечетная": 1, "2": 2, "even": 2, "четная": 2}
WEEK_NAMES = {1: "нечётная", 2: "чётная"}
HELP = """Расписание ЛЭТИ. Подставьте свой номер группы в команду.

/near_lesson 4111 — ближайшая пара
/monday 1 4111 — пары в понедельник нечётной недели
/tomorrow 4111 — пары завтра (в воскресенье показывается понедельник)
/all 2 4111 — вся чётная неделя

Дни: monday, tuesday, wednesday, thursday, friday, saturday, sunday.
Недели: 1 или odd — нечётная, 2 или even — чётная.
Команды работают и без косой черты."""


def format_day(title, lessons):
    return "\n".join([title, *(str(lesson) for lesson in lessons)]) if lessons else title + "\nЗанятий нет."


class ScheduleBot:
    def __init__(self, source: LetiAPI, calendar: AcademicCalendar):
        self.source = source
        self.calendar = calendar

    def reply(self, text, now=None):
        words = text.split()
        command = words[0].lower().lstrip("/").split("@")[0] if words else ""
        if command in ("start", "help"):
            return HELP
        if command not in (*DAYS, "all", "tomorrow", "near_lesson"):
            return "Неизвестная команда. Список команд — /help."
        explicit_week = command in (*DAYS, "all")
        if len(words) != (3 if explicit_week else 2):
            arguments = "НЕДЕЛЯ ГРУППА" if explicit_week else "ГРУППА"
            return f"Формат команды: /{command} {arguments}. Примеры — /help."
        group = words[-1]
        if not re.fullmatch(r"[0-9][\w/-]{0,31}", group):
            return "Введите номер группы, например 4111 или 3363/1."
        if explicit_week:
            week = WEEKS.get(words[1].lower().replace("ё", "е"))
            if week is None:
                return "Укажите неделю: 1 (нечётная) или 2 (чётная)."
        try:
            schedule = self.source.schedule(group)
        except ScheduleError as error:
            return str(error)

        if explicit_week:
            days = range(7) if command == "all" else [DAYS.index(command)]
            heading = f"Группа {group} · {WEEK_NAMES[week]} неделя"
            sections = [format_day(DAY_NAMES[d], schedule.day(d, week)) for d in days]
            return "\n\n".join([heading, *sections])

        now = now.astimezone(MOSCOW) if now else datetime.now(MOSCOW)
        if command == "tomorrow":
            day = now.date() + timedelta(days=1)
            if day.weekday() == 6:
                day += timedelta(days=1)
            lessons = schedule.day(day.weekday(), self.calendar.week(day))
        else:
            result = schedule.nearest(now, self.calendar)
            if result is None:
                return f"У группы {group} в опубликованном расписании занятий нет."
            day, lessons = result
        title = (f"Группа {group} · {DAY_NAMES[day.weekday()]}, {day:%d.%m.%Y}"
                 f" · {WEEK_NAMES[self.calendar.week(day)]} неделя")
        return format_day(title, lessons)
