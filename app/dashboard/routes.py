"""Data endpoints for the React dashboard (web/). Same paths as the static export."""
from fastapi import APIRouter, HTTPException, Request
from sqlmodel import Session

from app.dashboard import data

router = APIRouter(prefix="/data")


def _found(value):
    if value is None:
        raise HTTPException(404, "not found")
    return value


@router.get("/index.json")
def index(request: Request):
    with Session(request.app.state.engine) as s:
        return data.index_data(s)


@router.get("/experiments/{exp_id}.json")
def experiment(request: Request, exp_id: str):
    with Session(request.app.state.engine) as s:
        return _found(data.experiment_data(s, exp_id))


@router.get("/runs/{run_slug}.json")
def run(request: Request, run_slug: str):
    with Session(request.app.state.engine) as s:
        return _found(data.run_data(s, data.unslug(run_slug)))
