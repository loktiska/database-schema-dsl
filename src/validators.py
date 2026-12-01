"""Semantic validation for parsed schema models."""

from collections import defaultdict

from textx.exceptions import TextXSemanticError
from textx.model import get_location


def _semantic_error(message, node):
    raise TextXSemanticError(message, **get_location(node))


def process_bool_value(value):
    value.value = value.value == "true"


def process_column(column):
    modifiers = set(column.modifiers)
    column.is_primary = "primary" in modifiers
    column.is_required = "required" in modifiers
    column.is_optional = "optional" in modifiers


def _expected_type(column_type):
    return {
        "int": int,
        "string": str,
        "float": float,
        "bool": bool,
    }[column_type]


def _value_of(value):
    return value.value if hasattr(value, "value") else value


def _type_matches(value, column_type):
    return type(value) is _expected_type(column_type)


def validate_foreign_key(foreign_key):
    source = foreign_key.source_column
    target = foreign_key.target_column
    if not target.is_primary:
        _semantic_error(
            f"Foreign key target '{foreign_key.target_table.name}.{target.name}' "
            "must be a primary key.",
            foreign_key,
        )
    if source.type != target.type:
        _semantic_error(
            f"Foreign key type mismatch: "
            f"{foreign_key.target_table.name}.{target.name} is {target.type}, "
            f"but {getattr(foreign_key, 'source_column').name} is {source.type}.",
            foreign_key,
        )


def validate_record(record):
    assigned = {}
    for assignment in record.assignments:
        column = assignment.column
        if column.name in assigned:
            _semantic_error(
                f"Record for table '{record.table.name}' assigns column "
                f"'{column.name}' more than once.",
                assignment,
            )
        assigned[column.name] = assignment
        value = _value_of(assignment.value)
        if not _type_matches(value, column.type):
            _semantic_error(
                f"Type mismatch for '{record.table.name}.{column.name}': "
                f"expected {column.type}, got {type(value).__name__} ({value!r}).",
                assignment,
            )
    for column in record.table.columns:
        if (column.is_primary or column.is_required) and column.name not in assigned:
            _semantic_error(
                f"Record for table '{record.table.name}' is missing required "
                f"column '{column.name}'.",
                record,
            )


def _all_records(model):
    records = []
    for element in model.elements:
        if element.__class__.__name__ == "Record":
            records.append(element)
    return records


def validate_model(model, metamodel):
    tables = [e for e in model.elements if e.__class__.__name__ == "Table"]
    table_names = set()
    for table in tables:
        if table.name in table_names:
            _semantic_error(f"Duplicate table name '{table.name}'.", table)
        table_names.add(table.name)
        seen_columns = set()
        primary_keys = []
        for column in table.columns:
            if column.name in seen_columns:
                _semantic_error(
                    f"Duplicate column '{column.name}' in table '{table.name}'.",
                    column,
                )
            seen_columns.add(column.name)
            if column.is_required and column.is_optional:
                _semantic_error(
                    f"Column '{table.name}.{column.name}' cannot be both required "
                    "and optional.",
                    column,
                )
            if column.is_primary:
                primary_keys.append(column)
        if len(primary_keys) != 1:
            _semantic_error(
                f"Table '{table.name}' must have exactly one primary key column; "
                f"found {len(primary_keys)}.",
                table,
            )
        for foreign_key in table.foreign_keys:
            validate_foreign_key(foreign_key)

    records = _all_records(model)
    records_by_table = defaultdict(list)
    for record in records:
        validate_record(record)
        records_by_table[record.table.name].append(record)

    for table in tables:
        primary_key = next(column for column in table.columns if column.is_primary)
        values = {}
        for record in records_by_table[table.name]:
            row = {
                assignment.column.name: _value_of(assignment.value)
                for assignment in record.assignments
            }
            value = row[primary_key.name]
            if value in values:
                _semantic_error(
                    f"Duplicate primary key in table '{table.name}', column "
                    f"'{primary_key.name}': {value!r}.",
                    record,
                )
            values[value] = record

    for record in records:
        row = {
            assignment.column.name: _value_of(assignment.value)
            for assignment in record.assignments
        }
        for foreign_key in record.table.foreign_keys:
            if foreign_key.source_column.name not in row:
                continue
            source_value = row[foreign_key.source_column.name]
            target_table = foreign_key.target_table
            target_column = foreign_key.target_column
            matches = any(
                _value_of(assignment.value) == source_value
                for target_record in records_by_table[target_table.name]
                for assignment in target_record.assignments
                if assignment.column.name == target_column.name
            )
            if not matches:
                _semantic_error(
                    "Foreign key violation:\n"
                    f"{record.table.name}.{foreign_key.source_column.name} = "
                    f"{source_value}\n"
                    f"No matching {target_table.name}.{target_column.name} "
                    "found.",
                    record,
                )


def register_validators(metamodel):
    metamodel.register_obj_processors(
        {
            "BoolValue": process_bool_value,
            "Column": process_column,
        }
    )
    metamodel.register_model_processor(validate_model)
