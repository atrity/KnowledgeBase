from pydantic import BaseModel, EmailStr


class CreateUserRequest(BaseModel):
    email: EmailStr
    password: str
    roles: list[str] = []


class UpdateRolesRequest(BaseModel):
    roles: list[str]


class UpdateUserRequest(BaseModel):
    email: EmailStr | None = None
    password: str | None = None
    is_active: bool | None = None
