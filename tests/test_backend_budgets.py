import concurrent.futures

import pytest

from smart_spatial_system.adaptive.budgets import BudgetExceeded, BudgetLedger


def test_concurrent_reservations_never_exceed_shared_cost_cap(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.sqlite")

    def reserve(index):
        try:
            ledger.reserve("scope", f"r{index}", 1, max_invocations=20, max_cost=5)
            return True
        except BudgetExceeded:
            return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        admitted = list(pool.map(reserve, range(20)))
    assert sum(admitted) == 5


def test_settlement_accounts_actual_cost_and_is_single_use(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.sqlite")
    ledger.reserve("scope", "r1", 2, max_invocations=2, max_cost=3)
    assert ledger.settle("r1", 1.5)["actual"] == 1.5


def test_crash_after_budget_reserve_keeps_spend_held_until_dead_owner_recovery(tmp_path):
    ledger = BudgetLedger(tmp_path / "orphan-budget.sqlite")
    ledger.reserve("scope", "crashed-call", 2.5, max_invocations=2, max_cost=3,
                   price_version="price-v1")
    with pytest.raises(ValueError, match="confirmed dead"):
        ledger.recover_orphaned("scope", older_than=float("inf"), owner_confirmed_dead=False)
    recovered = ledger.recover_orphaned(
        "scope", older_than=float("inf"), owner_confirmed_dead=True
    )
    assert recovered[0]["actual"] == 2.5
    with pytest.raises(ValueError, match="duplicate"):
        ledger.reserve("scope", "crashed-call", 0, max_invocations=2, max_cost=3)
    with pytest.raises(BudgetExceeded):
        ledger.reserve("scope", "another-call", 1, max_invocations=2, max_cost=3)


def test_controller_reserves_model_invocation_in_durable_ledger(tmp_path):
    from test_adaptive_execution import fc, filter_spec, make_service

    service = make_service(tmp_path)
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    class Provider:
        model = "unpriced-test-model"
        last_usage = {"input_tokens": 5, "output_tokens": 2}

    provider = Provider()
    updated = service._reserve_model(run, {"context": "allowlisted"}, provider)
    service._settle_model(updated, provider)
    assert updated["model_calls"] == 1
    assert service.budget_ledger is not None
    import sqlite3

    with sqlite3.connect(str(service.store.path) + ".budgets.sqlite") as db:
        assert db.execute("SELECT invocations FROM budget_usage").fetchone()[0] == 1
        row = db.execute("SELECT actual_cost,input_tokens,output_tokens,price_version FROM budget_settlements").fetchone()
        assert row == (None, 5, 2, None)


def test_controller_settles_actual_provider_usage_with_versioned_price(tmp_path):
    import sqlite3

    import pytest
    from test_adaptive_execution import fc, filter_spec, make_service

    from smart_spatial_system.adaptive.contracts import RunPolicy

    class Provider:
        model = "test-model-v1"
        last_usage = {"input_tokens": 30, "output_tokens": 12}

    service = make_service(tmp_path)
    service.policy = RunPolicy(provider_pricing={"test-model-v1": {
        "price_version": "fixture-2026-01",
        "input_usd_per_million": 2.0,
        "output_usd_per_million": 8.0,
    }})
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    provider = Provider()
    updated = service._reserve_model(run, {"context": "allowlisted"}, provider)
    service._settle_model(updated, provider)

    with sqlite3.connect(str(service.store.path) + ".budgets.sqlite") as db:
        spent = db.execute("SELECT spent FROM budget_usage").fetchone()[0]
        settlement = db.execute(
            "SELECT actual_cost,input_tokens,output_tokens,price_version FROM budget_settlements"
        ).fetchone()
    assert spent == pytest.approx((30 * 2 + 12 * 8) / 1_000_000)
    assert settlement[:3] == pytest.approx((spent, 30, 12))
    assert settlement[3] == "fixture-2026-01"


def test_controller_provider_call_is_settled_after_response(tmp_path):
    import sqlite3

    import pytest
    from test_adaptive_execution import fc, filter_spec, make_service

    from smart_spatial_system.adaptive.contracts import RunPolicy

    class Provider:
        model = "planned-model"
        last_usage = None

        def propose(self, *_args):
            self.last_usage = {"input_tokens": 18, "output_tokens": 9}
            return filter_spec()

    service = make_service(tmp_path)
    service.planning_provider = Provider()
    service.policy = RunPolicy(
        provider_data_policy={"enabled": True, "field_allowlist": [
            "available_inputs", "input_layers", "input_extent", "allowed_capabilities"
        ], "regions": ["test"], "destination_region": "test"},
        provider_pricing={"planned-model": {
            "price_version": "fixture-r2",
            "input_usd_per_million": 1.0,
            "output_usd_per_million": 3.0,
        }},
    )
    run = service.submit("filter these sites", {"sites": fc([20])},
                         goal={"original_query": "filter these sites", "requirements": [
                             {"requirement_id": "sites", "text": "filter sites"}
                         ]})
    service.process_next(run["run_id"])
    with sqlite3.connect(str(service.store.path) + ".budgets.sqlite") as db:
        actual = db.execute("SELECT actual_cost,input_tokens,output_tokens,price_version FROM budget_settlements").fetchone()
    assert actual[:3] == pytest.approx(((18 + 9 * 3) / 1_000_000, 18, 9))
    assert actual[3] == "fixture-r2"


def test_unknown_provider_price_blocks_before_budget_reservation(tmp_path):
    import sqlite3

    import pytest
    from test_adaptive_execution import fc, filter_spec, make_service

    from smart_spatial_system.adaptive.contracts import RunPolicy

    service = make_service(tmp_path)
    service.policy = RunPolicy(max_provider_cost=1.0)
    run = service.submit("filter sites", {"sites": fc([20])}, query_spec=filter_spec())
    with pytest.raises(ValueError, match="provider_cost_unverifiable"):
        service._reserve_model(run, {"context": "allowlisted"})
    with sqlite3.connect(str(service.store.path) + ".budgets.sqlite") as db:
        assert db.execute("SELECT invocations FROM budget_usage").fetchone() is None
