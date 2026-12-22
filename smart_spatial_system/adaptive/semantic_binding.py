"""Evidence-backed field bindings; ambiguity is surfaced to the caller."""
from dataclasses import dataclass


def _norm(value):
    return " ".join(str(value).strip().lower().replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ").split())


@dataclass(frozen=True)
class FieldCandidate:
    layer: str
    field: str
    unit: str | None
    evidence: tuple[str, ...]
    enum_values: tuple[str, ...] = ()
    feature_identity: bool = False


@dataclass(frozen=True)
class FieldBinding:
    concept: str
    layer: str | None
    field: str | None
    unit: str | None
    evidence: tuple[str, ...]
    candidates: tuple[FieldCandidate, ...]
    enum_values: tuple[str, ...] = ()
    feature_identity: bool = False


@dataclass(frozen=True)
class BoundProblem:
    status: str
    bindings: tuple[FieldBinding, ...]
    unresolved: tuple[str, ...]
    layer_bindings: tuple["LayerBinding", ...] = ()


@dataclass(frozen=True)
class LayerCandidate:
    dataset_id: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class LayerBinding:
    concept: str
    dataset_id: str | None
    candidates: tuple[LayerCandidate, ...]


def dictionary_from_semantic_context(context):
    """Adapt existing planner layer candidates into evidence-bearing aliases."""
    context = context.to_dict() if hasattr(context, "to_dict") else context
    entries = []
    layers = []
    for concept, candidates in context.get("semantic_layers", {}).items():
        for candidate in candidates:
            params = candidate.get("params", {})
            layer = f"{candidate.get('schema', params.get('schema', ''))}.{candidate.get('table', params.get('table', ''))}"
            layers.append({"concept": concept, "dataset_id": layer,
                           "evidence": {"resolver_score": candidate.get("score"),
                                        "used_terms_count": candidate.get("used_terms_count", 0)}})
    return {"fields": entries, "layers": layers}


def bind_data(problem, profiles, dictionary):
    profile_fields = {p["dataset_id"]: set(p.get("fields", ())) for p in profiles}
    bindings, unresolved = [], []
    for request in problem.get("fields", ()):
        concept = request.get("concept", "")
        terms = {_norm(concept)}
        terms.update(_norm(alias) for alias in request.get("aliases", ()))
        matches = []
        for entry in dictionary.get("fields", ()):
            layer, field = entry.get("layer"), entry.get("name")
            aliases = {_norm(alias) for alias in entry.get("aliases", ())}
            if layer in profile_fields and field in profile_fields[layer] and terms & aliases:
                supplied_evidence = entry.get("evidence", {})
                evidence = ["dictionary_alias_match", "profile_field_present"]
                if isinstance(supplied_evidence, dict):
                    for key in ("resolver_score", "used_terms_count", "mapping_source"):
                        if supplied_evidence.get(key) is not None:
                            evidence.append(f"{key}:{supplied_evidence[key]}")
                enums = entry.get("enum_values", ())
                matches.append(FieldCandidate(layer, field, entry.get("unit"), tuple(evidence),
                                              tuple(enums) if isinstance(enums, (list, tuple)) else (),
                                              entry.get("feature_identity") is True))
        units = {candidate.unit for candidate in matches}
        if len(matches) != 1 or len(units) > 1:
            bindings.append(FieldBinding(concept, None, None, None, (), tuple(matches)))
            unresolved.append(concept)
            continue
        candidate = matches[0]
        required_unit = request.get("unit")
        if required_unit and required_unit != candidate.unit:
            bindings.append(FieldBinding(concept, None, None, None, (), (candidate,)))
            unresolved.append(concept)
            continue
        bindings.append(FieldBinding(concept, candidate.layer, candidate.field, candidate.unit,
                                     candidate.evidence, (candidate,), candidate.enum_values,
                                     candidate.feature_identity))
    layer_bindings = []
    for request in problem.get("layers", ()):
        concept = request.get("concept", "")
        candidates = [LayerCandidate(entry["dataset_id"], tuple(
                          ["semantic_layer_candidate"] +
                          [f"{key}:{value}" for key, value in (entry.get("evidence") or {}).items()]))
                      for entry in dictionary.get("layers", ())
                      if _norm(entry.get("concept", "")) == _norm(concept)
                      and entry.get("dataset_id") in profile_fields]
        if len(candidates) == 1:
            layer_bindings.append(LayerBinding(concept, candidates[0].dataset_id, tuple(candidates)))
        else:
            layer_bindings.append(LayerBinding(concept, None, tuple(candidates)))
            unresolved.append("layer:" + concept)
    return BoundProblem("clarification_required" if unresolved else "bound", tuple(bindings),
                        tuple(unresolved), tuple(layer_bindings))
