"""Public maintenance status: GET /api/v1/maintenance -> {enabled, message}.

No login needed, so the login page and signed-out browsers can show the
maintenance screen.
"""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.maintenance.service import maintenance_state

router = APIRouter()


@router.get("")
async def maintenance_status(db: AsyncSession = Depends(get_db)):
    state = await maintenance_state(db)
    return JSONResponse(state.to_dict(), headers={"Cache-Control": "no-store"})
