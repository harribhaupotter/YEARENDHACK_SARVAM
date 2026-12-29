"""The pages around the game: home, why it exists, and the testing room."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

import config
from chupke import dashboard

router = APIRouter()
STATIC = config.ROOT / "app" / "static"


def page(name):
    return lambda: FileResponse(STATIC / name)


for _path, _name in {"/": "home.html", "/goal": "goal.html", "/tests": "tests.html", "/dashboard": "dashboard/index.html"}.items():
    router.add_api_route(_path, page(_name), methods=["GET"], include_in_schema=False)


@router.get("/api/dashboard")
def dashboard_data():
    return dashboard.build()


@router.get("/api/dashboard/clip/{cid}")
def dashboard_clip(cid: str):
    path = dashboard.audio(cid)
    if not path or not path.is_file() or config.DATA.resolve() not in path.resolve().parents:
        raise HTTPException(404, "No such clip")
    return FileResponse(path, media_type="audio/wav")
