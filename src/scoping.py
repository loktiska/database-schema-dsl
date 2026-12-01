"""Name resolution rules for schema-local references."""

from textx.scoping import Postponed
from textx.model import get_model, get_parent_of_type


def _named_child(children, name):
    for child in children:
        if child.name == name:
            return child
    return None


def target_table_scope(obj, attr, obj_ref):
    """Resolve tables globally, postponing names not yet declared."""
    model = get_model(obj)
    table = _named_child(
        (element for element in model.elements if element.__class__.__name__ == "Table"),
        obj_ref.obj_name,
    )
    return table if table is not None else Postponed()


def source_column_scope(obj, attr, obj_ref):
    table = get_parent_of_type("Table", obj)
    return _named_child(table.columns, obj_ref.obj_name)


def target_column_scope(obj, attr, obj_ref):
    if not hasattr(obj, "target_table") or obj.target_table is None:
        return Postponed()
    return _named_child(obj.target_table.columns, obj_ref.obj_name)


def assignment_column_scope(obj, attr, obj_ref):
    record = get_parent_of_type("Record", obj)
    if not hasattr(record, "table") or record.table is None:
        return Postponed()
    return _named_child(record.table.columns, obj_ref.obj_name)


def register_scopes(metamodel):
    metamodel.register_scope_providers(
        {
            "ForeignKey.target_table": target_table_scope,
            "ForeignKey.source_column": source_column_scope,
            "ForeignKey.target_column": target_column_scope,
            "FieldAssignment.column": assignment_column_scope,
        }
    )
