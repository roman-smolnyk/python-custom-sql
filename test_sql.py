# pytest .\test_sql.py -s -x -v --durations=0
from sql import SQL

postgres = {
    "database": "oklahoma",
    "user": "postgres",
    "password": "12345",
    "host": "localhost",
}


class TestSQL:
    sql = SQL(**postgres)
    sql = SQL("test.db")

    table = "test_table"

    def test_drop_table(self):
        self.sql.table(self.table).create(name=str)
        tables = self.sql.database.tables
        assert self.table in tables
        self.sql.table(self.table).drop()
        tables = self.sql.database.tables
        assert self.table not in tables

    def test_create_table(self):
        self.sql.table(self.table).create(name=str, intnumber=int, floatnumber=float, json=dict, list=list)
        tables = self.sql.database.tables
        columns = self.sql.table.columns
        assert self.table in tables
        assert columns == {
            "primary_key": "INTEGER",
            "name": "TEXT",
            "intnumber": "INT",
            "floatnumber": "FLOAT",
            "json": "TEXT",
            "list": "TEXT",
        }

    def test_insert_args(self):
        self.sql.table(self.table).insert("Initial", 100, 1.5, {"one": 1}, [1, 2, 3])
        result = self.sql.table.select("*").where(primary_key=1).exe(1)
        assert result == (1, "Initial", 100, 1.5, {"one": 1}, [1, 2, 3])

    def test_insert_kwargs(self):
        self.sql.table(self.table).insert(
            name="Initial2", intnumber=200, floatnumber=2.5, json={"two": 2}, list=[4, 5, 6]
        )
        result = self.sql.table.select("*").where(primary_key=2).exe(1)
        assert result == (2, "Initial2", 200, 2.5, {"two": 2}, [4, 5, 6])

    def test_update_args(self):
        self.sql.table(self.table).update("Update1", 300, 3.5, {"three": 3}, [7, 8, 9]).where(primary_key=1).exe()
        result = self.sql.table.select("*").where(primary_key=1).exe(1)
        assert result == (1, "Update1", 300, 3.5, {"three": 3}, [7, 8, 9])

    def test_update_kwargs(self):
        self.sql.table(self.table).update(
            name="Update2", intnumber=400, floatnumber=4.5, json={"one": 4}, list=[10, 11, 12]
        ).where(primary_key=2).exe()
        result = self.sql.table.select("*").where(primary_key=2).exe(1)
        assert result == (2, "Update2", 400, 4.5, {"one": 4}, [10, 11, 12])

    def test_delete_row(self):
        self.sql.table(self.table).delete().where(primary_key=1).exe()
        result = self.sql.table.select("*").where(primary_key=1).exe()
        assert not result
