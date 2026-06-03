from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


def _parse_admin_ids(raw_value: str) -> list[int]:
    admin_ids: list[int] = []
    for chunk in raw_value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        admin_ids.append(int(chunk))
    return admin_ids


@dataclass(slots=True)
class Settings:
    bot_token: str
    admin_ids: list[int]
    payment_bank_number: str
    rejected_message: str
    db_path: str


def load_settings() -> Settings:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    admin_ids_raw = os.getenv("ADMIN_IDS", "").strip()
    payment_bank_number = os.getenv(
        "PAYMENT_BANK_NUMBER",
        "5536 9177 5680 0220",
    ).strip()
    rejected_message = os.getenv(
        "REJECTED_MESSAGE",
        "Заявка отклонена. Если это ошибка, свяжись с админом.",
    ).strip()
    db_path = os.getenv("DB_PATH", "bot.db").strip() or "bot.db"

    if not bot_token:
        raise ValueError("BOT_TOKEN is not set")

    return Settings(
        bot_token=bot_token,
        admin_ids=_parse_admin_ids(admin_ids_raw) if admin_ids_raw else [],
        payment_bank_number=payment_bank_number,
        rejected_message=rejected_message,
        db_path=db_path,
    )
