try:
    import psycopg2
except Exception as e:
    pass
import logging
import sqlite3
import json
import os

logger = logging.getLogger(__name__)
logger.propagate = False # required as we want turn off duplicates of logs with global settings
logging_format = "# %(asctime)s %(levelname)+6s %(filename)s(%(lineno)s): %(message)s"
stream = logging.StreamHandler()
formatter = logging.Formatter(logging_format, "%H:%M:%S")
stream.setFormatter(formatter)
logger.addHandler(stream)
logger.setLevel(logging.INFO)

PROHIBITED_NAMES = ("user")


def json_to_dict_converter(data: tuple):
    new_data = []
    for item in data:
        new_item = None
        if isinstance(item, str):
            if "{" and "}" in item or "[" and "]" in item:
                try:
                    new_item = json.loads(item)
                except:
                    new_item = None
        if new_item:
            new_data.append(new_item)
        else:
            new_data.append(item)
    return tuple(new_data)


def json_to_dict_checker(data):
    if isinstance(data, tuple):
        new_data = json_to_dict_converter(data)
    elif isinstance(data, list):
        new_data = []
        for item in data:
            new_item = json_to_dict_converter(item)
            new_data.append(new_item)
    return new_data


def dict_to_json_checker(data):
    types = [dict, list, tuple]
    for type in types:
        if isinstance(data, type):
            return json.dumps(data)
    return data


def text_to_bool_converter(data: tuple):
    new_data = []
    for item in data:
        new_item = None
        if isinstance(item, str):
            if item == "TRUE":
                new_item = True
            elif item == "FALSE":
                new_item = False
        if isinstance(new_item, bool):
            new_data.append(new_item)
        else:
            new_data.append(item)
    return tuple(new_data)


def text_to_bool_checker(data):
    if isinstance(data, tuple):
        new_data = text_to_bool_converter(data)
    elif isinstance(data, list):
        new_data = []
        for item in data:
            new_item = text_to_bool_converter(item)
            new_data.append(new_item)
    return new_data


def bool_to_text_checker(data):
    if isinstance(data, bool):
        if data:
            return "TRUE"
        else:
            return "FALSE"
    return data


