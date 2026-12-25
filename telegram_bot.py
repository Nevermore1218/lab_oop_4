"""Получение сообщений Telegram методом long polling."""

import json
import logging
from http import HTTPStatus
from http.client import HTTPException
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen


TELEGRAM_API_BASE_URL = "https://api.telegram.org"
TELEGRAM_BOT_URL = TELEGRAM_API_BASE_URL + "/bot{token}/"
GET_UPDATES = "getUpdates"
SEND_MESSAGE = "sendMessage"
MESSAGE_CHUNK_SIZE = 4000
POLL_TIMEOUT_SECONDS = 30
REQUEST_TIMEOUT_SECONDS = 45
RETRY_DELAY_SECONDS = 5


def chunks(text, limit=MESSAGE_CHUNK_SIZE):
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
        self.base_url = TELEGRAM_BOT_URL.format(token=token)
        self.commands = commands

    def call(self, method, **params):
        request = Request(self.base_url + method, data=json.dumps(params).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.load(response)["result"]

    def run(self):
        offset = 0
        while True:
            try:
                updates = self.call(GET_UPDATES, offset=offset, timeout=POLL_TIMEOUT_SECONDS,
                                    allowed_updates=["message"])
                for update in updates:
                    message = update.get("message")
                    if message:
                        text = message.get("text")
                        answer = self.commands.reply(text) if text else "Отправьте текстовую команду. Справка — /help."
                        try:
                            for part in chunks(answer):
                                self.call(SEND_MESSAGE, chat_id=message["chat"]["id"], text=part)
                        except HTTPError as error:
                            if error.code not in (HTTPStatus.BAD_REQUEST, HTTPStatus.FORBIDDEN):
                                raise
                            logging.warning("Telegram отклонил сообщение (HTTP %s)", error.code)
                    offset = update["update_id"] + 1
            except HTTPError as error:
                if error.code in (HTTPStatus.UNAUTHORIZED, HTTPStatus.NOT_FOUND):
                    raise SystemExit("Проверьте TELEGRAM_BOT_TOKEN.") from None
                if error.code == HTTPStatus.CONFLICT:
                    raise SystemExit("Остановите другой экземпляр бота или отключите webhook.") from None
                delay = RETRY_DELAY_SECONDS
                if error.code == HTTPStatus.TOO_MANY_REQUESTS:
                    delay = json.load(error).get("parameters", {}).get("retry_after", delay)
                logging.warning("Telegram вернул HTTP %s. Повтор через %s с.", error.code, delay)
                sleep(delay)
            except (OSError, HTTPException, ValueError, KeyError):
                logging.warning("Нет ответа Telegram. Повтор через %s с.", RETRY_DELAY_SECONDS)
                sleep(RETRY_DELAY_SECONDS)
