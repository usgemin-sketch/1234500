from aiogram.fsm.state import State, StatesGroup


class ApplicationForm(StatesGroup):
    waiting_brawl_nick = State()
    waiting_bank_nick = State()
    waiting_payment_photo = State()


class AdminReviewForm(StatesGroup):
    waiting_approval_message = State()
