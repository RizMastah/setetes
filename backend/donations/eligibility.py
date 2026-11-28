"""Donor eligibility engine.

A pure function with no Django dependencies: given a donor snapshot, their
donation history, the policy and a target date, decide whether they may
donate on that date and when they next can.

Rules (all thresholds come from ``Policy``):

* age between ``min_age`` and ``max_age`` (inclusive, in whole years);
* weight at least ``min_weight_kg`` (or the per-component override);
* no active deferral (a deferral ends on ``deferral_until``, which is the
  first day the donor may donate again);
* at least ``interval_days`` since the last completed whole-blood donation;
* fewer than ``max_donations_per_12_months`` completed whole-blood donations
  in the 365 days up to and including the target date.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta

WHOLE_BLOOD = "WB"
COMPLETED = "completed"
DEFERRED = "deferred"
YEAR_WINDOW_DAYS = 365


class Reason:
    AGE_OUT_OF_RANGE = "age_out_of_range"
    WEIGHT_BELOW_MINIMUM = "weight_below_minimum"
    DEFERRED = "deferred"
    INTERVAL_NOT_MET = "interval_not_met"
    ANNUAL_LIMIT_REACHED = "annual_limit_reached"
    PROFILE_INCOMPLETE = "profile_incomplete"


@dataclass(frozen=True)
class Policy:
    min_age: int = 17
    max_age: int = 60
    min_weight_kg: float = 45
    component_min_weight_kg: Mapping[str, float] = field(default_factory=dict)
    interval_days: int = 60
    max_donations_per_12_months: int = 5

    def min_weight_for(self, component: str) -> float:
        return self.component_min_weight_kg.get(component, self.min_weight_kg)


@dataclass(frozen=True)
class DonorSnapshot:
    birth_date: date | None
    weight_kg: float | None


@dataclass(frozen=True)
class DonationRecord:
    date: date
    outcome: str = COMPLETED
    component: str = WHOLE_BLOOD
    deferral_until: date | None = None


@dataclass(frozen=True)
class EligibilityResult:
    eligible: bool
    next_eligible_date: date | None
    reasons: tuple[str, ...] = ()

    def days_until_eligible(self, today: date) -> int | None:
        if self.next_eligible_date is None:
            return None
        return max((self.next_eligible_date - today).days, 0)


def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February in a non-leap year → 1 March
        return d.replace(year=d.year + years, month=3, day=1)


def age_on(birth_date: date, on: date) -> int:
    """Age in whole years on ``on``."""
    years = on.year - birth_date.year
    if (on.month, on.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def check_eligibility(
    donor: DonorSnapshot,
    history: Iterable[DonationRecord],
    policy: Policy,
    on: date,
    component: str = WHOLE_BLOOD,
) -> EligibilityResult:
    """Decide whether ``donor`` may donate ``component`` on date ``on``."""
    if donor.birth_date is None or donor.weight_kg is None:
        return EligibilityResult(False, None, (Reason.PROFILE_INCOMPLETE,))

    history = list(history)
    reasons: list[str] = []
    candidates: list[date] = []  # dates from which each failed rule is satisfied
    permanent = False  # a rule that waiting will not fix

    # The last day on which the donor is still within the age range.
    last_day_in_age_range = _add_years(donor.birth_date, policy.max_age + 1) - timedelta(days=1)

    # Age
    age = age_on(donor.birth_date, on)
    if age < policy.min_age:
        reasons.append(Reason.AGE_OUT_OF_RANGE)
        candidates.append(_add_years(donor.birth_date, policy.min_age))
    elif age > policy.max_age:
        reasons.append(Reason.AGE_OUT_OF_RANGE)
        permanent = True

    # Weight
    if donor.weight_kg < policy.min_weight_for(component):
        reasons.append(Reason.WEIGHT_BELOW_MINIMUM)
        permanent = True

    # Deferral
    active_deferrals = [
        r.deferral_until
        for r in history
        if r.outcome == DEFERRED and r.deferral_until is not None and r.date <= on < r.deferral_until
    ]
    if active_deferrals:
        reasons.append(Reason.DEFERRED)
        candidates.append(max(active_deferrals))

    completed_wb = sorted(
        r.date for r in history if r.outcome == COMPLETED and r.component == WHOLE_BLOOD and r.date <= on
    )

    # Interval since last whole-blood donation
    if completed_wb:
        earliest_next = completed_wb[-1] + timedelta(days=policy.interval_days)
        if on < earliest_next:
            reasons.append(Reason.INTERVAL_NOT_MET)
            candidates.append(earliest_next)

    # Annual limit: donations in (on - 365 days, on]
    window_start = on - timedelta(days=YEAR_WINDOW_DAYS)
    in_window = [d for d in completed_wb if d > window_start]
    if len(in_window) >= policy.max_donations_per_12_months:
        reasons.append(Reason.ANNUAL_LIMIT_REACHED)
        # Drop enough of the oldest donations to get below the limit.
        drop_index = len(in_window) - policy.max_donations_per_12_months
        candidates.append(in_window[drop_index] + timedelta(days=YEAR_WINDOW_DAYS))

    if not reasons:
        return EligibilityResult(True, on, ())

    next_date: date | None = None
    if not permanent:
        next_date = max(candidates)
        if next_date > last_day_in_age_range:
            next_date = None
    return EligibilityResult(False, next_date, tuple(reasons))
