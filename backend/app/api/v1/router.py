from fastapi import APIRouter

from app.api.v1.endpoints import auth, containers, packages, packing_runs, projects

router = APIRouter()
router.include_router(auth.router)
router.include_router(projects.router)
router.include_router(containers.router)
router.include_router(packages.router)
router.include_router(packing_runs.router)
