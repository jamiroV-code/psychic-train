"""Direction reads and explicit owner configuration/reading decisions."""
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from api.analytics import direction
from api.data.direction_store import HistoryError, RevisionConflict
from api.models.direction import ConfigureRequest, InputDecision, RevisionRequest

router = APIRouter(prefix='/api/direction', tags=['direction'])


@contextmanager
def _errors():
    try:
        yield
    except RevisionConflict as exc:
        raise HTTPException(409, detail=str(exc)) from exc
    except HistoryError as exc:
        raise HTTPException(503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


def _query(request: Request, allowed=frozenset()):
    if any(key not in allowed or len(request.query_params.getlist(key)) != 1 for key in request.query_params):
        raise HTTPException(422, detail='Invalid direction query')


def _json(request: Request):
    _query(request)
    if request.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'application/json':
        raise HTTPException(415, detail='Direction decisions require application/json')


@router.get('')
def get_snapshot(request: Request):
    _query(request)
    with _errors():
        return direction.snapshot()


@router.get('/history')
def get_history(request: Request, before: int | None = Query(None, ge=1), limit: int = Query(20, ge=1, le=50)):
    _query(request, frozenset({'before', 'limit'}))
    with _errors():
        return direction.history(before, limit)


@router.post('/config', dependencies=[Depends(_json)])
def configure(body: ConfigureRequest):
    with _errors():
        return direction.mutate('configure', body)


@router.post('/refresh', dependencies=[Depends(_json)])
def refresh(body: RevisionRequest):
    with _errors():
        return direction.mutate('refresh', body)


@router.post('/inputs/{input_id}/reading', dependencies=[Depends(_json)])
def decide(input_id: str, body: InputDecision):
    with _errors():
        return direction.mutate(body.action, body, input_id)
