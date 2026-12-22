"""Create the untouched v6 holdout while preserving frozen v6 tuning rows."""
import hashlib
import json
from pathlib import Path

try:
    from scripts.build_jev_m6_dev_tuning_v5 import (
        OPERATIONS,
        TOPICS,
        incomplete_case,
        supported_case,
        unsupported_case,
    )
    from scripts.evaluate_jev_m6 import split_hash
except ModuleNotFoundError:
    from build_jev_m6_dev_tuning_v5 import (
        OPERATIONS,
        TOPICS,
        incomplete_case,
        supported_case,
        unsupported_case,
    )
    from evaluate_jev_m6 import split_hash

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests/fixtures/backend_intelligence/m6-dev-tuning-v5.json"
OUTPUT = ROOT / "tests/fixtures/backend_intelligence/m6-e05-v6-final.json"


def build():
    manifest = json.loads(SOURCE.read_text(encoding="utf-8"))
    tuning_hash = split_hash(manifest, "tuning")
    assert tuning_hash == "6a5531adcdcad07372f916d4d013cc43705c8d1cd43b57cdc2c270c01e43525f"
    rows = []
    for locale in ("fa", "en"):
        topics = TOPICS[locale]["tuning"]
        operations = OPERATIONS[locale]["tuning"]
        for i in range(40):
            rows.append(supported_case(locale, "holdout", i, operations[i % len(operations)], topics[i % len(topics)]))
            rows.append(incomplete_case(locale, "holdout", i, topics[(i + 1) % len(topics)]))
            item = unsupported_case(locale, "tuning", i)
            item["split"] = "holdout"
            item["id"] = item["id"].replace("tuning", "holdout")
            item["source_family"] = item["source_family"].replace("tuning", "holdout")
            item["query"] = item["query"].replace("tuning", "holdout")
            rows.append(item)
    old_hash = manifest["dataset_hash"]
    manifest["scenarios"] += rows
    manifest["holdout_split_hash"] = split_hash(manifest, "holdout")
    manifest["tuning_split_hash"] = split_hash(manifest, "tuning")
    assert manifest["tuning_split_hash"] == tuning_hash
    manifest["dataset_hash_before_holdout"] = old_hash
    manifest["dataset_hash"] = hashlib.sha256(json.dumps(
        manifest["scenarios"], ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()
    return manifest


if __name__ == "__main__":
    result = build()
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT.relative_to(ROOT)), "dataset_hash_before_holdout": result["dataset_hash_before_holdout"], "dataset_hash": result["dataset_hash"], "tuning_split_hash": result["tuning_split_hash"], "holdout_split_hash": result["holdout_split_hash"], "holdout_count": sum(r["split"] == "holdout" for r in result["scenarios"])}, indent=2))
