"""Запуск бота расписания ЛЭТИ."""

import argparse
import os
from datetime import date

from commands import ScheduleBot
from schedule import AcademicCalendar, LetiAPI
from telegram_bot import TelegramBot


DEFAULT_ODD_WEEK_DATE = "2026-09-01"
CONFIG_ERROR_EXIT_CODE = 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--console", action="store_true", help="вводить команды в терминале")
    args = parser.parse_args()
    try:
        anchor = date.fromisoformat(os.environ.get("LETI_ODD_WEEK_DATE", DEFAULT_ODD_WEEK_DATE))
    except ValueError:
        parser.exit(CONFIG_ERROR_EXIT_CODE, "LETI_ODD_WEEK_DATE должна быть датой в формате ГГГГ-ММ-ДД.\n")
    commands = ScheduleBot(LetiAPI(), AcademicCalendar(anchor))
    if args.console:
        print(commands.reply("/help"))
        while True:
            try:
                print(commands.reply(input("> ")))
            except EOFError:
                return
    else:
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            parser.exit(CONFIG_ERROR_EXIT_CODE, "Задайте TELEGRAM_BOT_TOKEN или запустите с --console.\n")
        TelegramBot(token, commands).run()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
