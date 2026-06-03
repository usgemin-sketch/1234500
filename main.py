from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import Settings, load_settings
from db import Database
from keyboards import admin_review_keyboard
from states import AdminReviewForm, ApplicationForm


router = Router()
settings: Settings
db: Database


def is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


@router.message(CommandStart())
async def handle_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Привет! Этот бот принимает заявки на турнир.\n\n"
        f"Оплата на номер банка: <code>{settings.payment_bank_number}</code>\n\n"
        "Нажми /apply, чтобы отправить анкету."
    )


@router.message(Command("myid"))
async def handle_myid(message: Message) -> None:
    await message.answer(f"Твой Telegram ID: <code>{message.from_user.id}</code>")


@router.message(F.text == "/apply")
async def handle_apply(message: Message, state: FSMContext) -> None:
    if not settings.admin_ids:
        await message.answer(
            "Бот еще не настроен: админы не добавлены. Попробуй позже."
        )
        return

    pending = db.get_active_application(message.from_user.id)
    if pending:
        await message.answer(
            "У тебя уже есть заявка на проверке. Дождись решения админа."
        )
        return

    await state.set_state(ApplicationForm.waiting_brawl_nick)
    await message.answer(
        f"Оплата на номер банка: <code>{settings.payment_bank_number}</code>\n\n"
        "После оплаты отправь свой ник в Brawl Stars."
    )


@router.message(ApplicationForm.waiting_brawl_nick)
async def handle_brawl_nick(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Нужен текстовый ник. Попробуй еще раз.")
        return

    await state.update_data(brawl_nick=message.text.strip())
    await state.set_state(ApplicationForm.waiting_bank_nick)
    await message.answer("Теперь отправь ник в банке, с которого оплачивал.")


@router.message(ApplicationForm.waiting_bank_nick)
async def handle_bank_nick(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Нужен текстовый ник. Попробуй еще раз.")
        return

    await state.update_data(bank_nick=message.text.strip())
    await state.set_state(ApplicationForm.waiting_payment_photo)
    await message.answer("Теперь отправь фото или скрин подтверждения оплаты.")


@router.message(ApplicationForm.waiting_payment_photo)
async def handle_payment_photo(message: Message, state: FSMContext, bot: Bot) -> None:
    if not message.photo:
        await message.answer("Нужно именно фото или скрин. Отправь изображение.")
        return

    form_data = await state.get_data()
    largest_photo = message.photo[-1]
    user = message.from_user

    application_id = db.create_application(
        user_id=user.id,
        tg_username=user.username,
        tg_full_name=user.full_name,
        brawl_nick=form_data["brawl_nick"],
        bank_nick=form_data["bank_nick"],
        payment_photo_file_id=largest_photo.file_id,
    )

    caption = (
        f"<b>Новая заявка #{application_id}</b>\n"
        f"TG: {format_user_reference(user.username, user.id)}\n"
        f"Профиль: <a href=\"tg://user?id={user.id}\">открыть чат</a>\n"
        f"Имя: {user.full_name}\n"
        f"Brawl Stars: {escape_html(form_data['brawl_nick'])}\n"
        f"Банк: {escape_html(form_data['bank_nick'])}"
    )

    for admin_id in settings.admin_ids:
        await bot.send_photo(
            admin_id,
            photo=largest_photo.file_id,
            caption=caption,
            reply_markup=admin_review_keyboard(application_id),
        )

    await state.clear()
    await message.answer("Заявка отправлена. Как только админ проверит, бот напишет тебе.")


@router.callback_query(F.data.startswith("approve:"))
async def handle_approve(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    application_id = int(callback.data.split(":")[1])
    application = db.get_application(application_id)
    if not application:
        await callback.answer("Заявка не найдена", show_alert=True)
        return

    if application.status != "pending":
        await callback.answer("Эта заявка уже обработана", show_alert=True)
        return

    await state.set_state(AdminReviewForm.waiting_approval_message)
    await state.update_data(application_id=application_id)
    await callback.message.answer(
        "Отправь ссылку или текст, который бот должен переслать пользователю после одобрения."
    )
    await callback.answer("Жду ссылку или текст для пользователя")


@router.message(AdminReviewForm.waiting_approval_message)
async def handle_admin_approval_message(
    message: Message,
    state: FSMContext,
    bot: Bot,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        await message.answer("Нет доступа")
        return

    if not message.text:
        await message.answer("Нужен текст или ссылка. Отправь сообщением.")
        return

    data = await state.get_data()
    application_id = data.get("application_id")
    if not application_id:
        await state.clear()
        await message.answer("Не удалось найти заявку. Попробуй принять ее еще раз.")
        return

    application = db.get_application(application_id)
    if not application:
        await state.clear()
        await message.answer("Заявка не найдена.")
        return

    if application.status != "pending":
        await state.clear()
        await message.answer("Эта заявка уже обработана.")
        return

    db.update_status(application_id, "approved")
    await bot.send_message(
        application.user_id,
        f"Заявка одобрена.\n\n{message.text}",
    )
    await message.answer(
        f"Заявка #{application_id} принята. Сообщение пользователю отправлено."
    )
    await state.clear()


@router.callback_query(F.data.startswith("reject:"))
async def handle_reject(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    application_id = int(callback.data.split(":")[1])
    application = db.get_application(application_id)
    if not application:
        await callback.answer("Заявка не найдена", show_alert=True)
        return

    if application.status != "pending":
        await callback.answer("Эта заявка уже обработана", show_alert=True)
        return

    db.update_status(application_id, "rejected")
    await callback.bot.send_message(application.user_id, settings.rejected_message)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        f"Заявка #{application_id} отклонена админом {callback.from_user.full_name}."
    )
    await callback.answer("Заявка отклонена")


def format_user_reference(username: str | None, user_id: int) -> str:
    if username:
        return f"@{escape_html(username)} | <code>{user_id}</code>"
    return f"<code>{user_id}</code>"


def escape_html(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


async def main() -> None:
    global settings, db

    logging.basicConfig(level=logging.INFO)
    settings = load_settings()
    db = Database(settings.db_path)

    bot = Bot(
        settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher()
    dispatcher.include_router(router)

    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
