from app.models.user import User, Role, UserRole
from app.core.security import hash_password


def test_user_can_be_assigned_multiple_roles(session):
    user = User(email="editor.reviewer@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)

    editor_role = Role(name="editor")
    reviewer_role = Role(name="reviewer")
    session.add(editor_role)
    session.add(reviewer_role)
    session.commit()
    session.refresh(editor_role)
    session.refresh(reviewer_role)

    session.add(UserRole(user_id=user.id, role_id=editor_role.id))
    session.add(UserRole(user_id=user.id, role_id=reviewer_role.id))
    session.commit()

    role_names = {
        role.name
        for role in session.query(Role).join(UserRole).filter(UserRole.user_id == user.id).all()
    }
    assert role_names == {"editor", "reviewer"}
