from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from aiogram import F, Router, types
from aiogram.filters import Command

from ...config import settings
from ..formatting import esc

router = Router(name="admin")
PAGE = 8


def permitted(user_id):
    return settings.admin_telegram_id > 0 and user_id == settings.admin_telegram_id


def button(label, route):
    return types.InlineKeyboardButton(text=label, callback_data=f"audit:{route}")


def render(db, route):
    _, view, *args = route.split(":")
    buttons = [[button("◈ Сводка", "summary"), button("👥 Пользователи", "users:0")]]
    with db.conn() as conn:
        if view == "summary":
            row = conn.execute("""
                SELECT (SELECT count(*) FROM users) AS users,
                       (SELECT count(*) FROM search_history) AS searches,
                       (SELECT count(*) FROM job_subscriptions WHERE is_active=1) AS subscriptions,
                       count(*) AS actions, count(DISTINCT user_id) AS active,
                       count(CASE WHEN outcome='error' THEN 1 END) AS errors
                FROM usage_events WHERE occurred_at >= datetime('now','-1 day')
            """).fetchone()
            text = (
                "<b>Career Assistant · Админ-панель</b>\n\n"
                f"👥 Пользователей всего  <b>{row['users']}</b>\n"
                f"🔎 Поисков  <b>{row['searches']}</b>\n"
                f"🔔 Активных подписок  <b>{row['subscriptions']}</b>\n\n"
                "<b>За последние 24 часа</b>\n"
                f"Активных пользователей  <b>{row['active']}</b>\n"
                f"Действий  <b>{row['actions']}</b> · ошибок  <b>{row['errors']}</b>"
            )
            return text, types.InlineKeyboardMarkup(inline_keyboard=buttons)

        page = int(args[-1])
        if view == "users":
            rows = conn.execute("""
                SELECT user_id, username FROM users
                ORDER BY last_seen_at DESC,user_id DESC LIMIT 9 OFFSET ?
            """,(page*PAGE,)).fetchall()
            text = "<b>👥 Пользователи</b>\nВыбери пользователя, чтобы открыть журнал."
            base = "users"
            for row in rows[:PAGE]:
                user_id = row["user_id"]
                label = f"@{row['username']}" if row["username"] else f"ID {user_id}"
                buttons.append([button(label, f"user:{user_id}:0")])
        else:
            user_id = int(args[0])
            base = f"user:{user_id}"
            rows = conn.execute("""
                SELECT occurred_at,action,outcome,duration_ms FROM usage_events
                WHERE user_id=? AND occurred_at >= datetime('now','-30 days')
                ORDER BY id DESC LIMIT 9 OFFSET ?
            """,(user_id,page*PAGE)).fetchall()
            text = f"<b>Журнал · ID {user_id}</b>\nЗа последние 30 дней · МСК\n"
            for row in rows[:PAGE]:
                when = datetime.fromisoformat(row["occurred_at"]).replace(tzinfo=timezone.utc)
                stamp = when.astimezone(ZoneInfo("Europe/Moscow")).strftime("%d.%m %H:%M:%S")
                mark = "⚠" if row["outcome"] == "error" else "·"
                text += f"\n{mark} <code>{stamp}</code> {esc(row['action'])} · {row['duration_ms']} мс"
        if not rows:
            text += "\n\nЗаписей пока нет."
        nav = []
        if page:
            nav.append(button("‹ Назад", f"{base}:{page-1}"))
        if len(rows) > PAGE:
            nav.append(button("Дальше ›", f"{base}:{page+1}"))
        if nav:
            buttons.append(nav)
    return text, types.InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(Command("my_id"), F.chat.type == "private")
async def my_id(message: types.Message):
    await message.answer(f"Telegram ID: <code>{message.from_user.id}</code>", parse_mode="HTML")


@router.message(Command("admin"), F.chat.type == "private")
async def open_admin(message: types.Message, services: dict):
    if not permitted(message.from_user.id):
        await message.answer("Доступ к админ-панели не настроен для этого аккаунта.")
        return
    text, keyboard = render(services["db"], "audit:summary")
    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@router.callback_query(F.data.regexp(r"^audit:(summary|users:[0-9]{1,6}|user:[0-9]{1,16}:[0-9]{1,6})$"))
async def view_admin(callback: types.CallbackQuery, services: dict):
    if not (
        permitted(callback.from_user.id) and isinstance(callback.message, types.Message)
        and callback.message.chat.type == "private"
    ):
        await callback.answer("Нет доступа", show_alert=True)
        return
    text, keyboard = render(services["db"], callback.data)
    await callback.answer()
    if callback.message.html_text != text or callback.message.reply_markup != keyboard:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
