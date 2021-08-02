# pytest .\test_dataclass_sql.py -s -x -v --durations=0
from sql import SQL, DataSQL, Uuser, Base
from dataclasses import dataclass

database = {
    "database": "oklahoma",
    "user": "postgres",
    "password": "12345",
    "host": "localhost",
}

database = {"db_name": "test.db"}


@dataclass
class Uuser2(Base):
    """id: int, name: str, data: tuple, token: str\n
    primary_key is default attribute and should be int"""

    primary_key: int
    """Also we need one unique attribute. We will get and save user using it"""
    id: int
    name: str
    data: tuple = ()
    token: str = ""
    score: float = 1.1


class TestDataSQL:
    sql = SQL(**database)
    table = "Uuser"

    def test_drop_table(self):
        self.sql.table(self.table).drop()
        tables = self.sql.database.tables
        assert self.table not in tables

    def test_create_obj(self):
        user = DataSQL(Uuser, **database).init(1, "Vasya", (1, 2, 3), "qwerty1").select(id=1)
        assert user.id == 1
        assert user.name == "Vasya"
        assert user.data == (1, 2, 3)
        assert user.token == "qwerty1"
        result = self.sql.table(self.table).select("*").where(id=1).exe()
        assert result == [(1, 1, "Vasya", [1, 2, 3], "qwerty1")]

    def test_change_and_update_obj(self):
        user = DataSQL(Uuser, **database).select(id=1)
        assert user.id == 1
        assert user.name == "Vasya"
        assert user.data == (1, 2, 3)
        assert user.token == "qwerty1"
        user.name = "Kolya"
        user.save()
        result = self.sql.table(self.table).select("*").where(id=1).exe()
        assert result == [(1, 1, "Kolya", [1, 2, 3], "qwerty1")]
        user(2, "Mariya", (4, 5, 6)).save()
        result = self.sql.table(self.table).select("*").exe()
        assert result == [(1, 2, "Mariya", [4, 5, 6], "qwerty1")]

    def test_delete_obj(self):
        user = DataSQL(Uuser, **database).select(id=2)
        user.delete()
        result = self.sql.table(self.table).select("*").where(id=1).exe()
        assert not result

    def test_create_multiple_objs(self):
        for i in range(10):
            user = DataSQL(Uuser, **database).init(1, "Vasya", (1, 2, 3), "qwerty1").select(primary_key=0)
        result = self.sql.table(self.table).select("*").exe()
        assert len(result) == 10
