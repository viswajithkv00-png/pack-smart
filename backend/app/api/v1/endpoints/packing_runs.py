from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db_session
from app.models import User
from app.schemas.packing import (
    ContainerResultPublic,
    DimensionsPublic,
    PackingPlacementPublic,
    PackingRunCreate,
    PackingRunPublic,
    UnplacedPackagePublic,
)
from app.services.packing_service import PackingRequestError, create_packing_run

router = APIRouter(prefix="/projects/{project_id}/packing-runs", tags=["packing-runs"])


@router.post("", response_model=PackingRunPublic, status_code=status.HTTP_201_CREATED)
def create_run(
    project_id: UUID,
    payload: PackingRunCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> PackingRunPublic:
    try:
        run, containers, placements, unplaced = create_packing_run(
            session, owner_id=current_user.id, project_id=project_id, data=payload
        )
    except PackingRequestError as error:
        if str(error) == "Project not found.":
            raise HTTPException(status_code=404, detail="Project not found.") from error
        raise HTTPException(status_code=422, detail=str(error)) from error

    package_names = {item.item_index: item.package_name_snapshot for item in run.run_items}
    container_names = {item.container_index: item.container_name_snapshot for item in run.run_containers}
    return PackingRunPublic(
        id=run.id,
        status="completed",
        strategy=run.algorithm_name,
        total_package_instances=run.total_package_instances,
        containers_used=run.containers_used,
        execution_duration_ms=run.execution_duration_ms or 0,
        containers=[
            ContainerResultPublic(
                container_index=item.container_index,
                container_name=item.name,
                placed_count=item.placed_count,
                known_weight_total_kg=item.known_weight_total_kg,
                actual_weight_total_kg=item.actual_weight_total_kg,
                weight_validation_status=item.weight_validation_status,
            )
            for item in containers
        ],
        placements=[
            PackingPlacementPublic(
                item_index=item.item_index,
                package_name=package_names[item.item_index],
                container_index=item.container_index,
                container_name=container_names[item.container_index],
                x_mm=item.x,
                y_mm=item.y,
                z_mm=item.z,
                oriented_dimensions_mm=DimensionsPublic(
                    length=item.oriented_dimensions.length,
                    width=item.oriented_dimensions.width,
                    height=item.oriented_dimensions.height,
                ),
                orientation=item.orientation_id,
            )
            for item in placements
        ],
        unplaced_packages=[
            UnplacedPackagePublic(
                item_index=item.item_index,
                package_name=package_names[item.item_index],
                reason=item.reason.value,
            )
            for item in unplaced
        ],
        validation="passed",
    )
