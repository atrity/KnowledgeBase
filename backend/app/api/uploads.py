from fastapi import APIRouter, Depends, UploadFile, File
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.services.storage import upload_file

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post("/image")
async def upload_image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    contents = await file.read()
    url = upload_file(contents, file.filename, file.content_type)
    return {"url": url}
