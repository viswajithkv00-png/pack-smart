from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db_session
from app.models import User
from app.schemas.package import PackageCreate, PackagePatch, PackagePublic
from app.services import package_service, project_service

router = APIRouter(prefix="/projects/{project_id}/packages", tags=["packages"])


@router.post("", response_model=PackagePublic, status_code=status.HTTP_201_CREATED)
def create_package(
    project_id: UUID,
    payload: PackageCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> PackagePublic:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    package = package_service.create_package(session, project_id=project_id, data=payload)
    return PackagePublic.model_validate(package)


@router.get("", response_model=list[PackagePublic])
def list_packages(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> list[PackagePublic]:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    packages = package_service.list_packages(
        session, owner_id=current_user.id, project_id=project_id
    )
    return [PackagePublic.model_validate(package) for package in packages]


@router.get("/{package_id}", response_model=PackagePublic)
def get_package(
    project_id: UUID,
    package_id: UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> PackagePublic:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    package = package_service.get_package(
        session, owner_id=current_user.id, project_id=project_id, package_id=package_id
    )
    if package is None:
        raise _package_not_found()
    return PackagePublic.model_validate(package)


@router.patch("/{package_id}", response_model=PackagePublic)
def patch_package(
    project_id: UUID,
    package_id: UUID,
    payload: PackagePatch,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> PackagePublic:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    package = package_service.get_package(
        session, owner_id=current_user.id, project_id=project_id, package_id=package_id
    )
    if package is None:
        raise _package_not_found()
    if (
        "unit" in payload.model_fields_set
        and payload.unit != package.unit
        and not {"length", "width", "height"}.issubset(payload.model_fields_set)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Changing the unit requires all three dimensions in the same PATCH.",
        )
    package_service.update_package(session, package=package, data=payload)
    return PackagePublic.model_validate(package)


@router.delete("/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_package(
    project_id: UUID,
    package_id: UUID,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> Response:
    _require_owned_project(session, owner_id=current_user.id, project_id=project_id)
    package = package_service.get_package(
        session, owner_id=current_user.id, project_id=project_id, package_id=package_id
    )
    if package is None:
        raise _package_not_found()
    package_service.delete_package(session, package=package)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _require_owned_project(session: Session, *, owner_id: UUID, project_id: UUID) -> None:
    if project_service.get_owned_project(session, owner_id=owner_id, project_id=project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")


def _package_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found.")
