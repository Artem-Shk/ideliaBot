import logging
from datetime import date

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot import database as db
from bot.charts import build_charges_chart, chart_caption
from bot.keyboards import (
    BTN_CHART,
    BTN_HELP,
    BTN_LIST,
    MENU_BUTTON_TEXTS,
    confirm_subscription_kb,
    main_menu_kb,
    reminder_kb,
)
from bot.parser import format_amount, format_date, format_schedule, parse_charge_message

router = Router()
logger = logging.getLogger(__name__)

# Временное хранилище черновиков до подтверждения: draft_id -> данные
_pending: dict[int, dict] = {}
_draft_counter = 0


def _next_draft_id() -> int:
    global _draft_counter
    _draft_counter += 1
    return _draft_counter


def _extract_text(message: Message) -> str | None:
    if message.text:
        return message.text
    if message.caption:
        return message.caption
    return None


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Привет! Я помогаю не забыть про подписки.\n\n"
        "Перешлите мне SMS или письмо о списании — я найду сумму и дату.\n"
        "За день до списания спрошу: оставить подписку или отключить.\n\n"
        "Команды:\n"
        "/list — ближайшие списания\n"
        "/chart — график списаний\n"
        "/help — подсказка\n\n"
        "Или нажмите кнопки внизу 👇",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "Как пользоваться:\n"
        "1. Перешлите SMS от банка или текст письма о подписке.\n"
        "2. Проверьте распознанные данные и нажмите «Сохранить».\n"
        "3. Перед списанием приду с вопросом.\n"
        "4. /chart — график на 6 месяцев вперёд.\n\n"
        "Пример SMS:\n"
        "«Списание 499 руб за YouTube Premium 15 числа каждого месяца»\n"
        "«Завтра спишут 199₽ за Spotify»",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("list"))
async def cmd_list(message: Message) -> None:
    if not message.from_user:
        return
    subs = await db.list_active_subscriptions(message.from_user.id)
    if not subs:
        await message.answer(
            "Пока нет сохранённых подписок. Перешлите SMS о списании.",
            reply_markup=main_menu_kb(),
        )
        return

    lines = ["📅 Ваши подписки:\n"]
    for sub in subs:
        lines.append(
            f"• {sub.service_name} — {format_amount(sub.amount, sub.currency)} "
            f"({format_schedule(sub.next_charge_date, sub.recurrence)}) [#{sub.id}]"
        )
    await message.answer("\n".join(lines), reply_markup=main_menu_kb())


@router.message(Command("chart", "график", "graph"))
async def cmd_chart(message: Message) -> None:
    if not message.from_user:
        return

    subs = await db.list_active_subscriptions(message.from_user.id)
    if not subs:
        await message.answer(
            "Пока нечего рисовать. Добавьте подписку: перешлите SMS о списании.",
            reply_markup=main_menu_kb(),
        )
        return

    wait = await message.answer("Строю график…", reply_markup=main_menu_kb())
    try:
        png = build_charges_chart(subs)
        photo = BufferedInputFile(png, filename="charges.png")
        await message.answer_photo(
            photo,
            caption=chart_caption(subs),
            reply_markup=main_menu_kb(),
        )
    except Exception:
        logger.exception("Ошибка построения графика")
        await message.answer(
            "Не удалось построить график. Попробуйте позже.",
            reply_markup=main_menu_kb(),
        )
    finally:
        await wait.delete()


@router.message(F.text.in_(MENU_BUTTON_TEXTS))
async def on_menu_button(message: Message) -> None:
    if not message.text:
        return
    if message.text == BTN_LIST:
        await cmd_list(message)
    elif message.text == BTN_CHART:
        await cmd_chart(message)
    elif message.text == BTN_HELP:
        await cmd_help(message)


@router.message(F.text | F.caption)
async def on_text_message(message: Message) -> None:
    if not message.from_user:
        return

    text = _extract_text(message)
    if not text:
        return

    if text.startswith("/"):
        return

    parsed = parse_charge_message(text)
    if not parsed:
        await message.answer(
            "Не смог разобрать списание. Пришлите текст с суммой (например, 499₽) "
            "и датой (24.05.2026). Можно переслать SMS как есть.",
            reply_markup=main_menu_kb(),
        )
        return

    draft_id = _next_draft_id()
    _pending[draft_id] = {
        "user_id": message.from_user.id,
        "service_name": parsed.service_name,
        "amount": parsed.amount,
        "currency": parsed.currency,
        "next_charge_date": parsed.charge_date,
        "recurrence": parsed.recurrence,
    }

    amount = format_amount(parsed.amount, parsed.currency)
    when = format_schedule(parsed.charge_date, parsed.recurrence)
    await message.answer(
        f"Распознал:\n"
        f"• Сервис: {parsed.service_name}\n"
        f"• Сумма: {amount}\n"
        f"• Списание: {when}\n\n"
        f"Сохранить в календарь?",
        reply_markup=confirm_subscription_kb(draft_id),
    )


@router.callback_query(F.data.startswith("confirm:"))
async def on_confirm(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return

    draft_id = int(callback.data.split(":")[1])
    draft = _pending.pop(draft_id, None)
    if not draft or draft["user_id"] != callback.from_user.id:
        await callback.answer("Черновик устарел. Перешлите сообщение снова.", show_alert=True)
        return

    sub_id = await db.add_subscription(
        user_id=draft["user_id"],
        service_name=draft["service_name"],
        amount=draft["amount"],
        currency=draft["currency"],
        next_charge_date=draft["next_charge_date"],
        recurrence=draft["recurrence"],
    )
    amount = format_amount(draft["amount"], draft["currency"])
    when = format_schedule(draft["next_charge_date"], draft["recurrence"])
    await callback.message.edit_text(
        f"✅ Сохранено: {draft['service_name']} — {amount}, {when}."
    )
    await callback.answer()


@router.callback_query(F.data.startswith("discard:"))
async def on_discard(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    draft_id = int(callback.data.split(":")[1])
    _pending.pop(draft_id, None)
    await callback.message.edit_text("Не сохранено.")
    await callback.answer()


@router.callback_query(F.data.startswith("keep:"))
async def on_keep(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return

    sub_id = int(callback.data.split(":")[1])
    sub = await db.advance_subscription(sub_id, callback.from_user.id)
    if not sub:
        await callback.answer("Подписка не найдена.", show_alert=True)
        return

    await callback.message.edit_text(
        f"Ок, оставляем {sub.service_name}. "
        f"Следующее напоминание перед {format_date(sub.next_charge_date)}."
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cancel:"))
async def on_cancel_sub(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return

    sub_id = int(callback.data.split(":")[1])
    sub = await db.get_subscription(sub_id, callback.from_user.id)
    if not sub:
        await callback.answer("Подписка не найдена.", show_alert=True)
        return

    await db.deactivate_subscription(sub_id, callback.from_user.id)
    await callback.message.edit_text(
        f"🛑 {sub.service_name} отмечена как отключённая. Напоминаний больше не будет."
    )
    await callback.answer()


@router.callback_query(F.data.startswith("skip:"))
async def on_skip(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return

    sub_id = int(callback.data.split(":")[1])
    sub = await db.advance_subscription(sub_id, callback.from_user.id)
    if not sub:
        await callback.answer("Подписка не найдена.", show_alert=True)
        return

    await callback.message.edit_text(
        f"Пропускаем этот раз. Следующий вопрос перед {format_date(sub.next_charge_date)}."
    )
    await callback.answer()
