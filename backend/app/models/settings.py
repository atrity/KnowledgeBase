from sqlmodel import SQLModel, Field


class SiteSetting(SQLModel, table=True):
    __tablename__ = "site_settings"
    key: str = Field(primary_key=True)
    value: str
