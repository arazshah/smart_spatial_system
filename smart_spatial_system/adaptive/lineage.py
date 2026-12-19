"""Bind execution roles and persist transformation ancestry."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TransformationLineage:
    operation: str
    original_content_hash: str
    output_content_hash: str
    affected_features: int
    relative_area_change: float | None


def input_bindings(plan):
    nodes = {node.id: node for node in plan.nodes}

    def origins(ref, visiting=()):
        if not isinstance(ref, str):
            raise ValueError("Invalid lineage reference")
        for prefix in ("$inputs.", "$input.", "$entity.", "$entities."):
            if ref.startswith(prefix):
                return frozenset({"input:" + ref[len(prefix) :]})
        for prefix in ("$node.", "$nodes."):
            if ref.startswith(prefix):
                node_id = ref[len(prefix) :]
                if node_id in visiting or node_id not in nodes:
                    raise ValueError("Invalid lineage dependency")
                result = frozenset()
                for parent in nodes[node_id].inputs.values():
                    result |= origins(parent, (*visiting, node_id))
                return result
        raise ValueError("Unresolved lineage reference")

    return {
        (node.id, role): origins(ref) for node in plan.nodes for role, ref in node.inputs.items()
    }


def validate_preserved_bindings(old_plan, new_plan):
    before, after = input_bindings(old_plan), input_bindings(new_plan)
    remaining = {node.id for node in new_plan.nodes}
    for key, identity in before.items():
        if key[0] in remaining and after.get(key) != identity:
            raise ValueError("Patch cannot change subject input lineage or role binding")
