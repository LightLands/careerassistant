import logging
import re
from typing import Optional
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup

from ..models import SearchParams, Vacancy
from .base import SourceError

logger = logging.getLogger(__name__)

_US = re.compile(r"(?<!\w)(?:usa|us|u\.s\.(?:a\.)?|united states(?: of america)?|сша)(?!\w)", re.I)
_WORLDWIDE = re.compile(r"(?<!\w)(?:worldwide|world wide|anywhere|global)(?!\w)", re.I)


class RemoteOKClient:
    """Зарубежная удалённая работа. Зарплата в USD за год."""

    name = "remoteok"
    BASE_URL = "https://remoteok.com/api"

    def __init__(self, user_agent: str, session: Optional[aiohttp.ClientSession] = None):
        self._user_agent = user_agent
        self._session = session
        self._own_session = session is None

    @property
    def session(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession(
                headers={"User-Agent": self._user_agent},
                timeout=aiohttp.ClientTimeout(total=20),
            )
        return self._session

    async def search(self, params: SearchParams, limit: int = 20) -> list[Vacancy]:
        query = {"tag": params.tech.strip().lower().replace(" ", "-")}

        try:
            async with self.session.get(
                self.BASE_URL, params=query, headers={"Accept": "application/json"}
            ) as r:
                if r.status != 200:
                    raise SourceError(f"RemoteOK ответил HTTP {r.status}", code="http")
                if "application/json" not in (r.content_type or ""):
                    raise SourceError(f"RemoteOK вернул {r.content_type}")
                data = await r.json()
        except SourceError:
            raise
        except (aiohttp.ClientError, TimeoutError) as error:
            raise SourceError("RemoteOK: ошибка сети", code="network") from error
        except ValueError as error:
            raise SourceError("RemoteOK: некорректный JSON", code="response") from error

        if not isinstance(data, list):
            raise SourceError("RemoteOK вернул неожиданный формат данных")

        # data[0] — служебная запись с правилами использования API.
        # Фильтруем ДО обрезки по limit, иначе после фильтра остаётся меньше.
        parsed = [self._parse(v) for v in data if isinstance(v, dict) and v.get("id") and v.get("position")]
        return self._filter(parsed, params)[:limit]

    def _parse(self, d: dict) -> Vacancy:
        sal_min, sal_max = d.get("salary_min"), d.get("salary_max")
        if sal_min and sal_max:
            salary = f"${sal_min:,} — ${sal_max:,} / год"
        elif sal_min:
            salary = f"от ${sal_min:,} / год"
        elif sal_max:
            salary = f"до ${sal_max:,} / год"
        else:
            salary = "Не указана"

        return Vacancy(
            id=str(d.get("id", "")),
            title=d.get("position") or "Без названия",
            company=d.get("company") or "Неизвестная компания",
            salary=salary,
            salary_min=sal_min or None,
            salary_max=sal_max or None,
            location=d.get("location") or "",
            url=urljoin(self.BASE_URL, d.get("url") or "/"),
            description=self._clean_description(d.get("description", "")),
            tags=d.get("tags", []) or [],
            date=(d.get("date") or "")[:10] or None,
        )

    def _filter(self, vacancies: list[Vacancy], params: SearchParams) -> list[Vacancy]:
        result = vacancies
        if params.salary:
            result = [
                v for v in result
                if (v.salary_max and v.salary_max >= params.salary)
                or (v.salary_min and v.salary_min >= params.salary)
                or (params.include_unknown_salary and not v.salary_min and not v.salary_max)
            ]
        region = (params.location or "").strip().casefold()
        if region and not _WORLDWIDE.fullmatch(region):
            result = [
                v for v in result
                if v.location and self._matches_region(v.location, region)
            ]
        return result

    @staticmethod
    def _matches_region(location: str, region: str) -> bool:
        if _WORLDWIDE.search(location):
            return True
        if _US.fullmatch(region):
            return bool(_US.search(location))
        return region in location.casefold()

    @staticmethod
    def _clean_description(html_text: str, max_length: int = 700) -> str:
        if not html_text:
            return "Требования не указаны"
        soup = BeautifulSoup(html_text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = re.sub(r"\s+", " ", soup.get_text(separator=" ", strip=True)).strip()
        if len(text) > max_length:
            text = text[:max_length].rsplit(" ", 1)[0] + "..."
        return text or "Требования не указаны"

    async def validate_location(self, text: str) -> Optional[str]:
        return text

    async def close(self) -> None:
        if self._own_session and self._session:
            await self._session.close()
