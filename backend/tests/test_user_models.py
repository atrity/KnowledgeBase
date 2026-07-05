from sqlmodel import select
from app.models.user import User, Role, UserRole
from app.core.security import hash_password


def _get_or_create_role(session, name):
    role = session.exec(select(Role).where(Role.name == name)).first()
    if not role:
        role = Role(name=name)
        session.add(role)
        session.commit()
        session.refresh(role)
    return role


def test_user_can_be_assigned_multiple_roles(session):
    user = User(email="editor.reviewer@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)

    editor_role = _get_or_create_role(session, "editor")
    reviewer_role = _get_or_create_role(session, "reviewer")

    session.add(UserRole(user_id=user.id, role_id=editor_role.id))
    session.add(UserRole(user_id=user.id, role_id=reviewer_role.id))
    session.commit()

    role_names = {
        role.name
        for role in session.query(Role).join(UserRole).filter(UserRole.user_id == user.id).all()
    }
    assert role_names == {"editor", "reviewer"}
