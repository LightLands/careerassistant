import asyncio
import logging

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from ..i18n import tr

from ...config import settings
from ...integrations.base import SourceError
from ...models import SearchParams
from ..flow import ask_location, ask_salary, ask_tech, is_skip, parse_salary
from ..formatting import SOURCE_LABELS, params_summary, vacancy_card
from ..keyboards import main_keyboard, save_keyboard, source_keyboard
from ..source_status import source_error_text
from .subscriptions import subscribe_to_search

logger = logging.getLogger(__name__)
router = Router(name="search")
MORE_LIMIT = 5
_active_pages: set[int] = set()


class SearchStates(StatesGroup):
    source = State()
    tech = State()
    salary = State()
    location = State()
    salary_visibility = State()


@router.message(Command("search"))
async def cmd_search(message: types.Message, state: FSMContext, services: dict) -> None:
    await state.clear()
    sources = services["vacancies"].available_sources()
    if len(sources) == 1:
        await state.update_data(source=sources[0])
        await state.set_state(SearchStates.tech)
        await ask_tech(message)
        return
    await state.set_state(SearchStates.source)
    await message.answer(
        tr("🌐 <b>Где ищем?</b>", "🌐 <b>Where should I search?</b>"),
        parse_mode="HTML",
        reply_markup=source_keyboard("ssrc", sources),
    )


@router.callback_query(SearchStates.source, F.data.startswith("ssrc_"))
async def pick_source(callback: types.CallbackQuery, state: FSMContext, services: dict) -> None:
    source = callback.data.removeprefix("ssrc_")
    if source not in services["vacancies"].available_sources():
        await callback.answer(tr("Этот источник недоступен", "This source is unavailable"), show_alert=True)
        return
    await state.update_data(source=source)
    await state.set_state(SearchStates.tech)
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    await ask_tech(callback.message)


@router.message(SearchStates.tech, F.text, ~F.text.startswith("/"))
async def get_tech(message: types.Message, state: FSMContext) -> None:
    tech = message.text.strip().lower()
    if not tech or len(tech) > 100:
        await message.answer(tr("⚠️ Введи запрос покороче: одно-два слова", "⚠️ Enter a shorter query, such as a job title or technology"), reply_markup=main_keyboard())
        return
    await state.update_data(tech=tech)
    await state.set_state(SearchStates.salary)
    source = (await state.get_data())["source"]
    await ask_salary(message, source)


@router.message(SearchStates.salary, F.text, ~F.text.startswith("/"))
async def get_salary(message: types.Message, state: FSMContext) -> None:
    ok, salary = parse_salary(message.text)
    if not ok:
        await message.answer(tr("⚠️ Не понял число. Напиши, например, 150000 или «пропустить»", "⚠️ Enter a number like 150000, or type skip"),
                             reply_markup=main_keyboard())
        return
    await state.update_data(salary=salary)
    await state.set_state(SearchStates.location)
    source = (await state.get_data())["source"]
    await ask_location(message, source)


@router.message(SearchStates.location, F.text, ~F.text.startswith("/"))
async def get_location_and_search(
    message: types.Message, state: FSMContext, services: dict
) -> None:
    data = await state.get_data()
    source = data["source"]
    text = message.text.strip()

    location = None
    if not is_skip(text) and text.lower() != "worldwide":
        location = await services["vacancies"].validate_location(source, text)
        if location is None:
            await message.answer(
                tr("🤔 Не нашёл такой город. Проверь написание или напиши «пропустить».", "🤔 City not found. Check the spelling or type skip."),
                reply_markup=main_keyboard(),
            )
            return

    params = SearchParams(
        tech=data["tech"], salary=data.get("salary"), location=location, source=source
    )
    if params.source == "remoteok" and params.salary:
        await state.update_data(location=location)
        await state.set_state(SearchStates.salary_visibility)
        await message.answer(
            tr("Показывать вакансии без указанной зарплаты?", "Include jobs without listed pay?"),
            reply_markup=types.InlineKeyboardMarkup(inline_keyboard=[[
                types.InlineKeyboardButton(text=tr("Да", "Yes"), callback_data="salary_show"),
                types.InlineKeyboardButton(text=tr("Нет", "No"), callback_data="salary_hide"),
            ]]),
        )
        return
    await state.clear()
    await run_search(message, message.from_user.id, params, services)


@router.callback_query(SearchStates.salary_visibility, F.data.in_({"salary_show", "salary_hide"}))
async def pick_salary_visibility(callback: types.CallbackQuery, state: FSMContext, services: dict) -> None:
    await callback.answer()
    if not isinstance(callback.message, types.Message):
        return
    data = await state.get_data()
    await state.clear()
    await callback.message.edit_reply_markup(reply_markup=None)
    params = SearchParams(
        data["tech"], data["salary"], data.get("location"), data["source"],
        callback.data == "salary_show",
    )
    await run_search(callback.message, callback.from_user.id, params, services)


