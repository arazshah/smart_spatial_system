"""Conservative, source-bound interpretation of a user's spatial request.

This parser records clauses and uncertainty. It does not certify that a query is
executable; an unknown field, method or threshold remains unresolved.
"""

from __future__ import annotations

import hashlib
import re

from .problem_contracts import ProblemContract, RequirementContract

_SEPARATOR = re.compile(r"\s+(و|یا|اما|and|or|but)\s+|،\s*(?=اما\s+)", re.IGNORECASE)
_NUMBER = r"[-+]?[\d۰-۹٠-٩]+(?:[.,٫][\d۰-۹٠-٩]+)?"
_COMPARE = re.compile(
    rf"(?P<field>[\w\u200c]+)\s+(?P<op>بیشتر از|کمتر از|حداقل|حداکثر|>=|<=|>|<|greater than|less than)\s+(?P<value>{_NUMBER})",
    re.IGNORECASE,
)
_NEAR = re.compile(r"نزدیک(?:ترین)?\s+([\w\u200c]+)|nearest\s+([\w]+)", re.IGNORECASE)
_UNSUPPORTED = re.compile(r"مسیر|خودرو|پیاده|network|routing|travel.time", re.IGNORECASE)


def _clauses(query):
    start = 0
    connector = None
    for match in _SEPARATOR.finditer(query):
        raw = query[start:match.start()]
        stripped = raw.strip(" ،")
        if stripped:
            offset = raw.index(stripped)
            yield start + offset, start + offset + len(stripped), connector
        connector = (match.group(1) or "اما").lower()
        start = match.end()
    raw = query[start:]
    stripped = raw.strip(" ،")
    if stripped:
        offset = raw.index(stripped)
        yield start + offset, start + offset + len(stripped), connector


def _subject_fields(layers, subject):
    if isinstance(layers, dict):
        layer = layers.get(subject)
    else:
        layer = next((item for item in layers if
                      (item.get("name") if isinstance(item, dict) else getattr(item, "name", None)) == subject), None)
    if layer is None:
        return None
    raw = layer.get("fields", ()) if isinstance(layer, dict) else layer.fields
    return {str(item[0] if isinstance(item, (list, tuple)) else item) for item in raw}


def interpret_request(query, data_profile=None, conversation=()) -> ProblemContract:
    """Preserve every source clause; flag anything the limited parser cannot bind."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("nonempty query required")
    requirements = []
    ambiguities = []
    layers = (data_profile or {}).get("layers") or {}
    subject = (next(iter(layers)) if isinstance(layers, dict) else
               (layers[0].get("name") if isinstance(layers[0], dict) else getattr(layers[0], "name", None))) if len(layers) == 1 else "unresolved_dataset"
    subject = subject or "unresolved_dataset"
    for start, end, connector in _clauses(query):
        text = query[start:end]
        clause_subject = subject
        normalized = text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
        comparison = _COMPARE.search(normalized)
        near = _NEAR.search(text)
        unresolved = []
        method = None
        unit = None
        predicate = text
        if comparison and not _UNSUPPORTED.search(text):
            field = comparison.group("field")
            method = "filter_attribute"
            operator = {"بیشتر از": "gt", "بزرگتر از": "gt", "کمتر از": "lt",
                        "حداقل": "gte", "حداکثر": "lte", "greater than": "gt",
                        "less than": "lt"}.get(comparison.group("op").lower(), comparison.group("op"))
            value = comparison.group("value").replace("٫", ".").replace(",", ".")
            predicate = f"{field} {operator} {value}"
            prefix = normalized[:comparison.start()].strip(" ،")
            layer_names = (list(layers) if isinstance(layers, dict) else
                           [layer.get("name") if isinstance(layer, dict) else getattr(layer, "name", None)
                            for layer in layers])
            names = [name for name in layer_names if name and prefix in {name, f"{name} با", f"{name} with"}]
            if len(names) == 1:
                clause_subject = names[0]
            if _NEAR.search(prefix) or _UNSUPPORTED.search(prefix):
                unresolved.append("unparsed_clause_prefix")
                ambiguities.append(f"بخش پیش از شرط «{prefix}» چگونه اعمال شود؟")
            if prefix and prefix != clause_subject and prefix not in {f"{clause_subject} با", f"{clause_subject} with"}:
                unresolved.append("dataset_mapping")
                ambiguities.append(f"منبع «{prefix}» به کدام لایه نگاشت شود؟")
            tail = normalized[comparison.end():].strip(" ،")
            if tail:
                unresolved.append("unparsed_clause_suffix")
                ambiguities.append(f"ادامهٔ شرط «{tail}» چگونه اعمال شود؟")
            subject_fields = _subject_fields(layers, clause_subject)
            if subject_fields is not None and field not in subject_fields:
                unresolved.append("field_mapping")
                ambiguities.append(f"فیلد «{field}» به کدام فیلد داده نگاشت شود؟")
            if subject_fields is None:
                unresolved.append("field_catalog")
        elif near and not _UNSUPPORTED.search(text):
            method = "spatial_nearest"
            predicate = text
            unresolved.extend(("distance_kind", "threshold", "source_role", "target_role"))
            ambiguities.append(f"معیار و آستانهٔ نزدیکی برای «{text}» چیست؟")
            ambiguities.append(f"مبدأ و مقصد «{text}» کدام لایه‌ها هستند؟")
        else:
            unresolved.append("unsupported_method")
            ambiguities.append(f"روش اجرای «{text}» مشخص یا پشتیبانی‌شده نیست.")
        if clause_subject == "unresolved_dataset":
            unresolved.append("dataset_mapping")
            ambiguities.append("لایهٔ مبدأ کدام است؟")
        if connector in {"یا", "or"}:
            predicate = f"or({predicate})"
            unresolved.append("boolean_group")
            ambiguities.append("گروه‌بندی شرط‌های «یا» باید صریح شود.")
        if re.search(r"\bنه\b|\bnot\b", text, re.IGNORECASE):
            predicate = f"not({predicate})"
            unresolved.append("boolean_group")
            ambiguities.append("دامنهٔ نفی باید صریح شود.")
        requirements.append(RequirementContract(
            id=f"r{len(requirements) + 1}", source_span=(start, end), subject=clause_subject,
            predicate=predicate, unit=unit, method=method, mandatory=True,
            unresolved_slots=tuple(unresolved),
        ))
    return ProblemContract(
        schema_version=1, goal_id=hashlib.sha256(query.encode("utf-8")).hexdigest(), revision=1,
        original_query=query, requirements=tuple(requirements),
        ambiguities=tuple(dict.fromkeys(ambiguities)),
    )
