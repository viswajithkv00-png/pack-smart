from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db_session
from app.models import User
from app.schemas.container import ContainerCreate, ContainerPatch, ContainerPublic
from app.services import container_service, project_service

router = APIRouter(prefix="/projects/{project_id}/containers", tags=["containers"])


@router.post("", response_model=ContainerPublic, status_code=status.HTTP_201_CREATED)
def create_container(
    project_id: UUID,
    payload: ContainerCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> ContainerPublic:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    container = container_service.create_container(session, project_id=project_id, data=payload)
    return ContainerPublic.model_validate(container)


@router.get("", response_model=list[ContainerPublic])
def list_containers(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> list[ContainerPublic]:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    containers = container_service.list_containers(
        session, owner_id=current_user.id, project_id=project_id
    )
    return [ContainerPublic.model_validate(container) for container in containers]


@router.get("/{container_id}", response_model=ContainerPublic)
def get_container(
    project_id: UUID,
    container_id: UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> ContainerPublic:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    container = container_service.get_container(
        session, owner_id=current_user.id, project_id=project_id, container_id=container_id
    )
    if container is None:
        raise _container_not_found()
    return ContainerPublic.model_validate(container)


@router.patch("/{container_id}", response_model=ContainerPublic)
def patch_container(
    project_id: UUID,
    container_id: UUID,
    payload: ContainerPatch,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> ContainerPublic:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    container = container_service.get_container(
        session, owner_id=current_user.id, project_id=project_id, container_id=container_id
    )
    if container is None:
        raise _container_not_found()
    if (
        "unit" in payload.model_fields_set
        and payload.unit != container.unit
        and not {"length", "width", "height"}.issubset(payload.model_fields_set)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Changing the unit requires all three dimensions in the same PATCH.",
        )
    container_service.update_container(session, container=container, data=payload)
    return ContainerPublic.model_validate(container)


@router.delete("/{container_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_container(
    project_id: UUID,
    container_id: UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> Response:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    container = container_service.get_container(
        session, owner_id=current_user.id, project_id=project_id, container_id=container_id
    )
    if container is None:
        raise _container_not_found()
    container_service.delete_container(session, container=container)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _require_owned_project(session: Session, *, owner_id: UUID, project_id: UUID) -> None:
    if project_service.get_owned_project(session, owner_id=owner_id, project_id=project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")


def _container_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Container not found.")