def search_actions(
    search_id: int, *, allow_subscription: bool = True, allow_more: bool = False
) -> types.InlineKeyboardMarkup:
    actions = [
        ("repeat", tr("Повторить поиск", "Repeat search")),
        ("edit", tr("Изменить фильтры", "Edit filters")),
    ]
    if allow_more:
        actions.insert(0, ("more", tr("➕ Ещё 5 вакансий", "➕ 5 more jobs")))
    if allow_subscription:
        actions.append(("subscribe", tr("Подписаться на этот запрос", "Subscribe to this search")))
    return types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text=label, callback_data=f"jobsearch:{action}:{search_id}")]
        for action, label in actions
    ])


@router.callback_query(F.data.regexp(r"^jobsearch:(more|repeat|edit|subscribe):[0-9]{1,19}$"))
async def handle_search_action(callback: types.CallbackQuery, state: FSMContext, services: dict) -> None:
    _, action, raw_id = callback.data.split(":")
    search_id = int(raw_id)
    params = services["repo"].get_search(callback.from_user.id, search_id) if search_id < 2**63 else None
    if (
        params is None or not isinstance(callback.message, types.Message)
        or params.source not in services["vacancies"].available_sources()
    ):
        await callback.answer(tr("Запусти новый /search", "Start a new /search"), show_alert=True)
        return
    await callback.answer()
    if action == "more":
        await show_more(callback.message, search_id, params, services)
    elif action == "subscribe":
        await subscribe_to_search(callback.message, callback.from_user.id, params, services)
    elif action == "edit":
        await state.clear()
        await state.update_data(source=params.source, tech=params.tech)
        await state.set_state(SearchStates.salary)
        await ask_salary(callback.message, params.source)
    else:
        await run_search(callback.message, callback.from_user.id, params, services)


@router.callback_query(F.data.in_({"salary_show", "salary_hide"}))
async def stale_salary_choice(callback: types.CallbackQuery) -> None:
    await callback.answer(tr("Запусти новый /search", "Start a new /search"), show_alert=True)


@router.message(Command("health"))
async def health(message: types.Message, services: dict) -> None:
    vacancies = services["vacancies"]
    await message.answer(tr("Проверяю API источников…", "Checking vacancy APIs…"))

    async def check(source: str) -> str:
        try:
            await asyncio.wait_for(vacancies.check_source(source), timeout=20)
        except TimeoutError:
            return tr("таймаут запроса", "request timed out")
        except SourceError as error:
            return source_error_text(error)
        return tr("API отвечает", "API responding")

    sources = vacancies.available_sources()
    results = await asyncio.gather(*(check(source) for source in sources))
    await message.answer("\n".join(
        f"{SOURCE_LABELS.get(source, source)} — {result}"
        for source, result in zip(sources, results)
    ))


async def run_search(
    message: types.Message, user_id: int, params: SearchParams, services: dict
) -> None:
    search_id = services["repo"].add_search_history(user_id, params)
    await message.answer(
        tr("🔎 <b>Ищу по параметрам:</b>\n", "🔎 <b>Search filters:</b>\n") + params_summary(params) + tr("\n\n⏳ Ищу вакансии...", "\n\n⏳ Searching for jobs..."),
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )

    try:
        vacancies = await services["vacancies"].find_and_cache(params, limit=settings.search_limit)
    except SourceError as e:
        logger.warning("Поиск %s не удался (%s): %s", params.source, e.code, e)
        await message.answer(
            f"⚠️ {source_error_text(e)}",
            reply_markup=search_actions(search_id, allow_subscription=False),
        )
        return

    if not vacancies:
        await message.answer(tr("😕 Ничего не нашёл. Попробуй убрать фильтры или изменить запрос.", "😕 No jobs found. Try removing filters or changing your query."),
                             reply_markup=search_actions(search_id))
        return

    await message.answer(tr(f"✅ Нашёл вакансий: <b>{len(vacancies)}</b>", f"✅ Jobs found: <b>{len(vacancies)}</b>"), parse_mode="HTML")
    await send_results(message, search_id, vacancies, services["repo"], offset=0)


async def show_more(message, search_id, params, services):
    if search_id in _active_pages:
        return
    _active_pages.add(search_id)
    repo = services["repo"]
    try:
        shown = repo.get_shown_vacancies(search_id)
        try:
            vacancies = await services["vacancies"].find_more_and_cache(params, shown, MORE_LIMIT)
        except SourceError as error:
            logger.warning("Дополнительный поиск не удался (%s): %s", error.code, error)
            await message.answer(f"⚠️ {source_error_text(error)}",
                                 reply_markup=search_actions(search_id, allow_more=True))
            return
        if not vacancies:
            await message.answer(
                tr("Новых вакансий по этим фильтрам пока нет.", "No more jobs match these filters."),
                reply_markup=search_actions(search_id),
            )
            return
        await send_results(message, search_id, vacancies, repo, offset=len(shown))
    finally:
        _active_pages.discard(search_id)


async def send_results(message, search_id, vacancies, repo, *, offset):
    for i, v in enumerate(vacancies, offset + 1):
        await message.answer(
            vacancy_card(v, i),
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=save_keyboard(v.id),
        )
        repo.mark_vacancy_shown(search_id, v.id)
    await message.answer(
        tr("Действия с поиском", "Search actions"),
        reply_markup=search_actions(search_id, allow_more=True),
    )
