"""Получение сообщений Telegram методом long polling."""

import json
import logging
from http.client import HTTPException
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def chunks(text, limit=4000):
    while len(text) > limit:
        end = text.rfind("\n", 0, limit + 1)
        if end <= 0:
            end = limit
        yield text[:end]
        text = text[end:].lstrip("\n")
    if text:
        yield text


class TelegramBot:
    def __init__(self, token, commands):
        self.base_url = f"https://api.telegram.org/bot{token}/"
        self.commands = commands

    def call(self, method, **params):
        request = Request(self.base_url + method, data=json.dumps(params).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=45) as response:
            return json.load(response)["result"]

    def run(self):
        offset = 0
        while True:
            try:
                updates = self.call("getUpdates", offset=offset, timeout=30,
                                    allowed_updates=["message"])
                for update in updates:
                    message = update.get("message")
                    if message:
                        text = message.get("text")
                        answer = self.commands.reply(text) if text else "Отправьте текстовую команду. Справка — /help."
                        try:
                            for part in chunks(answer):
                                self.call("sendMessage", chat_id=message["chat"]["id"], text=part)
                        except HTTPError as error:
                            if error.code not in (400, 403):
                                raise
                            logging.warning("Telegram отклонил сообщение (HTTP %s)", error.code)
                    offset = update["update_id"] + 1
            except HTTPError as error:
                if error.code in (401, 404):
                    raise SystemExit("Проверьте TELEGRAM_BOT_TOKEN.") from None
                if error.code == 409:
                    raise SystemExit("Остановите другой экземпляр бота или отключите webhook.") from None
                delay = 5
                if error.code == 429:
                    delay = json.load(error).get("parameters", {}).get("retry_after", delay)
                logging.warning("Telegram вернул HTTP %s. Повтор через %s с.", error.code, delay)
                sleep(delay)
            except (OSError, HTTPException, ValueError, KeyError):
                logging.warning("Нет ответа Telegram. Повтор через 5 с.")
                sleep(5)