class Base:
    # fmt: off
    __slots__ = ("name", "query", "lastrowid", "_data", "_cursor", "_connection", "_columns", "_db_name", "_kwargs", "_symbol")
    # fmt: on

    def __init__(self, name: str, db_name: str, **kwargs) -> None:
        self.name = name
        self.query = ""
        self.lastrowid = None
        self._data = []
        self._cursor = None
        self._connection = None
        self._columns = []
        self._db_name = kwargs.pop("database", db_name)
        self._kwargs = kwargs

        """Using self._kwargs we detect postgres or sqlite database"""
        if self._kwargs:
            self._symbol = "%s"
        else:
            self._symbol = "?"

    def _cursor_wrapper(self):
        """Return wrapper for cursor that recieves user's function as argument\n
        User's function should have at least one parameter - cursor"""

        def wrapper(func, *args, **kwargs):
            result = func(self._cursor, *args, **kwargs)
            self._cursor.close()
            if self._kwargs:
                self._connection.autocommit = False
            self._connection.close()
            return result

        return wrapper

    def _connect(self):
        if self._kwargs:
            connection = psycopg2.connect(database=self._db_name, **self._kwargs)
        else:
            connection = sqlite3.connect(self._db_name)
        return connection

    def _exe(self, query, data=None, fetch="all", columns=False):
        logger.debug(f"_exe start")
        logger.debug(f"query = {query}")
        logger.debug(f"data = {data}")
        logger.debug(f"fetch = {fetch}")
        logger.debug(f"columns = {columns}")
        connection = self._connect()
        if self._kwargs:
            connection.autocommit = True
        cursor = connection.cursor()

        if data:
            if isinstance(data, tuple) or isinstance(data, list):
                data = tuple(data)
                cursor.execute(query, data)
            else:
                raise ValueError("Data shoud be tuple or list")
        else:
            cursor.execute(query)

        try:
            if fetch == 1:
                result = cursor.fetchone()
            elif fetch == "all":
                result = cursor.fetchall()
            elif isinstance(fetch, int):
                result = cursor.fetchmany(fetch)
            elif fetch == None:
                logger.debug(f"_exe end")
                self._connection = connection
                self._cursor = cursor
                return self._cursor_wrapper()
            else:
                raise ValueError(f"Invalid 'fetch' agrgument: '{fetch}'")
        except Exception as e:
            result = ()
        """Convert json string into dict"""
        if result:
            result = json_to_dict_checker(result)
            result = text_to_bool_checker(result)
        connection.commit()
        try:
            self._columns = [desc[0] for desc in cursor.description]
        except Exception as e:
            self._columns = []

        try:
            self.lastrowid = cursor.lastrowid
        except Exception as e:
            self.lastrowid = None

        cursor.close()
        if self._kwargs:
            connection.autocommit = False
        connection.close()

        logger.debug(f"_exe end")
        """Return columns that are equeal to the result. So if we fetched only id, columns = ["id"]"""
        if columns:
            return self._columns, result
        return result

    def __clear_attributes(self):
        """Clear attributes after each execution"""
        self.query = ""
        self._data = []

    def _check_cleared_attributes(self):
        if self.query or self._data:
            raise ValueError("You forgot to .exe()")

    def exe(self, fetch="all", columns=False):
        """fetch = "all" | "one" | 23(how many) | None : IF None returns wrapper for cursor and connection\n
        columns = False | True : IF True returns 'colums and result' ELSE returns only 'result'\n
        Obligatory everywhere except retrieving obj attributes"""
        result = self._exe(self.query, self._data, fetch, columns)
        self.__clear_attributes()
        return result


class Database(Base):
    __slots__ = ("database", "_master")

    def __init__(self, name: str, master: object, **kwargs):
        super().__init__(name, name, **kwargs)
        self.database = self
        self._master = master

    @property
    def tables(self):
        """Return all tables that exist in current database"""
        if self._kwargs:
            self.query = "SELECT table_name FROM information_schema.tables WHERE (table_schema = 'public')"
        else:
            self.query = "SELECT name FROM sqlite_master WHERE type='table'"
        result = self.exe()
        tables_list = []
        for table in result:
            tables_list.append(table[0])
        return tables_list

    def create(self):
        """sqlite3 : database_name.db\n
        postgres : database_name\n
        Do not forget to exe()"""
        if self._kwargs:
            self.query = f"CREATE DATABASE {self.name}"
        else:
            """database.db or ~/path/to/database.db"""
            sqlite3.connect(self.name)
        self._db_name = self.name
        self._master.table._db_name = self.name
        return self

    def drop(self):
        """Do not forget to exe()"""
        if self._kwargs:
            self.query = f"DROP DATABASE IF EXISTS {self.name}"
        else:
            os.remove(self.name)
        return self

    def __call__(self, name: str = ""):
        self._check_cleared_attributes()
        if name:
            self.name = name
        return self


