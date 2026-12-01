"""Command-line entry point for the Database Schema DSL."""

import argparse
from pathlib import Path
import sys

from textx.exceptions import TextXSemanticError, TextXSyntaxError

from src.generator import generate_sql
from src.interpreter import DatabaseInterpreter
from src.metamodel import create_metamodel


ROOT = Path(__file__).resolve().parent


def _format_error(error, filename):
    line = getattr(error, "line", None)
    col = getattr(error, "col", None)
    if line is None or col is None:
        location = getattr(error, "location", None)
        if location:
            line = location.get("line")
            col = location.get("col")
    if line is None:
        line = 1
    if col is None:
        col = 1
    message = getattr(error, "message", str(error))
    return f"[{filename}:line {line}, col {col}] {message}"


def process_file(path, output_path=None):
    path = Path(path)
    metamodel = create_metamodel()
    model = metamodel.model_from_file(str(path))
    interpreter = DatabaseInterpreter(model)
    interpreter.interpret()
    print(interpreter.format_report())
    sql = generate_sql(model)
    destination = Path(output_path) if output_path else ROOT / "output" / f"{path.stem}.sql"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(sql, encoding="utf-8")
    print(f"SQL written to: {destination}")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Database Schema DSL interpreter")
    parser.add_argument("file", nargs="?", help="Input .db schema file")
    parser.add_argument("-o", "--output", help="SQL output path")
    args = parser.parse_args(argv)

    if args.file:
        try:
            process_file(args.file, args.output)
            return 0
        except (TextXSyntaxError, TextXSemanticError) as error:
            print(_format_error(error, args.file), file=sys.stderr)
            return 1
        except (OSError, ValueError, TypeError) as error:
            print(f"[{args.file}] {error}", file=sys.stderr)
            return 1

    examples = sorted((ROOT / "examples").glob("*.db"))
    for example in examples:
        print(f"\n=== {example.name} ===")
        try:
            process_file(example)
        except (TextXSyntaxError, TextXSemanticError) as error:
            print(_format_error(error, example.name), file=sys.stderr)
        except (OSError, ValueError, TypeError) as error:
            print(f"[{example.name}] {error}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
