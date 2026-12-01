"""In-memory database loader and report formatter."""

from textx.exceptions import TextXSemanticError
from textx.model import get_children_of_type, get_location


def _value(value):
    return value.value if hasattr(value, "value") else value


def _error(message, node):
    raise TextXSemanticError(message, **get_location(node))


class DatabaseInterpreter:
    def __init__(self, model):
        self.model = model
        self.database = {}

    def interpret(self):
        tables = get_children_of_type("Table", self.model)
        records = get_children_of_type("Record", self.model)
        self.database = {table.name: [] for table in tables}

        for record in records:
            row = {}
            for assignment in record.assignments:
                column = assignment.column
                value = _value(assignment.value)
                expected = {"int": int, "string": str, "float": float, "bool": bool}[
                    column.type
                ]
                if type(value) is not expected:
                    _error(
                        f"Type mismatch for '{record.table.name}.{column.name}'.",
                        assignment,
                    )
                if column.name in row:
                    _error(
                        f"Record for table '{record.table.name}' assigns column "
                        f"'{column.name}' more than once.",
                        assignment,
                    )
                row[column.name] = value
            for column in record.table.columns:
                if (column.is_primary or column.is_required) and column.name not in row:
                    _error(
                        f"Record for table '{record.table.name}' is missing required "
                        f"column '{column.name}'.",
                        record,
                    )
            self.database[record.table.name].append(row)

        self._validate_primary_keys(tables)
        self._validate_foreign_keys(tables)
        return self.database

    def _validate_primary_keys(self, tables):
        for table in tables:
            primary = next(column for column in table.columns if column.is_primary)
            seen = set()
            for row in self.database[table.name]:
                value = row[primary.name]
                if value in seen:
                    _error(
                        f"Duplicate primary key in table '{table.name}', column "
                        f"'{primary.name}': {value!r}.",
                        table,
                    )
                seen.add(value)

    def _validate_foreign_keys(self, tables):
        for table in tables:
            for foreign_key in table.foreign_keys:
                target_name = foreign_key.target_table.name
                target_column = foreign_key.target_column.name
                target_values = {
                    row[target_column] for row in self.database[target_name]
                }
                for row in self.database[table.name]:
                    if foreign_key.source_column.name not in row:
                        continue
                    value = row[foreign_key.source_column.name]
                    if value not in target_values:
                        _error(
                            "Foreign key violation:\n"
                            f"{table.name}.{foreign_key.source_column.name} = {value}\n"
                            f"No matching {target_name}.{target_column} found.",
                            table,
                        )

    def format_report(self):
        if not self.database:
            self.interpret()
        lines = ["Schema validation: OK"]
        lines.extend(
            f"Table {name}: {len(rows)} record(s)"
            for name, rows in self.database.items()
        )
        lines.extend(
            [
                "Primary key validation: OK",
                "Foreign key validation: OK",
                "Database loaded successfully.",
            ]
        )
        return "\n".join(lines)