class Table(Base):
    __slots__ = ("table", "_master")

    def __init__(self, name: str, db_name: str, master, **kwargs):
        super().__init__(name, db_name, **kwargs)
        self.table = self
        self._master = master

    @property
    def columns(self):
        """Return all columns that exist in current table"""
        self.query = f"Select * FROM {self.name}"
        self.exe()
        return self._columns
    
    @property
    def columns_type(self):
        """Return all columns and their types"""
        if self._kwargs:
            query = f"SELECT column_name, data_type FROM information_schema.columns WHERE table_name = '{self.name}'"
            result = self._exe(query)
            result = {i[0]:i[1] for i in result}
            for key, value in result.items():
                if key == "primary_key":
                    result[key] = value.upper()
                    continue
                if value == "integer":
                    result[key] = "INT"
                elif value == "double precision":
                    result[key] = "FLOAT"
                else:
                    result[key] = value.upper()
        else:
            query = f"PRAGMA TABLE_INFO({self.name})"
            result = self._exe(query)
            result = {i[1]:i[2] for i in result}
        
        return result

    @property
    def rowcount(self):
        """Return amount of rows in current table"""
        self.query = f"Select * FROM {self.name}"
        result = self.exe()
        return len(result)

    def create(self, **columns):
        """create(id="#", name=str, number=int ...)\n
        \# - primary key (no need to add it as table always has one default first column 'primary_key')\n
        Do not forget to exe()"""
        name_type = ""
        columns = {**{"primary_key": "#"}, **columns}
        for key, value in columns.items():
            data_type = self._get_data_type(value)
            name_type += key + " " + data_type + ", "
        name_type = name_type[:-2]
        self.query = f"CREATE TABLE IF NOT EXISTS {self.name} ({name_type})"
        return self

    def drop(self):
        """Do not forget to exe()"""
        self.query = f"DROP TABLE IF EXISTS {self.name}"
        return self

    def rename(self, name):
        self.query = f"ALTER TABLE {self.name} RENAME TO {name}"
        self.name = name
        return self

    def add_column(self, **column):
        """add_column(score=float)"""
        for name, value in column.items():
            data_type = self._get_data_type(value)
            self.query = f"ALTER TABLE {self.name} ADD COLUMN {name} {data_type}"
        return self

    def insert(self, *args, **kwargs):
        """insert(789, "Roman", {"dict": True} ...) or insert(id=789, name="Roman" ...)\n
        Insert via **kwargs is faster as I don't need parse column names"""
        column_names, symbols, updater = self._process_args_kwargs(*args, **kwargs)
        self.query = f"INSERT INTO {self.name} ({', '.join(column_names)}) VALUES ({', '.join(symbols)})"
        return self

    def update(self, *args, **kwargs):
        """update(789, "Roman", {"dict": True} ...) or update(id=789, name="Roman" ...)\n
        Update via **kwargs is faster as I don't need parse column names"""
        column_names, symbols, updater = self._process_args_kwargs(*args, **kwargs)
        self.query = f"UPDATE {self.name} SET " + ", ".join(updater)
        return self

    def _process_args_kwargs(self, *args, **kwargs):
        if args and kwargs:
            raise ValueError("Arguments should be olny **args or only **kwargs")
        column_names = []
        symbols = []
        updater = []
        if args:
            column_names = self.columns[1:]
            for column in column_names:  # update
                item = f"{column} = " + self._symbol  # update
                updater.append(item)  # update
            for value in args:
                value = dict_to_json_checker(value)
                value = bool_to_text_checker(value)
                symbols.append(self._symbol)
                self._data.append(value)
        elif kwargs:
            for key, value in kwargs.items():
                item = f"{key} = " + self._symbol  # update
                updater.append(item)  # update
                column_names.append(key)
                symbols.append(self._symbol)
                value = dict_to_json_checker(value)
                value = bool_to_text_checker(value)
                self._data.append(value)
        return column_names, symbols, updater

    def select(self, *args):
        """select("id", "name") or select("*")"""
        self.query = f"SELECT {', '.join(args)} FROM {self.name}"
        return self

    def delete(self):
        """Delete row"""
        self.query = f"DELETE FROM {self.table.name}"
        return self

    def where(self, __operator="=", **item):
        """where(score=34) or where("<", score=34) : where score < 34\n
        __operator : '=' '>=' '<' ..."""
        self._build_condition(__operator, "WHERE", **item)
        return self

    def and_(self, __operator="=", **item):
        self._build_condition(__operator, "AND", **item)
        return self

    def or_(self, __operator="=", **item):
        self._build_condition(__operator, "OR", **item)
        return self

    def _build_condition(self, __operator, __logic, **item):
        for key, value in item.items():
            condition = f"{key} {__operator} {self._symbol}"
            self._data.append(value)
            self.query += f" {__logic} {condition}"

    def print(self):
        """exe query and print prettified result"""
        columns, result = self.exe(columns=True)
        if not result:
            print(None)

        print(self._master.prettify(columns, result))

    def _get_data_type(self, data):
        """Convert python data type to sql data type"""
        if data == "#":
            if self._kwargs:
                data_type = "SERIAL PRIMARY KEY"
            else:
                data_type = "INTEGER PRIMARY KEY"
        elif data == str:
            data_type = "TEXT"
        elif data == int:
            data_type = "INT"
        elif data == float:
            data_type = "FLOAT"
        elif data == bool:
            data_type = "TEXT"
        elif data == dict or data == list or data == tuple:
            data_type = "TEXT"
        elif data == bytes:
            data_type = "BLOB"
        else:
            data_type = data

        return data_type

    def __call__(self, name: str = None):
        self._check_cleared_attributes()
        if name:
            self.name = name
        return self


