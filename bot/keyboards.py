from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

BTN_LIST = "📋 Список"
BTN_CHART = "📊 График"
BTN_HELP = "❓ Помощь"

MENU_BUTTON_TEXTS = frozenset({BTN_LIST, BTN_CHART, BTN_HELP})


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=BTN_LIST),
                KeyboardButton(text=BTN_CHART),
            ],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Перешлите SMS о списании…",
    )


def confirm_subscription_kb(sub_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Сохранить", callback_data=f"confirm:{sub_id}"),
                InlineKeyboardButton(text="❌ Отмена", callback_data=f"discard:{sub_id}"),
            ]
        ]
    )


def reminder_kb(sub_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Оставить", callback_data=f"keep:{sub_id}"),
                InlineKeyboardButton(text="🛑 Отключить", callback_data=f"cancel:{sub_id}"),
            ],
            [
                InlineKeyboardButton(text="⏭ Пропустить раз", callback_data=f"skip:{sub_id}"),
            ],
        ]
    )
