"""Pydantic-модели: Vacancy, Criteria, LLMScore, RankedVacancy."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


Experience = Literal["intern", "junior", "middle", "senior", "unknown"]
Employment = Literal["full-time", "part-time", "internship", "contract", "unknown"]


class Vacancy(BaseModel):
    """Сырая вакансия из CSV/JSON. Валидация типов, нормализация enum-полей."""

    id: str
    title: str = Field(min_length=1)
    company: str = Field(min_length=1)
    location: str
    employment: Employment = "unknown"
    experience: Experience = "unknown"
    salary: str | None = None
    published_at: date
    url: HttpUrl
    description: str = ""
    requirements: str = ""

    @field_validator("employment", mode="before")
    @classmethod
    def _norm_employment(cls, v: object) -> str:
        if not v:
            return "unknown"
        s = str(v).strip().lower()
        return s if s in ("full-time", "part-time", "internship", "contract") else "unknown"

    @field_validator("experience", mode="before")
    @classmethod
    def _norm_experience(cls, v: object) -> str:
        if not v:
            return "unknown"
        s = str(v).strip().lower()
        return s if s in ("intern", "junior", "middle", "senior") else "unknown"

    @field_validator("salary", mode="before")
    @classmethod
    def _norm_salary(cls, v: object) -> str | None:
        if v is None or str(v).strip() == "":
            return None
        return str(v).strip()

    @property
    def dedup_key_url(self) -> str:
        return str(self.url).rstrip("/").lower()

    @property
    def dedup_key_title_company(self) -> str:
        return f"{self.title.strip().lower()}|{self.company.strip().lower()}"


class Criteria(BaseModel):
    """Критерии кандидата. Парсятся из criteria.md или передаются как есть."""

    raw_text: str
    target_grades: list[str] = Field(default_factory=lambda: ["intern", "junior"])
    locations_allowed: list[str] = Field(
        default_factory=lambda: ["москва", "moscow", "удал", "remote"]
    )
    max_age_days: int = 60


class LLMScore(BaseModel):
    """Результат оценки одной вакансии LLM."""

    vacancy_id: str
    score: int = Field(ge=0, le=100)
    summary: str
    pros: list[str] = Field(default_factory=list)
    cons: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    verdict: Literal["strong_match", "match", "weak_match", "skip"]


class RankedVacancy(BaseModel):
    """Вакансия + её LLM-оценка для финального отчёта."""

    vacancy: Vacancy
    score: LLMScore


class RejectedVacancy(BaseModel):
    """Вакансия, отсеянная на этапе пре-фильтра, и причина."""

    vacancy: Vacancy
    reason: str


class Strategy(BaseModel):
    """Мета-результат второго прохода LLM по топ-N: что делать кандидату.

    Этот шаг отличает наш агент от «просто LLM-классификатора»: после
    независимой оценки каждой вакансии LLM ещё раз смотрит на топ
    КОМПЛЕКСНО и даёт прикладной совет — что откликать первым и почему.
    """

    headline: str = Field(description="1 предложение — главная рекомендация")
    priority_order: list[str] = Field(
        description="ID вакансий в рекомендуемом порядке отклика (может отличаться от порядка score)"
    )
    reasoning: str = Field(description="Почему именно такой порядок и стратегия")
    portfolio_note: str = Field(
        default="",
        description="Как варианты дополняют друг друга (диверсификация по компаниям/формату)",
    )
