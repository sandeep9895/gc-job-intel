"""FastAPI demo: skill extraction and explainable candidate screening on SYNTHETIC data.

Endpoints: GET /health, POST /extract-skills, POST /screen.
Request bodies are never logged. Authentication is handled by Cloud Run IAM, not by this app.
"""
import os
import sys

from fastapi import FastAPI, HTTPException

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # lets `uvicorn demo.app:app` find siblings

import prompts  # noqa: E402
import service  # noqa: E402
from providers import ProviderError, default_provider  # noqa: E402
from schemas import (  # noqa: E402
    ExtractSkillsRequest,
    ExtractSkillsResponse,
    ScreenRequest,
    ScreenResponse,
)


def create_app(provider=None):
    app = FastAPI(title="gc-job-intel demo", version="0.1.0")
    state = {"provider": provider}

    def get_provider():
        if state["provider"] is None:
            state["provider"] = default_provider()
        return state["provider"]

    @app.get("/health")
    def health():
        return {"status": "ok", "prompt_version": os.environ.get("PROMPT_VERSION", "v1"),
                "prompt_versions": prompts.available_versions()}

    @app.post("/extract-skills", response_model=ExtractSkillsResponse)
    def extract_skills(req: ExtractSkillsRequest):
        skills, source = service.extract_skills(get_provider(), req.text)
        return {"skills": skills, "source": source}

    @app.post("/screen", response_model=ScreenResponse)
    def screen(req: ScreenRequest):
        try:
            return service.screen(get_provider(), req.resume_text, req.job_description,
                                  req.required, req.min_years)
        except ProviderError:
            raise HTTPException(status_code=502, detail="The model call failed. Try again.") from None
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from None

    return app


app = create_app()
