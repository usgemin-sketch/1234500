from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def admin_review_keyboard(application_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Принять",
                    callback_data=f"approve:{application_id}",
                ),
                InlineKeyboardButton(
                    text="Отклонить",
                    callback_data=f"reject:{application_id}",
                ),
            ]
        ]
    )
