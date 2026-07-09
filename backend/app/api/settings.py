import json
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app.core.deps import require_roles
from app.db import get_session
from app.models.settings import SiteSetting

router = APIRouter(prefix="/settings", tags=["settings"])

VALID_THEMES = {"classic", "klevu", "shi"}
THEME_KEY = "public_theme"
HOSTS_KEY = "trusted_iframe_hosts"
_HOSTNAME_RE = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.[A-Za-z0-9-]{1,63})+$")


class SiteSettingsUpdate(BaseModel):
    public_theme: str | None = None
    trusted_iframe_hosts: list[str] | None = None


def get_trusted_iframe_hosts(session: Session) -> list[str]:
    setting = session.get(SiteSetting, HOSTS_KEY)
    return json.loads(setting.value) if setting else []


def _current_settings(session: Session) -> dict:
    theme = session.get(SiteSetting, THEME_KEY)
    return {
        "public_theme": theme.value if theme else "classic",
        "trusted_iframe_hosts": get_trusted_iframe_hosts(session),
    }


def _upsert(session: Session, key: str, value: str) -> None:
    setting = session.get(SiteSetting, key)
    if setting:
        setting.value = value
    else:
        setting = SiteSetting(key=key, value=value)
    session.add(setting)


@router.get("/site")
def get_site_settings(session: Session = Depends(get_session)):
    return _current_settings(session)


@router.put("/site")
def update_site_settings(
    payload: SiteSettingsUpdate,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    if payload.public_theme is not None:
        if payload.public_theme not in VALID_THEMES:
            raise HTTPException(status_code=422, detail="Invalid theme")
        _upsert(session, THEME_KEY, payload.public_theme)
    if payload.trusted_iframe_hosts is not None:
        normalized: list[str] = []
        for host in payload.trusted_iframe_hosts:
            host = host.strip().lower()
            if not _HOSTNAME_RE.match(host):
                raise HTTPException(status_code=422, detail=f"Invalid hostname: {host}")
            if host not in normalized:
                normalized.append(host)
        _upsert(session, HOSTS_KEY, json.dumps(normalized))
    session.commit()
    return _current_settings(session)
