"""ANSI SQL DDL and DML generation."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from textx import get_children_of_type


ROOT = Path(__file__).resolve().parent.parent
TYPE_MAP = {
    "int": "INTEGER",
    "string": "TEXT",
    "float": "REAL",
    "bool": "BOOLEAN",
}


def _quote_identifier(identifier):
    return '"' + identifier.replace('"', '""') + '"'


def sql_literal(value):
    if type(value) is bool:
        return "TRUE" if value else "FALSE"
    if type(value) in (int, float):
        return str(value)
    if type(value) is str:
        return "'" + value.replace("'", "''") + "'"
    raise TypeError(f"Unsupported SQL literal type: {type(value).__name__}")


def topological_tables(tables):
    """Return referenced tables before tables that depend on them."""
    by_name = {table.name: table for table in tables}
    dependencies = {
        table.name: {
            foreign_key.target_table.name
            for foreign_key in table.foreign_keys
            if foreign_key.target_table.name != table.name
        }
        for table in tables
    }
    ordered = []
    ready = [table.name for table in tables if not dependencies[table.name]]
    while ready:
        name = ready.pop(0)
        ordered.append(by_name[name])
        for candidate in tables:
            if name in dependencies[candidate.name]:
                dependencies[candidate.name].remove(name)
                if not dependencies[candidate.name] and candidate not in ordered and candidate.name not in ready:
                    ready.append(candidate.name)
    if len(ordered) != len(tables):
        cycle = sorted(name for name, deps in dependencies.items() if deps)
        raise ValueError(
            "Cannot generate SQL for cyclic foreign-key dependencies: "
            + ", ".join(cycle)
        )
    return ordered


def _render_table(table):
    return {
        "name": _quote_identifier(table.name),
        "columns": [
            {
                "name": _quote_identifier(column.name),
                "type": TYPE_MAP[column.type],
                "primary": column.is_primary,
                "required": column.is_required,
            }
            for column in table.columns
        ],
        "foreign_keys": [
            {
                "column": _quote_identifier(fk.source_column.name),
                "table": _quote_identifier(fk.target_table.name),
                "target_column": _quote_identifier(fk.target_column.name),
            }
            for fk in table.foreign_keys
        ],
    }


def generate_sql(model):
    tables = get_children_of_type("Table", model)
    records = get_children_of_type("Record", model)
    ordered_tables = topological_tables(tables)
    records_by_name = {table.name: [] for table in tables}
    for record in records:
        records_by_name[record.table.name].append(
            {
                "values": [
                    {
                        "column": _quote_identifier(assignment.column.name),
                        "value": _value(assignment.value),
                    }
                    for assignment in record.assignments
                ]
            }
        )

    env = Environment(
        loader=FileSystemLoader(str(ROOT / "templates")),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=False,
        lstrip_blocks=True,
    )
    env.filters["sql_literal"] = sql_literal
    template = env.get_template("schema.sql.j2")
    return template.render(
        tables=[_render_table(table) for table in ordered_tables],
        record_groups=[
            {
                "table": _quote_identifier(table.name),
                "records": records_by_name[table.name],
            }
            for table in ordered_tables
        ],
    )


def _value(value):
    return value.value if hasattr(value, "value") else value
