"""Deterministic clarification for the deliberately narrow vector domain."""

import re


def _has_extra_request(text, layer_names):
    for name in sorted(layer_names, key=len, reverse=True):
        text = text.replace(name.lower(), " ")
    fillers = {
        "nearest", "to", "each", "every", "for", "find", "the", "from", "of",
        "filter", "show", "where", "please", "features", "layer", "in",
        "برای", "هر", "نزدیک‌ترین", "نزدیکترین", "به", "از", "در", "را",
        "لایه", "عارضه", "فیلتر", "کن", "کنید", "نمایش", "بده", "بدهید",
    }
    return any(token not in fillers for token in re.findall(r"[\w\u200c]+", text))


def resolve_intent(query, layers):
    """Return a certified plan only when operation, fields and roles are explicit."""
    names = list(layers)
    lower = query.lower()
    nearest = any(word in lower for word in ("nearest", "نزدیک‌ترین", "نزدیکترین"))
    if nearest:
        mentioned = [name for name in names if name.lower() in lower]
        if len(mentioned) != 2:
            return None, "نام لایهٔ مبدأ و مقصد را برای یافتن نزدیک‌ترین عارضه مشخص کنید."
        if _has_extra_request(lower, mentioned):
            return None, "درخواست ترکیبی نیازمند پلن صریح یا برنامه‌ریز است؛ شرط‌های کامل را مشخص کنید."
        # Role order follows the user's sentence rather than dictionary order.
        mentioned.sort(key=lambda name: lower.index(name.lower()))
        first_end = lower.index(mentioned[0].lower()) + len(mentioned[0])
        second_start = lower.index(mentioned[1].lower())
        between = lower[first_end:second_start]
        if any(marker in between for marker in ("to each", "to every", "for each", "for every", "به هر", "برای هر")):
            mentioned.reverse()
        return {
            "raw_query": query,
            "goal": "nearest_vectors",
            "entities": [{"ref": name, "kind": "vector"} for name in mentioned],
            "operations": [
                {
                    "op": "spatial_nearest",
                    "inputs": {"source": mentioned[0], "target": mentioned[1]},
                    "params": {"k": 1},
                    "output": "nearest",
                }
            ],
            "outputs": [{"kind": "vector", "source": "nearest"}],
        }, None
    pattern = r"([\w]+)\s*(>=|<=|>|<|بیشتر از|بزرگتر از|کمتر از|greater than|less than)\s*(-?\d+(?:\.\d+)?)"
    match = re.search(pattern, lower)
    if match:
        field, operator, value = match.groups()
        if _has_extra_request(lower[:match.start()] + lower[match.end():], names):
            return None, "درخواست ترکیبی نیازمند پلن صریح یا برنامه‌ریز است؛ شرط‌های کامل را مشخص کنید."
        selected = [name for name in names if name.lower() in lower]
        if not selected and len(names) == 1:
            selected = names
        if len(selected) != 1:
            return None, "فیلتر روی کدام لایه اعمال شود؟ نام یک لایه را مشخص کنید."
        source = selected[0]
        if not any(field in row.get("properties", {}) for row in layers[source]["features"]):
            return None, f"فیلد {field} در لایه پیدا نشد؛ نام فیلد موردنظر را مشخص کنید."
        operators = {
            ">": "gt",
            "<": "lt",
            ">=": "gte",
            "<=": "lte",
            "بیشتر از": "gt",
            "بزرگتر از": "gt",
            "کمتر از": "lt",
            "greater than": "gt",
            "less than": "lt",
        }
        return {
            "raw_query": query,
            "goal": "filter_vectors",
            "entities": [{"ref": source, "kind": "vector"}],
            "operations": [
                {
                    "op": "filter_attribute",
                    "inputs": {"vector": source},
                    "params": {
                        "where": {"field": field, "op": operators[operator], "value": float(value)}
                    },
                    "output": "filtered",
                }
            ],
            "outputs": [{"kind": "vector", "source": "filtered"}],
        }, None
    return (
        None,
        "کدام لایه و چه شرطی مدنظر است؟ مثلاً «sites value > 10» یا «nearest sites hospitals».",
    )
