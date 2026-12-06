"""Read one immutable evidence generation, never fetch or mutate on request."""
from fastapi import APIRouter, HTTPException, Request

from api.analytics import htf_view
from api.data.htf_store import StoreError

router = APIRouter(prefix='/api/bitcoin-context', tags=['bitcoin-context'])


@router.get('')
def get_context(request: Request):
    if request.query_params:
        raise HTTPException(422, detail='Bitcoin Context does not accept query parameters')
    try:
        return htf_view.snapshot()
    except (StoreError, OSError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(503, detail='Private Bitcoin Context generation is unreadable; preserve the original data') from exc
