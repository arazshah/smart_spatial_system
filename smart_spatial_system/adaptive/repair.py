"""Progress checks for goal-preserving plan repairs."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PatchAssessment:
    action: str
    reason: str
    resolved_issues: tuple[str, ...] = ()
    remaining_issues: tuple[str, ...] = ()


def assess_patch(problem, old_plan, proposal, evidence):
    old_goal = problem.get("goal_revision")
    if proposal.get("goal_revision") != old_goal:
        return PatchAssessment("STOP", "goal_revision_changed")
    old_issues = set(old_plan.get("issues", ()))
    new_issues = set(proposal.get("issues", ()))
    resolved = tuple(sorted(old_issues - new_issues))
    remaining = tuple(sorted(new_issues))
    if not resolved:
        return PatchAssessment("STOP", "no_issue_progress", (), remaining)
    return PatchAssessment("CONTINUE", "issue_resolved", resolved, remaining)
