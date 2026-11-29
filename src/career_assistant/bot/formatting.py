"""Оформление сообщений. Всё, что пришло из внешних источников, экранируется:
иначе символы < > & в названии вакансии ломают HTML-разметку Telegram."""
from html import escape

from .i18n import tr

from ..models import Stats, SearchParams, Subscription, Vacancy
from .keyboards import status_name

SOURCE_LABELS = {"hh": "hh.ru", "remoteok": "RemoteOK"}
SKIP_WORDS = {"пропустить", "skip", "не важно", "неважно", "-", "любой", "любая"}
MAX_MESSAGE = 4000


def esc(text) -> str:
    return escape(str(text if text is not None else ""), quote=True)


def money(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def salary_label(source: str, salary) -> str:
    if not salary:
        return tr("любая", "Any")
    return tr(f"от {money(salary)} ₽/мес", f"From {money(salary)} RUB/month") if source == "hh" else tr(f"от ${money(salary)}/год", f"от ${money(salary)}/year")


def _fit(text: str) -> str:
    return text if len(text) <= MAX_MESSAGE else text[: MAX_MESSAGE - 20] + tr("\n… (обрезано)", "\n… (truncated)")


def vacancy_card(v: Vacancy, idx: int | None = None) -> str:
    head = f"{idx}. {v.title}" if idx else v.title
    lines = [
        f"<b>{esc(head)}</b>",
        tr(f"🏢 <b>Компания:</b> {esc(v.company)}", f"🏢 <b>Company:</b> {esc(v.company)}"),
        tr(f"💰 <b>Зарплата:</b> {esc(v.salary)}", f"💰 <b>Salary:</b> {esc(v.salary)}"),
        tr(f"📍 <b>Локация:</b> {esc(v.location or '—')}", f"📍 <b>Location:</b> {esc(v.location or '—')}"),
    ]
    source = "hh.ru" if v.id.startswith("hh_") else "RemoteOK"
    lines.append(tr(f"🌐 Источник: {source}", f"🌐 Source: {source}"))
    if v.tags:
        lines.append(tr(f"🏷 <b>Теги:</b> {esc(', '.join(v.tags[:5]))}", f"🏷 <b>Tags:</b> {esc(', '.join(v.tags[:5]))}"))
    lines.append(tr(f"📅 <b>Опубликовано:</b> {esc(v.date or '—')}", f"📅 <b>Published:</b> {esc(v.date or '—')}"))
    lines.append(f"\n📋 <i>{esc(v.description[:1200])}</i>")
    lines.append(tr(f"\n🔗 <a href=\"{esc(v.url)}\">Открыть вакансию</a>", f"\n🔗 <a href=\"{esc(v.url)}\">View job</a>"))
    return _fit("\n".join(lines))


def short_card(v: Vacancy) -> str:
    return _fit(
        tr(
            (f"<b>{esc(v.title)}</b>\n🏢 {esc(v.company)}\n💰 {esc(v.salary)}\n"
        f"📍 {esc(v.location or '—')}\n🔗 <a href=\"{esc(v.url)}\">Открыть</a>"),
            (f"<b>{esc(v.title)}</b>\n🏢 {esc(v.company)}\n💰 {esc(v.salary)}\n"
        f"📍 {esc(v.location or '—')}\n🔗 <a href=\"{esc(v.url)}\">Open</a>"),
        )
    )


def saved_card(row) -> str:
    status = status_name(row["status"])
    return _fit(
        tr(
            (f"<b>{esc(row['title'])}</b>\n🏢 {esc(row['company'])}\n💰 {esc(row['salary'])}\n"
        f"📍 {esc(row['location'] or '—')}\n📊 <b>Статус:</b> {status}\n"
        f"🔗 <a href=\"{esc(row['url'])}\">Открыть</a>"),
            (f"<b>{esc(row['title'])}</b>\n🏢 {esc(row['company'])}\n💰 {esc(row['salary'])}\n"
        f"📍 {esc(row['location'] or '—')}\n📊 <b>Status:</b> {status}\n"
        f"🔗 <a href=\"{esc(row['url'])}\">Open</a>"),
        )
    )


def subscription_card(sub: Subscription) -> str:
    salary_note = tr(" (включая без зарплаты)", " (including unlisted pay)") if sub.include_unknown_salary else ""
    return (
        tr(
            (f"🔍 <b>{esc(sub.tech)}</b>\n"
        f"🌐 Источник: {SOURCE_LABELS.get(sub.source, esc(sub.source))}\n"
        f"💰 Зарплата: {salary_label(sub.source, sub.salary)}{salary_note}\n"
        f"📍 Регион: {esc(sub.location) if sub.location else 'любой'}"),
            (f"🔍 <b>{esc(sub.tech)}</b>\n"
        f"🌐 Source: {SOURCE_LABELS.get(sub.source, esc(sub.source))}\n"
        f"💰 Salary: {salary_label(sub.source, sub.salary)}\n"
        f"📍 Region: {esc(sub.location) if sub.location else 'Any'}"),
        )
    )


def params_summary(p: SearchParams) -> str:
    salary_note = tr(" (включая без зарплаты)", " (including unlisted pay)") if p.include_unknown_salary else ""
    return (
        tr(
            (f"• Источник: <b>{SOURCE_LABELS.get(p.source, esc(p.source))}</b>\n"
        f"• Запрос: <b>{esc(p.tech)}</b>\n"
        f"• Зарплата: <b>{salary_label(p.source, p.salary)}{salary_note}</b>\n"
        f"• Регион: <b>{esc(p.location) if p.location else 'любой'}</b>"),
            (f"• Source: <b>{SOURCE_LABELS.get(p.source, esc(p.source))}</b>\n"
        f"• Query: <b>{esc(p.tech)}</b>\n"
        f"• Salary: <b>{salary_label(p.source, p.salary)}</b>\n"
        f"• Region: <b>{esc(p.location) if p.location else 'Any'}</b>"),
        )
    )


def stats_text(s: Stats) -> str:
    rate = s.conversion_rate
    filled = max(0, min(10, rate // 10))
    bar = f"[{'█' * filled}{'░' * (10 - filled)}] {rate}%"
    return (
        tr(
            ("📊 <b>Твоя карьерная статистика</b>\n\n"
        f"📥 Всего в трекере: <b>{s.total}</b>\n"
        f"📤 Откликов отправлено: <b>{s.applied + s.interview + s.offer}</b>\n"
        f"✅ Приглашений на интервью: <b>{s.interview + s.offer}</b>\n"
        f"🏆 Получено офферов: <b>{s.offer}</b>\n"
        f"❌ Отказов: <b>{s.rejected}</b>\n\n"
        f"📈 <b>Конверсия отклик → интервью:</b>\n{bar}"),
            ("📊 <b>Your career statistics</b>\n\n"
        f"📥 Total tracked: <b>{s.total}</b>\n"
        f"📤 Appliedов отправлено: <b>{s.applied + s.interview + s.offer}</b>\n"
        f"✅ Interview invitations: <b>{s.interview + s.offer}</b>\n"
        f"🏆 Offers received: <b>{s.offer}</b>\n"
        f"❌ Rejectedов: <b>{s.rejected}</b>\n\n"
        f"📈 <b>Application-to-interview rate:</b>\n{bar}"),
        )
    )
