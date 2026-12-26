"""The pages around the game: home, why it exists, and the testing room."""
from fastapi import APIRouter
from fastapi.responses import FileResponse

import config

router = APIRouter()
STATIC = config.ROOT / "app" / "static"


def page(name):
    return lambda: FileResponse(STATIC / name)


for _path, _name in {"/": "home.html", "/goal": "goal.html", "/tests": "tests.html"}.items():
    router.add_api_route(_path, page(_name), methods=["GET"], include_in_schema=False)