class SQL:
    __slots__ = ("table", "database")

    def __init__(self, db_name=None, tb_name=None, **kwargs) -> None:
        self.table = Table(tb_name, db_name, self, **kwargs)
        self.database = Database(db_name, self, **kwargs)

    def exe(self, query, data=None, fetch="all", columns=False):
        """Raw sql query"""
        return self.database._exe(query, data, fetch, columns)

    def prettify(self, columns, result):
        """Prettify query result"""
        adjust = []
        for column in columns:
            column = "#" if column == "primary_key" else column
            adjust.append(len(column))

        for item in result:
            for i, cell in enumerate(item):
                maxlen = len(str(cell))
                adjust[i] = maxlen if maxlen > adjust[i] else adjust[i]

        prettified = ""
        for i, column in enumerate(columns):
            column = "#" if column == "primary_key" else column
            prettified += column.ljust(adjust[i]) + "  "
        prettified += "\n\n"

        for item in result:
            for i, cell in enumerate(item):
                cell = str(cell)
                prettified += cell.ljust(adjust[i]) + "  "
            prettified += "\n"
        return prettified


if __name__ == "__main__":
    """
    postgres = {
        "database": "oklahoma",
        "user": "postgres",
        "password": "12345",
        "host": "localhost",
    }

    sql = SQL(tb_name="rabbit", **postgres)

    sql = SQL("oklahoma.db")
    sql.database("berino.db").create().exe()
    sql.table("user").create(name=str, stack=int, score=float).exe()
    sql.table.insert("Vetila", 999, 34.1).exe()
    sql.table.insert(name="Hemel", stack=861, score=0.3).exe()
    print(sql.table.columns)
    print(sql.database.tables)
    sql.table.update(stack=1375).where(name="Hemel").and_("<", score=0.5).exe()
    sql.table.update("Burito", 300, 978.7).where(score=34.1).exe()
    cols, result = sql.table.select("name").where(stack=1375).or_(name="Hemel").exe("one", columns=True)
    print(cols, result)
    sql.table.select("*").print()
    cols, result = sql.table.select("*").exe(columns=True)
    print(sql.prettify(cols, result))
    ...
    """
    postgres = {
        "database": "oklahoma",
        "user": "postgres",
        "password": "12345",
        "host": "localhost",
    }

    sql = SQL(**postgres)
    # x = sql.exe("SELECT * FROM pg_catalog.pg_tables;", columns=True)
    x = sql.exe("SELECT table_name FROM information_schema.tables WHERE (table_schema = 'public')")
    x = [i[0] for i in x]
    logger.info(f"{x}")
    # x = sql.table._symbol
    # print(x)
    # x = sql.table("userr").create(name=str).exe()
    # print(x)