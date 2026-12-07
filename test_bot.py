import unittest
from datetime import date, datetime, time
from unittest.mock import Mock, call

from commands import MOSCOW, ScheduleBot
from schedule import AcademicCalendar, Lesson, Timetable
from telegram_bot import TelegramBot


class BotTests(unittest.TestCase):
    def setUp(self):
        self.source = Mock()
        self.source.schedule.return_value = Timetable([
            Lesson(0, 1, time(9), time(10), "Алгебра", ()),
            Lesson(0, 2, time(9), time(10), "Физика", ()),
        ])
        self.bot = ScheduleBot(self.source, AcademicCalendar(date(2026, 9, 1)))

    def test_weekend_switches_week(self):
        for day in (5, 6):
            with self.subTest(day=day):
                answer = self.bot.reply("/tomorrow 3363/1", datetime(2026, 9, day, tzinfo=MOSCOW))
                self.assertIn("07.09.2026", answer)
                self.assertIn("Физика", answer)
                self.assertNotIn("Алгебра", answer)
                self.source.schedule.assert_called_with("3363/1")

    def test_nearest_after_only_lesson_in_cycle(self):
        self.source.schedule.return_value.lessons.pop()
        now = datetime(2026, 8, 31, 9, 1, tzinfo=MOSCOW)
        self.assertIn("14.09.2026", self.bot.reply("near_lesson 4111", now))

    def test_exact_start_and_parallel_classes(self):
        lessons = self.source.schedule.return_value.lessons
        lessons.append(Lesson(0, 3, time(9), time(10), "Практика", ()))
        now = datetime(2026, 8, 31, 9, tzinfo=MOSCOW)
        answer = self.bot.reply("near_lesson 4111", now)
        self.assertIn("Алгебра", answer)
        self.assertIn("Практика", answer)
        self.assertNotIn("Физика", answer)

    def test_invalid_input_never_queries_api(self):
        for command in ("", "monday", "all 3 4111", "/tomorrow abc"):
            self.assertTrue(self.bot.reply(command))
        self.source.schedule.assert_not_called()

    def test_telegram_replies_to_original_chat_and_confirms_update(self):
        transport = TelegramBot("test", self.bot)
        update = {"update_id": 41, "message": {"chat": {"id": 123}, "text": "/monday odd 4111"}}
        transport.call = Mock(side_effect=[[update], {}, KeyboardInterrupt()])
        with self.assertRaises(KeyboardInterrupt):
            transport.run()
        self.assertEqual(transport.call.call_args_list[1], call(
            "sendMessage", chat_id=123, text=self.bot.reply("/monday odd 4111")))
        self.assertEqual(transport.call.call_args.kwargs["offset"], 42)
