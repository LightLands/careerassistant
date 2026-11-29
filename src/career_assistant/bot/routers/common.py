from aiogram import F, Router, types
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext

from ..i18n import tr, use_language

from ...config import settings
from ..formatting import esc
from ..keyboards import MENU_ACTIONS, MENU_SECTIONS, main_keyboard, menu_text
from . import applications, cover_letters, profile, search, subscriptions

router = Router(name="common")
fallback_router = Router(name="fallback")  # подключается последним


SECTION_TEXT = {
    "home": ("<b>Career Assistant</b>", "<b>Career Assistant</b>"),
    "tracker": ("📌 <b>Мои отклики</b>", "📌 <b>Application tracker</b>"),
    "alerts": ("🔔 <b>Подписки</b>", "🔔 <b>Job alerts</b>"),
    "settings": (
        "⚙️ <b>Настройки</b>\nВыбери профиль, язык, время уведомлений или проверку источников.",
        "⚙️ <b>Settings</b>\nOpen your profile, change language or alert time, or check the sources.",
    ),
}


async def show_section(message: types.Message, section: str = "home") -> None:
    await message.answer(
        tr(*SECTION_TEXT[section]), parse_mode="HTML", reply_markup=main_keyboard(section)
    )


@router.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    name = esc(message.from_user.first_name if message.from_user else "")
    greeting = tr(f"Привет, {name}!", f"Hi, {name}!") if name else tr("Привет!", "Hi!")
    await message.answer(
        f"{tr(*SECTION_TEXT['home'])}\n\n{greeting}",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@router.message(Command("menu"))
async def show_menu(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await show_section(message)


@router.message(Command("settings"))
async def show_settings(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await show_section(message, "settings")


@router.message(Command("help"))
async def show_help(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(menu_text(), parse_mode="HTML", reply_markup=main_keyboard())


@router.message(Command("cancel"))
async def cmd_cancel(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(tr("Действие отменено.", "Action cancelled."), reply_markup=main_keyboard())


@router.message(F.text.in_(set(MENU_ACTIONS)))
async def navigate(message: types.Message, state: FSMContext, services: dict) -> None:
    action = MENU_ACTIONS[message.text]
    await state.clear()
    if action in MENU_SECTIONS:
        await show_section(message, action)
        return

    stateful = {
        "search": search.cmd_search,
        "new_alert": subscriptions.cmd_subscribe,
    }
    service_actions = {
        "saved": applications.cmd_my_vacancies,
        "stats": applications.cmd_stats,
        "my_alerts": subscriptions.cmd_my_subscriptions,
        "profile": profile.cmd_profile,
        "health": search.health,
    }
    if action in stateful:
        await stateful[action](message, state, services)
    elif action in service_actions:
        await service_actions[action](message, services)
    elif action == "letter":
        await cover_letters.start(message, state)
    elif action == "language":
        await choose_language(message)
    elif action == "hours":
        await profile.cmd_set_hour(message, CommandObject(command="set_hour"), services)


@router.message(Command("language"))
async def choose_language(message: types.Message) -> None:
    keyboard = types.InlineKeyboardMarkup(inline_keyboard=[[
        types.InlineKeyboardButton(text="English", callback_data="language_en"),
        types.InlineKeyboardButton(text="Русский", callback_data="language_ru"),
    ]])
    await message.answer("Choose your language / Выберите язык", reply_markup=keyboard)


@router.callback_query(F.data.in_({"language_en", "language_ru"}))
async def save_language(callback: types.CallbackQuery, services: dict) -> None:
    language = callback.data.removeprefix("language_")
    services["user_profile"].set_language(
        callback.from_user.id, language, settings.default_notify_hour
    )
    with use_language(language):
        confirmation = tr("Язык переключён на русский.", "Language set to English.")
        await callback.answer(confirmation)
        if isinstance(callback.message, types.Message):
            await show_section(callback.message, "settings")


@router.callback_query(F.data == "noop")
async def noop(callback: types.CallbackQuery) -> None:
    await callback.answer()


@fallback_router.callback_query(F.data.startswith(("ssrc_", "bsrc_")))
async def stale_choice(callback: types.CallbackQuery) -> None:
    await callback.answer(tr("Этот диалог уже закрыт. Начни заново: /search или /subscribe", "This conversation has ended. Start again with /search or /subscribe."),
                          show_alert=True)
