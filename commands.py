"""Команды бота, общие для Telegram и консоли."""

import re
from calendar import SUNDAY
from datetime import datetime, timedelta, timezone

from schedule import EVEN_WEEK, ODD_WEEK, AcademicCalendar, LetiAPI, ScheduleError

MOSCOW_UTC_OFFSET_HOURS = 3
MOSCOW = timezone(timedelta(hours=MOSCOW_UTC_OFFSET_HOURS))
ONE_DAY = timedelta(days=1)
MAX_GROUP_LENGTH = 32
GROUP_PATTERN = re.compile(r"[0-9][\w/-]*")
WEEK_AND_GROUP = ("НЕДЕЛЯ", "ГРУППА")
GROUP_ONLY = ("ГРУППА",)
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DAY_NAMES = ("Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье")
WEEKS = {
    str(ODD_WEEK): ODD_WEEK, "odd": ODD_WEEK, "нечетная": ODD_WEEK,
    str(EVEN_WEEK): EVEN_WEEK, "even": EVEN_WEEK, "четная": EVEN_WEEK,
}
WEEK_NAMES = {ODD_WEEK: "нечётная", EVEN_WEEK: "чётная"}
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
        parameters = WEEK_AND_GROUP if explicit_week else GROUP_ONLY
        if len(words[1:]) != len(parameters):
            arguments = " ".join(parameters)
            return f"Формат команды: /{command} {arguments}. Примеры — /help."
        group = words[-1]
        if len(group) > MAX_GROUP_LENGTH or not GROUP_PATTERN.fullmatch(group):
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
            days = range(len(DAYS)) if command == "all" else [DAYS.index(command)]
            heading = f"Группа {group} · {WEEK_NAMES[week]} неделя"
            sections = [format_day(DAY_NAMES[d], schedule.day(d, week)) for d in days]
            return "\n\n".join([heading, *sections])

        now = now.astimezone(MOSCOW) if now else datetime.now(MOSCOW)
        if command == "tomorrow":
            day = now.date() + ONE_DAY
            if day.weekday() == SUNDAY:
                day += ONE_DAY
            lessons = schedule.day(day.weekday(), self.calendar.week(day))
        else:
            result = schedule.nearest(now, self.calendar)
            if result is None:
                return f"У группы {group} в опубликованном расписании занятий нет."
            day, lessons = result
        title = (f"Группа {group} · {DAY_NAMES[day.weekday()]}, {day:%d.%m.%Y}"
                 f" · {WEEK_NAMES[self.calendar.week(day)]} неделя")
        return format_day(title, lessons)
