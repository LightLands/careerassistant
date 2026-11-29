from .i18n import tr

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

STATUS_NAMES = {
    "saved": "📥 Сохранена",
    "applied": "📤 Отклик",
    "interview": "✅ Интервью",
    "offer": "🏆 Оффер",
    "rejected": "❌ Отказ",
}

ENGLISH_STATUS_NAMES = {
    "saved": "📥 Saved",
    "applied": "📤 Applied",
    "interview": "✅ Interview",
    "offer": "🏆 Offer",
    "rejected": "❌ Rejected",
}


def status_name(status: str) -> str:
    if status not in STATUS_NAMES:
        status = "saved"
    return tr(STATUS_NAMES[status], ENGLISH_STATUS_NAMES[status])


FLOW = ["saved", "applied", "interview", "offer"]


MENU_LABELS = {
    "home": ("🏠 Главное меню", "🏠 Main menu"),
    "search": ("🔎 Найти вакансии", "🔎 Find jobs"),
    "tracker": ("📌 Мои отклики", "📌 Application tracker"),
    "alerts": ("🔔 Подписки", "🔔 Job alerts"),
    "letter": ("✍️ Письмо", "✍️ Cover letter"),
    "settings": ("⚙️ Настройки", "⚙️ Settings"),
    "saved": ("📥 Сохранённые вакансии", "📥 Saved jobs"),
    "stats": ("📊 Статистика", "📊 Statistics"),
    "new_alert": ("➕ Новая подписка", "➕ New alert"),
    "my_alerts": ("📋 Мои подписки", "📋 My alerts"),
    "profile": ("👤 Мой профиль", "👤 My profile"),
    "language": ("🌐 Язык", "🌐 Language"),
    "health": ("🛠 Проверить источники", "🛠 Check sources"),
    "hours": ("🕒 Время уведомлений", "🕒 Alert time"),
}

MENU_SECTIONS = {
    "home": (("search",), ("tracker", "alerts"), ("letter", "settings")),
    "tracker": (("saved", "stats"), ("home",)),
    "alerts": (("new_alert", "my_alerts"), ("home",)),
    "settings": (("profile", "language"), ("hours", "health"), ("home",)),
}

MENU_ACTIONS = {
    label: action for action, labels in MENU_LABELS.items() for label in labels
}
MENU_ACTIONS.update({
    "📋 Меню": "home",
    "📋 Menu": "home",
    "⚙ Настройки": "settings",
    "⚙ Settings": "settings",
    "Настройки": "settings",
    "Settings": "settings",
    "🌐 Language / Язык": "language",
})


def main_keyboard(section: str = "home") -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=tr(*MENU_LABELS[action])) for action in row]
            for row in MENU_SECTIONS[section]
        ],
        resize_keyboard=True,
        input_field_placeholder=tr("Выбери действие или напиши сообщение", "Choose an action or type a message"),
    )


def save_keyboard(vacancy_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr("💾 Сохранить в трекер", "💾 Save to tracker"),
                    callback_data=f"save_{vacancy_id}",
                )
            ]
        ]
    )


def status_keyboard(db_id: int, current: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if current in FLOW:
        idx = FLOW.index(current)
        row = [
            InlineKeyboardButton(
                text=status_name(st),
                callback_data=f"status_{db_id}_{st}",
            )
            for st in FLOW[idx + 1:]
        ]
        if row:
            rows.append(row)

    if current != "rejected":
        rows.append(
            [
                InlineKeyboardButton(
                    text=status_name("rejected"),
                    callback_data=f"status_{db_id}_rejected",
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr("↩️ Вернуть в работу", "↩️ Move back to saved"),
                    callback_data=f"status_{db_id}_saved",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text=tr("🗑 Удалить", "🗑 Delete"), callback_data=f"delete_{db_id}"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pagination_keyboard(
    page: int, total: int, page_size: int
) -> InlineKeyboardMarkup | None:
    pages = max(1, (total + page_size - 1) // page_size)
    if pages <= 1:
        return None
    buttons: list[InlineKeyboardButton] = []
    if page > 0:
        buttons.append(
            InlineKeyboardButton(text=tr("◀ Назад", "◀ Back"), callback_data=f"vpage_{page - 1}")
        )
    buttons.append(
        InlineKeyboardButton(
            text=f"{page + 1}/{pages}", callback_data="noop"
        )
    )
    if page + 1 < pages:
        buttons.append(
            InlineKeyboardButton(
                text=tr("Вперёд ▶", "Next ▶"), callback_data=f"vpage_{page + 1}"
            )
        )
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def unsubscribe_keyboard(sub_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr("🗑 Отписаться", "🗑 Unsubscribe"), callback_data=f"unsub_{sub_id}"
                )
            ]
        ]
    )


def source_keyboard(prefix: str, sources: list[str]) -> InlineKeyboardMarkup:
    labels = {"hh": tr("🇷🇺 Россия (hh.ru)", "🇷🇺 Russia (hh.ru)"), "remoteok": tr("🌍 Зарубежная удалёнка (RemoteOK)", "🌍 International remote jobs (RemoteOK)")}
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=labels.get(s, s), callback_data=f"{prefix}_{s}")]
            for s in sources
        ]
    )


def menu_text() -> str:
    return tr("/language — язык интерфейса\n/health — проверить API\n", "/language — interface language\n/health — check APIs\n") + (
        tr(
            ("📌 <b>Команды:</b>\n\n"
        "/search — поиск вакансий\n"
        "/my_vacancies — сохранённые\n"
        "/stats — статистика откликов\n"
        "/subscribe — подписка на новые вакансии\n"
        "/my_subscriptions — мои подписки\n"
        "/cover_letter — сопроводительное письмо\n"
        "/set_hour — во сколько присылать уведомления\n"
        "/set_company — установить компанию\n"
        "/add_link — добавить ссылку\n"
        "/profile — мой профиль\n"
        "/cancel — отменить текущий диалог\n"
        "/help — помощь"),
            ("📌 <b>Commands:</b>\n\n"
        "/search — search for jobs\n"
        "/my_vacancies — saved jobs\n"
        "/stats — application statistics\n"
        "/subscribe — subscribe to new jobs\n"
        "/my_subscriptions — my subscriptions\n"
        "/cover_letter — cover letter\n"
        "/set_hour — set notification time\n"
        "/set_company — set your company\n"
        "/add_link — add a link\n"
        "/profile — my profile\n"
        "/cancel — cancel current conversation\n"
        "/help — help"),
        )
    )
