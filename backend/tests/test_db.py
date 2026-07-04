from sqlmodel import Session, select, SQLModel, Field
from app.db import engine


class _Ping(SQLModel, table=True):
    __tablename__ = "_ping_test"
    id: int | None = Field(default=None, primary_key=True)
    value: str


def test_engine_connects_and_can_create_and_query_a_table():
    SQLModel.metadata.create_all(engine, tables=[_Ping.__table__])
    with Session(engine) as session:
        session.add(_Ping(value="hello"))
        session.commit()
        result = session.exec(select(_Ping).where(_Ping.value == "hello")).first()
        assert result is not None
        assert result.value == "hello"
    _Ping.__table__.drop(engine)
