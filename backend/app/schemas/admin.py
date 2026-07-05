from pydantic import BaseModel, EmailStr


class CreateUserRequest(BaseModel):
    email: EmailStr
    password: str
    roles: list[str] = []


class UpdateRolesRequest(BaseModel):
    roles: list[str]
