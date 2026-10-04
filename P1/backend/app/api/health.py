import sys

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
async def health(request: Request):
    service = getattr(request.app.state, "service", None)
    pathway = service.pathway if service else None
    return {"status": "ok" if service else "starting",
            "model_version": service.runtime.version if service else None,
            "python_executable": sys.executable,
            "pathway": {"running": bool(pathway and pathway.started and not pathway.error),
                        "error": pathway.error if pathway else None,
                        "module_file": pathway.module_file if pathway else None,
                        "version": pathway.version if pathway else None,
                        "schema_available": pathway.schema_available if pathway else False}}
