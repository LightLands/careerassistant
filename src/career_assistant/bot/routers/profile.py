import re

from aiogram import F, Router, types
from aiogram.filters import Command, CommandObject

from ..i18n import tr

from ...config import settings
from ..formatting import esc
from ..keyboards import main_keyboard

router = Router(name="profile")

_URL_RE = re.compile(r"^https?://\S+$", re.I)


@router.message(Command("set_company"))
async def cmd_set_company(message: types.Message, command: CommandObject, services: dict) -> None:
    company = (command.args or "").strip()
    if not company:
        await message.answer(tr("⚠️ Укажи название компании:\n/set_company Яндекс", "⚠️ Enter a company name:\n/set_company Яндекс"))
        return
    services["user_profile"].update_company(message.from_user.id, company[:100])
    await message.answer(tr(f"✅ Компания: {esc(company[:100])}", f"✅ Company: {esc(company[:100])}"), parse_mode="HTML")


@router.message(Command("add_link"))
async def cmd_add_link(message: types.Message, command: CommandObject, services: dict) -> None:
    url = (command.args or "").strip()
    if not _URL_RE.match(url) or len(url) > 500:
        await message.answer(tr("⚠️ Укажи ссылку целиком:\n/add_link https://example.com", "⚠️ Enter the full link:\n/add_link https://example.com"))
        return
    services["user_profile"].add_link(message.from_user.id, url)
    await message.answer(tr("✅ Ссылка сохранена. Список: /profile", "✅ Link saved. View it with /profile"))


@router.message(Command("del_link"))
async def cmd_del_link(message: types.Message, command: CommandObject, services: dict) -> None:
    raw = (command.args or "").strip().lstrip("#")
    if not raw.isdigit():
        await message.answer(tr("⚠️ Укажи номер ссылки из /profile:\n/del_link 3", "⚠️ Enter the link number from /profile:\n/del_link 3"))
        return
    ok = services["user_profile"].delete_link(message.from_user.id, int(raw))
    await message.answer(tr("🗑 Ссылка удалена", "🗑 Link deleted") if ok else tr("❌ Нет такой ссылки", "❌ Link not found"))


@router.message(Command("set_hour"))
async def cmd_set_hour(message: types.Message, command: CommandObject, services: dict) -> None:
    raw = (command.args or "").strip()
    if not raw.isdigit() or not 0 <= int(raw) <= 23:
        current = services["user_profile"].get_settings(
            message.from_user.id, settings.default_notify_hour
        ).notify_hour
        await message.answer(
            tr("<b>Время уведомлений</b>", "<b>Notification time</b>") + f" · {esc(settings.timezone)}",
            parse_mode="HTML",
            reply_markup=hour_keyboard(message.from_user.id, current),
        )
        return
    services["user_profile"].set_notify_hour(message.from_user.id, int(raw))
    await message.answer(
        tr(f"✅ Теперь подписки приходят в {int(raw):02d}:00 ({esc(settings.timezone)})", f"✅ Job alerts will now arrive at {int(raw):02d}:00 ({esc(settings.timezone)})"),
        parse_mode="HTML",
    )


def hour_keyboard(user_id, selected):
    return types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(
            text=f"{'✓ ' if hour == selected else ''}{hour:02d}:00",
            callback_data=f"hours:{user_id}:{hour}",
        ) for hour in range(start, start + 4)]
        for start in range(0, 24, 4)
    ])


@router.callback_query(F.data.regexp(r"^hours:[0-9]{1,16}:(?:[0-9]|1[0-9]|2[0-3])$"))
async def pick_hour(callback: types.CallbackQuery, services: dict):
    _, owner, value = callback.data.split(":")
    if int(owner) != callback.from_user.id or not isinstance(callback.message, types.Message):
        await callback.answer(tr("Открой свои настройки", "Open your settings"), show_alert=True)
        return
    hour = int(value)
    services["user_profile"].set_notify_hour(callback.from_user.id, hour)
    await callback.answer(tr(f"Сохранено: {hour:02d}:00", f"Saved: {hour:02d}:00"))
    keyboard = hour_keyboard(callback.from_user.id, hour)
    if keyboard != callback.message.reply_markup:
        await callback.message.edit_reply_markup(reply_markup=keyboard)


@router.message(Command("profile"))
async def cmd_profile(message: types.Message, services: dict) -> None:
    repo = services["user_profile"]
    uid = message.from_user.id
    profile = repo.get_profile(uid)
    links = repo.get_links(uid)
    hour = repo.get_settings(uid, settings.default_notify_hour).notify_hour

    name = f"@{profile.username}" if profile and profile.username else (
        profile.first_name if profile and profile.first_name else str(uid)
    )
    lines = [
        tr("👤 <b>Твой профиль</b>\n", "👤 <b>Your profile</b>\n"),
        tr(f"Имя: {esc(name)}", f"Name: {esc(name)}"),
        tr(f"Компания: {esc(profile.company) if profile and profile.company else 'не указана'}", f"Company: {esc(profile.company) if profile and profile.company else 'Not specified'}"),
        tr(f"Уведомления: {hour:02d}:00 ({esc(settings.timezone)})\n", f"Notifications: {hour:02d}:00 ({esc(settings.timezone)})\n"),
    ]
    if links:
        lines.append(tr(f"📎 <b>Ссылки ({len(links)}):</b>", f"📎 <b>Links ({len(links)}):</b>"))
        for link in links:
            lines.append(f"#{link.id}: {esc(link.url)}")
        lines.append(tr("\nУдалить: /del_link номер", "\nDelete with /del_link number"))
    else:
        lines.append(tr("📎 Ссылок пока нет. Добавить: /add_link https://...", "📎 No links yet. Add one with /add_link https://..."))
    await message.answer(
        "\n".join(lines), parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=main_keyboard(),
    )
