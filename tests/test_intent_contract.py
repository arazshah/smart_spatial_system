from smart_spatial_system.adaptive.intent import interpret_request


def test_negated_compound_persian_request_loses_no_clause():
    query = "زمین‌های با مساحت بیشتر از ۵۰۰ و خطر کمتر از ۳ یا نزدیک درمانگاه، اما نه در حریم سیل"
    problem = interpret_request(query, {"layers": {"زمین‌ها": {"fields": ["مساحت", "خطر"]}}}, ())
    spans = [requirement.source_text for requirement in problem.requirements]
    assert len(spans) == 4
    assert any("۵۰۰" in span for span in spans)
    assert any("خطر کمتر از ۳" in span for span in spans)
    assert any("نزدیک درمانگاه" in span for span in spans)
    assert any("نه در حریم سیل" in span for span in spans)
    assert all(query[r.source_span[0]:r.source_span[1]] == r.source_text for r in problem.requirements)
    assert any("or" in r.predicate for r in problem.requirements)
    assert any("not" in r.predicate for r in problem.requirements)
    assert any("threshold" in r.unresolved_slots for r in problem.requirements)


def test_unknown_field_or_layer_is_ambiguity_not_fabricated_mapping():
    problem = interpret_request("زمین‌های با کیفیت بیشتر از ۵", {"layers": {"زمین‌ها": {"fields": ["مساحت"]}}}, ())
    assert problem.ambiguities
    assert problem.requirements[0].unresolved_slots
    assert problem.requirements[0].source_text == "زمین‌های با کیفیت بیشتر از ۵"


def test_unsupported_clause_is_preserved_and_flagged():
    query = "مساحت بیشتر از ۵۰۰ و بهترین مسیر را با خودرو پیدا کن"
    problem = interpret_request(query, {"layers": {"زمین‌ها": {"fields": ["مساحت"]}}}, ())
    assert len(problem.requirements) == 2
    assert "unsupported_method" in problem.requirements[1].unresolved_slots
    assert problem.ambiguities


def test_second_condition_inside_same_clause_is_not_silently_discarded():
    query = "sites value > 10 risk < 3"
    problem = interpret_request(query, {"layers": {"sites": {"fields": ["value", "risk"]}}}, ())
    assert "unparsed_clause_suffix" in problem.requirements[0].unresolved_slots
    assert problem.ambiguities


def test_method_in_prefix_before_comparison_is_not_discarded():
    query = "نزدیک درمانگاه مساحت بیشتر از ۵۰۰"
    problem = interpret_request(query, {"layers": {"زمین‌ها": {"fields": ["مساحت"]},
                                                   "درمانگاه": {"fields": []}}}, ())
    assert problem.ambiguities
    assert "unparsed_clause_prefix" in problem.requirements[0].unresolved_slots


def test_nearest_roles_require_explicit_source_and_target_mapping():
    problem = interpret_request("نزدیک درمانگاه", {"layers": {"زمین‌ها": {"fields": []},
                                                       "درمانگاه": {"fields": []}}}, ())
    slots = problem.requirements[0].unresolved_slots
    assert "source_role" in slots
    assert "target_role" in slots


def test_boolean_connector_requires_explicit_group_binding():
    problem = interpret_request("sites value > 10 or value > 20", {"layers": {
        "sites": {"fields": ["value"]}}}, ())
    assert any("boolean_group" in item.unresolved_slots for item in problem.requirements)


def test_unknown_layer_prefix_is_not_mapped_to_only_available_layer():
    problem = interpret_request("other value > 10", {"layers": {
        "sites": {"fields": ["value"]}}}, ())
    assert "dataset_mapping" in problem.requirements[0].unresolved_slots


def test_field_present_only_in_other_layer_is_not_bound_to_subject():
    problem = interpret_request("sites risk > 10", {"layers": {
        "sites": {"fields": ["value"]}, "other": {"fields": ["risk"]}}}, ())
    assert problem.requirements[0].subject == "sites"
    assert "field_mapping" in problem.requirements[0].unresolved_slots
