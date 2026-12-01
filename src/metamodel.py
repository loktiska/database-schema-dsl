"""textX metamodel construction."""

from pathlib import Path

from textx import metamodel_from_file

from .scoping import register_scopes
from .validators import register_validators


ROOT = Path(__file__).resolve().parent.parent


def create_metamodel():
    metamodel = metamodel_from_file(str(ROOT / "grammar" / "schema.tx"))
    register_scopes(metamodel)
    register_validators(metamodel)
    return metamodel
