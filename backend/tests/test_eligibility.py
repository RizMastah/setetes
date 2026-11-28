"""Pure unit tests for donations.eligibility — no database."""

from datetime import date, timedelta

import pytest

from donations.eligibility import (
    DonationRecord,
    DonorSnapshot,
    Policy,
    Reason,
    age_on,
    check_eligibility,
)

TODAY = date(2027, 1, 15)
POLICY = Policy()
ADULT = DonorSnapshot(birth_date=date(1995, 6, 1), weight_kg=65)


def wb(days_ago: int) -> DonationRecord:
    return DonationRecord(date=TODAY - timedelta(days=days_ago))


def test_new_donor_is_eligible_today():
    result = check_eligibility(ADULT, [], POLICY, TODAY)
    assert result.eligible
    assert result.next_eligible_date == TODAY
    assert result.reasons == ()


@pytest.mark.parametrize(
    ("birth", "on", "expected"),
    [
        (date(2000, 3, 10), date(2017, 3, 9), 16),
        (date(2000, 3, 10), date(2017, 3, 10), 17),
        (date(2000, 2, 29), date(2017, 2, 28), 16),
        (date(2000, 2, 29), date(2017, 3, 1), 17),
    ],
)
def test_age_on(birth, on, expected):
    assert age_on(birth, on) == expected


def test_too_young_gets_17th_birthday_as_next_date():
    donor = DonorSnapshot(birth_date=date(2010, 3, 1), weight_kg=60)
    result = check_eligibility(donor, [], POLICY, TODAY)
    assert not result.eligible
    assert result.reasons == (Reason.AGE_OUT_OF_RANGE,)
    assert result.next_eligible_date == date(2027, 3, 1)


def test_exactly_17_is_eligible():
    donor = DonorSnapshot(birth_date=date(2010, 1, 15), weight_kg=60)
    assert check_eligibility(donor, [], POLICY, TODAY).eligible


def test_age_60_still_eligible_but_61_is_not():
    sixty = DonorSnapshot(birth_date=date(1966, 1, 16), weight_kg=70)  # turns 61 tomorrow
    assert check_eligibility(sixty, [], POLICY, TODAY).eligible
    sixty_one = DonorSnapshot(birth_date=date(1966, 1, 15), weight_kg=70)
    result = check_eligibility(sixty_one, [], POLICY, TODAY)
    assert not result.eligible
    assert result.reasons == (Reason.AGE_OUT_OF_RANGE,)
    assert result.next_eligible_date is None


def test_weight_below_minimum_is_permanent_until_profile_changes():
    donor = DonorSnapshot(birth_date=date(1995, 1, 1), weight_kg=44.9)
    result = check_eligibility(donor, [], POLICY, TODAY)
    assert not result.eligible
    assert Reason.WEIGHT_BELOW_MINIMUM in result.reasons
    assert result.next_eligible_date is None


def test_exact_minimum_weight_is_eligible():
    donor = DonorSnapshot(birth_date=date(1995, 1, 1), weight_kg=45)
    assert check_eligibility(donor, [], POLICY, TODAY).eligible


def test_component_weight_override():
    policy = Policy(component_min_weight_kg={"TC": 55})
    donor = DonorSnapshot(birth_date=date(1995, 1, 1), weight_kg=50)
    assert check_eligibility(donor, [], policy, TODAY, component="WB").eligible
    assert not check_eligibility(donor, [], policy, TODAY, component="TC").eligible


def test_interval_not_met():
    result = check_eligibility(ADULT, [wb(30)], POLICY, TODAY)
    assert not result.eligible
    assert result.reasons == (Reason.INTERVAL_NOT_MET,)
    assert result.next_eligible_date == TODAY + timedelta(days=30)


def test_interval_boundary_exactly_60_days_is_eligible():
    assert check_eligibility(ADULT, [wb(60)], POLICY, TODAY).eligible
    assert not check_eligibility(ADULT, [wb(59)], POLICY, TODAY).eligible


