from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app.core.deps import require_roles
from app.db import get_session
from app.models.settings import SiteSetting

router = APIRouter(prefix="/settings", tags=["settings"])

VALID_THEMES = {"classic", "klevu", "shi"}
THEME_KEY = "public_theme"


class SiteSettingsUpdate(BaseModel):
    public_theme: str


@router.get("/site")
def get_site_settings(session: Session = Depends(get_session)):
    setting = session.get(SiteSetting, THEME_KEY)
    return {"public_theme": setting.value if setting else "classic"}


@router.put("/site")
def update_site_settings(
    payload: SiteSettingsUpdate,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    if payload.public_theme not in VALID_THEMES:
        raise HTTPException(status_code=422, detail="Invalid theme")
    setting = session.get(SiteSetting, THEME_KEY)
    if setting:
        setting.value = payload.public_theme
    else:
        setting = SiteSetting(key=THEME_KEY, value=payload.public_theme)
    session.add(setting)
    session.commit()
    return {"public_theme": payload.public_theme}
