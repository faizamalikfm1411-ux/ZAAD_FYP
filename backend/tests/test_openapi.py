from pathlib import Path

import pytest
import yaml
from openapi_spec_validator import validate

SPEC_PATH = Path(__file__).resolve().parents[2] / "docs" / "openapi.yaml"

EXPECTED = {
    ("post", "/auth/register"),
    ("post", "/auth/login"),
    ("get", "/profile"),
    ("put", "/profile"),
    ("get", "/menu"),
    ("get", "/dishes/{id}"),
    ("get", "/rules"),
    ("post", "/allergy/check"),
    ("post", "/intake/evaluate"),
    ("post", "/intake/confirm"),
    ("get", "/intake/today"),
    ("post", "/events"),
    ("post", "/aria/message"),
    ("get", "/recommendations"),
    ("post", "/logs/fallback"),
}
UNDO = ("post", "/intake/undo")
IMPLEMENTED = {
    ("post", "/allergy/check"),
    ("post", "/intake/evaluate"),
    ("post", "/intake/confirm"),
    ("get", "/intake/today"),
}


@pytest.fixture(scope="module")
def spec():
    return yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))


def resolve(spec, obj):
    if "$ref" in obj:
        node = spec
        for part in obj["$ref"].lstrip("#/").split("/"):
            node = node[part]
        return node
    return obj


def has_example(content):
    return any("example" in m or "examples" in m for m in content.values())


def check_examples(spec, op):
    body = op.get("requestBody")
    if body:
        assert has_example(body["content"]), "no request example"
    codes = op["responses"]
    ok = [c for c in codes if c.startswith("2")]
    errs = [c for c in codes if c[0] in "45"]
    assert ok, "no success response"
    assert errs, "no error response"
    for c in ok:
        r = resolve(spec, codes[c])
        if "content" in r:
            assert has_example(r["content"]), f"no example for {c}"
    for c in errs:
        r = resolve(spec, codes[c])
        assert has_example(r["content"]), f"no example for {c}"


def test_spec_is_valid_openapi(spec):
    validate(spec)


def test_all_planned_endpoints_present(spec):
    found = {
        (m, p)
        for p, item in spec["paths"].items()
        for m in item
        if m in {"get", "post", "put", "delete"}
    }
    assert EXPECTED <= found, f"missing: {EXPECTED - found}"


@pytest.mark.parametrize("method,path", sorted(EXPECTED))
def test_each_operation_has_request_response_and_error_examples(spec, method, path):
    check_examples(spec, spec["paths"][path][method])


def test_undo_is_listed_as_proposed_not_planned(spec):
    op = spec["paths"][UNDO[1]][UNDO[0]]
    assert op["x-contract-status"] == "proposed"
    assert UNDO not in EXPECTED
    check_examples(spec, op)


def test_implemented_routes_are_marked(spec):
    for method, path in IMPLEMENTED:
        assert spec["paths"][path][method]["x-contract-status"] == "implemented"


def test_confirm_takes_idempotency_key_in_body_as_built(spec):
    op = spec["paths"]["/intake/confirm"]["post"]
    schema = resolve(spec, op["requestBody"]["content"]["application/json"]["schema"])
    assert "idempotencyKey" in schema["required"]
    assert "parameters" not in op


def test_allergy_status_values_match_implementation(spec):
    props = spec["components"]["schemas"]["AllergyCheckResponse"]["properties"]
    assert set(props["status"]["enum"]) == {"DANGER", "UNAVAILABLE", "CAUTION", "SAFE"}
    assert set(props["ingredients"]["items"]["properties"]["risk"]["enum"]) == {
        "DANGER",
        "SAFE",
    }


def test_aria_declares_three_second_limit(spec):
    assert spec["paths"]["/aria/message"]["post"]["x-response-time-limit-ms"] == 3000