def test_non_whole_blood_donations_do_not_count_for_interval():
    tc = DonationRecord(date=TODAY - timedelta(days=10), component="TC")
    assert check_eligibility(ADULT, [tc], POLICY, TODAY).eligible


def test_future_donations_are_ignored_for_a_past_target_date():
    # A donation after the target date must not affect that date.
    future = DonationRecord(date=TODAY + timedelta(days=5))
    assert check_eligibility(ADULT, [future], POLICY, TODAY).eligible


def test_annual_limit_reached_with_short_interval_policy():
    policy = Policy(interval_days=10, max_donations_per_12_months=5)
    history = [wb(d) for d in (300, 240, 180, 120, 60)]
    result = check_eligibility(ADULT, history, policy, TODAY)
    assert not result.eligible
    assert result.reasons == (Reason.ANNUAL_LIMIT_REACHED,)
    # The oldest (300 days ago) leaves the 365-day window after 65 more days.
    assert result.next_eligible_date == TODAY + timedelta(days=65)


def test_annual_limit_window_excludes_donation_exactly_365_days_ago():
    policy = Policy(interval_days=10, max_donations_per_12_months=5)
    history = [wb(d) for d in (365, 240, 180, 120, 60)]
    assert check_eligibility(ADULT, history, policy, TODAY).eligible


def test_annual_limit_with_more_than_max_drops_enough_donations():
    policy = Policy(interval_days=1, max_donations_per_12_months=3)
    history = [wb(d) for d in (200, 150, 100, 50, 20)]  # 5 in window, limit 3
    result = check_eligibility(ADULT, history, policy, TODAY)
    # Need 3 oldest gone → the third oldest (100 days ago) must leave: +265 days.
    assert result.next_eligible_date == TODAY + timedelta(days=265)


def test_deferral_active_until_date():
    deferral = DonationRecord(
        date=TODAY - timedelta(days=3), outcome="deferred", deferral_until=TODAY + timedelta(days=11)
    )
    result = check_eligibility(ADULT, [deferral], POLICY, TODAY)
    assert not result.eligible
    assert result.reasons == (Reason.DEFERRED,)
    assert result.next_eligible_date == TODAY + timedelta(days=11)


def test_deferral_ends_on_deferral_until():
    deferral = DonationRecord(date=TODAY - timedelta(days=14), outcome="deferred", deferral_until=TODAY)
    assert check_eligibility(ADULT, [deferral], POLICY, TODAY).eligible


def test_deferred_attempt_does_not_count_as_donation():
    deferral = DonationRecord(
        date=TODAY - timedelta(days=20), outcome="deferred", deferral_until=TODAY - timedelta(days=1)
    )
    assert check_eligibility(ADULT, [deferral], POLICY, TODAY).eligible


def test_multiple_reasons_take_latest_date():
    history = [
        wb(10),  # interval → +50
        DonationRecord(
            date=TODAY - timedelta(days=5), outcome="deferred", deferral_until=TODAY + timedelta(days=80)
        ),
    ]
    result = check_eligibility(ADULT, history, POLICY, TODAY)
    assert set(result.reasons) == {Reason.INTERVAL_NOT_MET, Reason.DEFERRED}
    assert result.next_eligible_date == TODAY + timedelta(days=80)


def test_next_date_beyond_max_age_is_none():
    # Turns 61 in 20 days but the interval needs 50 more days.
    donor = DonorSnapshot(birth_date=date(1966, 2, 4), weight_kg=70)
    result = check_eligibility(donor, [wb(10)], POLICY, TODAY)
    assert not result.eligible
    assert result.next_eligible_date is None


def test_incomplete_profile():
    result = check_eligibility(DonorSnapshot(None, 60), [], POLICY, TODAY)
    assert result.reasons == (Reason.PROFILE_INCOMPLETE,)


def test_days_until_eligible():
    result = check_eligibility(ADULT, [wb(30)], POLICY, TODAY)
    assert result.days_until_eligible(TODAY) == 30
    assert check_eligibility(ADULT, [], POLICY, TODAY).days_until_eligible(TODAY) == 0
