"""Hard local spending limits for paid model evaluation."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from smart_spatial_system.adaptive.evaluation_budget import (
    EvaluationBudget,
    EvaluationBudgetExceeded,
)


def test_budget_reserves_worst_case_before_request_and_settles_success(tmp_path):
    budget = EvaluationBudget(tmp_path / "budget.sqlite", cap_usd=0.01,
                              input_usd_per_million=0.031)
    reservation = budget.reserve_request(b"x" * 1000)
    assert reservation.reserved_usd == pytest.approx(0.000031)
    assert budget.exposure_usd == pytest.approx(0.000031)

    budget.settle_success(reservation, input_tokens=100)
    assert budget.exposure_usd == pytest.approx(0.0000031)


def test_budget_refuses_request_before_it_can_exceed_cap(tmp_path):
    budget = EvaluationBudget(tmp_path / "budget.sqlite", cap_usd=0.00001,
                              input_usd_per_million=0.031)

    with pytest.raises(EvaluationBudgetExceeded, match="cap"):
        budget.reserve_request(b"x" * 1000)

    assert budget.exposure_usd == 0


def test_failed_or_uncertain_request_keeps_full_reservation(tmp_path):
    budget = EvaluationBudget(tmp_path / "budget.sqlite", cap_usd=0.01,
                              input_usd_per_million=0.031)
    reservation = budget.reserve_request(b"x" * 1000)
    # A timeout has no settlement call: the remote provider may have billed it.
    reopened = EvaluationBudget(tmp_path / "budget.sqlite", cap_usd=0.01,
                                input_usd_per_million=0.031)
    assert reopened.exposure_usd == reservation.reserved_usd


def test_budget_is_atomic_across_concurrent_reservations(tmp_path):
    budget_path = tmp_path / "budget.sqlite"

    def reserve(_):
        budget = EvaluationBudget(budget_path, cap_usd=0.00005,
                                  input_usd_per_million=0.031)
        try:
            budget.reserve_request(b"x" * 1000)
            return True
        except EvaluationBudgetExceeded:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(reserve, range(16)))

    assert sum(outcomes) == 1
    assert EvaluationBudget(budget_path, cap_usd=0.00005,
                            input_usd_per_million=0.031).exposure_usd <= 0.00005


def test_budget_cannot_be_reconfigured_after_first_reservation(tmp_path):
    path = tmp_path / "budget.sqlite"
    budget = EvaluationBudget(path, cap_usd=0.01, input_usd_per_million=0.031)
    budget.reserve_request(b"x")

    with pytest.raises(ValueError, match="configuration"):
        EvaluationBudget(path, cap_usd=1.0, input_usd_per_million=0.031)


def test_budget_ledger_rejects_symlink_and_uses_private_file_mode(tmp_path):
    import os

    target = tmp_path / "real.sqlite"
    alias = tmp_path / "alias.sqlite"
    EvaluationBudget(target, cap_usd=0.01, input_usd_per_million=0.031)
    assert os.stat(target).st_mode & 0o777 == 0o600
    alias.symlink_to(target)

    with pytest.raises(ValueError, match="symlink"):
        EvaluationBudget(alias, cap_usd=0.01, input_usd_per_million=0.031)
