from typing import Literal

from pydantic import BaseModel, Field, model_validator

MAX_TEXT = 20_000     # characters per text field: caps request size and therefore model cost


class SkillList(BaseModel):
    """What the model returns for skill extraction."""
    skills: list[str]


class ExtractSkillsRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT)


class ExtractSkillsResponse(BaseModel):
    skills: list[str]
    source: Literal["model", "fallback"]


class ScreenRequest(BaseModel):
    resume_text: str = Field(min_length=20, max_length=MAX_TEXT)
    job_description: str = Field(default="", max_length=MAX_TEXT)
    required: list[str] = Field(default_factory=list, max_length=20)
    min_years: int = Field(default=0, ge=0, le=40)

    @model_validator(mode="after")
    def need_requirements(self):
        self.required = [r.strip() for r in self.required if r.strip()]
        if not self.required and not self.job_description.strip():
            raise ValueError("send required skills, or a job_description to derive them from")
        return self


class ScreenResponse(BaseModel):
    prompt_version: str
    required: list[str]
    skills: list[str]
    years_experience: int
    fit: dict
    trust_score: dict
    redacted_resume: str
