import json
import re
from pathlib import Path

from api.main import create_app

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs/contracts/host-v1/inventory.json"


def test_contract_covers_every_api_operation_client_export_and_panel():
    assert CONTRACT.is_file(), "The host adapter inventory must be delivered."
    inventory = json.loads(CONTRACT.read_text())
    actual = {
        (method.upper(), path)
        for path, operations in create_app().openapi()["paths"].items()
        for method in operations
        if method in {"get", "post", "patch", "put", "delete"}
    }
    assert {(row["method"], row["path"]) for row in inventory["api"]} == actual
    source = (ROOT / "frontend/src/api/client.js").read_text()
    names = set(re.findall(r"export (?:async )?function (\w+)", source))
    names.update({"configureApi", "isAuthError", "hostAllows", "downloadArtifact"})
    assert {row["function"] for row in inventory["client"]} == names
    panels = {
        path.stem
        for path in (ROOT / "frontend/src/components").glob("*.jsx")
        if not path.name.endswith(".test.jsx")
    }
    assert {row["component"] for row in inventory["panels"]} == panels
    for row in inventory["api"]:
        assert (
            row["schema"] and row["output"] and row["progress"] is False and row["cancel"] is False
        )
