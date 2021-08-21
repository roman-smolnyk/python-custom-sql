from functools import partial
from .sql import SQL
from dataclasses import dataclass, asdict


@dataclass
class Base:
    """Do not forget to add 'primary_key: int'"""

    def __call__(self, *args, **kwargs):
        if args:
            annotations = self.__class__.__dict__.get("__annotations__").copy()
            annotations = [*annotations][1:]
            for i, arg in enumerate(args):
                setattr(self, annotations[i], arg)
        if kwargs:
            for key, value in kwargs.items():
                setattr(self, key, value)
        return self


# This is example
@dataclass
class Uuser(Base):
    """id: int, name: str, data: tuple, token: str\n
    primary_key is default attribute and should be int"""

    primary_key: int
    """Also we need one unique attribute. We will get and save user using it"""
    id: int
    name: str
    data: tuple = ()
    token: str = ""


class DataSQL:
    """Saves object automaticaly\n
    To create an object without unique value select(primary_key=0)"""

    newly_created = False

    def __init__(self, _class, db_name=None, **kwargs):
        self._class = _class
        self._obj = None
        self._sql = SQL(db_name, _class.__name__, **kwargs)
        self._save_obj_on_init = False
        DataSQL._create_alter_table(self._class, self._sql)

    def init(self, *args, **kwargs):
        """select(...) is obligatory as I need to know unique value"""
        self._obj = self._class(0, *args, **kwargs)
        return self

    def select(self, **unique):
        DataSQL.newly_created = False
        class_name = self._class.__name__
        cols, data = self._sql.table(class_name).select("*").where(**unique).exe(1, columns=True)
        if cols and data:
            """converting list into tuple"""
            data = list(data)
            for i in range(len(data)):
                if isinstance(data[i], list):
                    data[i] = tuple(data[i])
            data = tuple(data)
            result = {cols[i]: data[i] for i in range(len(cols))}
            obj = self._class(**result)
        else:
            DataSQL.newly_created = True
            self._save_obj_on_init = True
            obj = self._obj
        if not obj:
            return None
        setattr(obj, "_sql", self._sql)
        setattr(obj, "_unique", unique)
        setattr(obj, "save", partial(DataSQL._save, obj))
        setattr(obj, "delete", partial(DataSQL._delete, obj))
        if self._save_obj_on_init:
            obj.primary_key = obj.save()
        return obj

    @staticmethod
    def _save(self):
        """Return lastrowid, if it is None user was updated not created"""
        lastrowid = None
        class_name = self.__class__.__name__
        DataSQL._create_alter_table(self.__class__, self._sql)
        data = self._sql.table(class_name).select("*").where(**self._unique).exe(1)
        if not data:
            data = asdict(self)
            data.pop("primary_key")
            self._sql.table(class_name).insert(**data)
            lastrowid = self._sql.table.lastrowid
        else:
            data = asdict(self)
            data.pop("primary_key")
            self._sql.table(class_name).update(**data).where(**self._unique).exe()
        for key, value in self._unique.items():
            new_unique = getattr(self, key)
            self._unique = {key: new_unique}
        return lastrowid

    @staticmethod
    def _delete(self):
        """Delete this obj in database"""
        class_name = self.__class__.__name__
        DataSQL._create_alter_table(self.__class__, self._sql)
        data = self._sql.table(class_name).select("*").where(**self._unique).exe(1)
        if data:
            self._sql.table(class_name).delete().where(**self._unique).exe()
            return True
        else:
            return False

    @staticmethod
    def _create_alter_table(_class, sql):
        class_name = _class.__name__
        annotations = _class.__dict__.get("__annotations__").copy()
        annotations["primary_key"] = "#"
        columns = []
        try:
            sql.table(class_name).select("*").exe()
            columns = list(sql.table(class_name).columns.keys())
        except Exception as e:
            sql.table._clear_attributes()
            sql.table(class_name).create(**annotations)
            return

        for key, value in annotations.items():
            if key not in columns:
                column = {key: value}
                sql.table(class_name).add_column(**column)


if __name__ == "__main__":
    sql = SQL("barakuda.db")
    sql.table("Uuser").drop()

    data = (12, 34, "sadd", {"berkut": 34})
    user = DataSQL(Uuser, "barakuda.db").init(344, "Vasya", data, "12373214jj").select(id=344)
    print(user)
    primary_key = user.save()
    print("Assigned primary key", primary_key)
    user = DataSQL(Uuser, "barakuda.db").init(id=346, name="Serra", token="123113fref", data=data).select(id=346)
    print(user)
    user(500, "Alexa", (12, 34), "123456").save()
    sql.table.select("*").print()
    user.name = "Valera"
    user.save()
    user.delete()
    sql.table.select("*").print()
