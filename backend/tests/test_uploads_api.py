import io
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlmodel import select
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _editor(session):
    user = User(email="uploader@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = session.exec(select(Role).where(Role.name == "editor")).first()
    if not role:
        role = Role(name="editor")
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def test_upload_image_returns_url(session):
    editor = _editor(session)
    client = _client(session)
    with patch("app.api.uploads.upload_file", return_value="https://minio.local/bucket/abc.png"):
        response = client.post(
            "/uploads/image",
            files={"file": ("test.png", io.BytesIO(b"fake-image-bytes"), "image/png")},
            headers={"Authorization": f"Bearer {create_access_token(editor.id)}"},
        )
    assert response.status_code == 200
    assert response.json()["url"] == "https://minio.local/bucket/abc.png"
    app.dependency_overrides.clear()


def test_upload_video_returns_url(session):
    editor = _editor(session)
    client = _client(session)
    with patch("app.api.uploads.upload_file", return_value="https://minio.local/bucket/v.mp4"):
        response = client.post(
            "/uploads/video",
            files={"file": ("v.mp4", io.BytesIO(b"fake-video-bytes"), "video/mp4")},
            headers={"Authorization": f"Bearer {create_access_token(editor.id)}"},
        )
    assert response.status_code == 200
    assert response.json()["url"] == "https://minio.local/bucket/v.mp4"
    app.dependency_overrides.clear()


def test_upload_video_rejects_non_video_content_type(session):
    editor = _editor(session)
    client = _client(session)
    response = client.post(
        "/uploads/video",
        files={"file": ("x.png", io.BytesIO(b"fake"), "image/png")},
        headers={"Authorization": f"Bearer {create_access_token(editor.id)}"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Only video files are accepted"
    app.dependency_overrides.clear()
