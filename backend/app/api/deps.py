from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.services.candidate_service import CandidateService
from app.services.run_service import RunService

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_run_service(session: SessionDep) -> RunService:
    return RunService(session)


def get_candidate_service(session: SessionDep) -> CandidateService:
    return CandidateService(session)


RunServiceDep = Annotated[RunService, Depends(get_run_service)]
CandidateServiceDep = Annotated[CandidateService, Depends(get_candidate_service)]
