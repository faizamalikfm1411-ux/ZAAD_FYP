import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_PATH = REPO_ROOT / "shared" / "rules.json"
SCHEMA_PATH = REPO_ROOT / "shared" / "rules.schema.json"


class RulesValidationError(ValueError):
    pass


def _read_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def validation_errors(data) -> list[str]:
    schema = _read_json(SCHEMA_PATH)
    validator = Draft202012Validator(schema)
    return [
        f"{'/'.join(str(p) for p in e.path) or '(root)'}: {e.message}"
        for e in validator.iter_errors(data)
    ]


def load_rules(path: Path | None = None) -> dict:
    data = _read_json(path or RULES_PATH)
    errors = validation_errors(data)
    if errors:
        raise RulesValidationError("; ".join(errors))
    return data


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else RULES_PATH
    try:
        load_rules(path)
    except (RulesValidationError, json.JSONDecodeError) as e:
        print(f"INVALID: {path}\n{e}")
        return 1
    print(f"VALID: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())