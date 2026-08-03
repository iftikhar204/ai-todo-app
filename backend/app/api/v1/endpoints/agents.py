"""Phase 3 endpoints: run the guarded todo agent and download its files."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.api.deps import AgentServiceDep
from app.core.config import settings
from app.core.errors import NotFoundError, ValidationError
from app.schemas.agent import AgentRunRequest, AgentRunResponse

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.post("/run", response_model=AgentRunResponse)
async def run_agent(payload: AgentRunRequest, service: AgentServiceDep) -> AgentRunResponse:
    return await service.run(payload)


@router.get("/files/{filename}")
async def download_agent_file(filename: str) -> FileResponse:
    if Path(filename).name != filename or not filename.endswith(".md"):
        raise ValidationError("Only generated Markdown files can be downloaded.")
    path = Path(settings.agent_output_dir).resolve() / filename
    if not path.is_file():
        raise NotFoundError(f"Generated file '{filename}' not found")
    return FileResponse(path, media_type="text/markdown", filename=filename)
