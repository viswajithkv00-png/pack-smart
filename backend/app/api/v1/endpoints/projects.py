from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db_session
from app.models import User
from app.schemas.project import ProjectCreate, ProjectPatch, ProjectPublic
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectPublic, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> ProjectPublic:
    project = project_service.create_project(session, owner_id=current_user.id, data=payload)
    return ProjectPublic.model_validate(project)


@router.get("", response_model=list[ProjectPublic])
def list_projects(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> list[ProjectPublic]:
    projects = project_service.list_projects(session, owner_id=current_user.id)
    return [ProjectPublic.model_validate(project) for project in projects]


@router.get("/{project_id}", response_model=ProjectPublic)
def get_project(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> ProjectPublic:
    project = project_service.get_owned_project(
        session, owner_id=current_user.id, project_id=project_id
    )
    if project is None:
        raise _project_not_found()
    return ProjectPublic.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectPublic)
def patch_project(
    project_id: UUID,
    payload: ProjectPatch,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> ProjectPublic:
    project = project_service.get_owned_project(
        session, owner_id=current_user.id, project_id=project_id
    )
    if project is None:
        raise _project_not_found()
    project_service.update_project(session, project=project, data=payload)
    return ProjectPublic.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> Response:
    project = project_service.get_owned_project(
        session, owner_id=current_user.id, project_id=project_id
    )
    if project is None:
        raise _project_not_found()
    project_service.delete_project(session, project=project)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _project_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
