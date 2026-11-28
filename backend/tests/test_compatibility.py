import pytest

from core.blood import ALL_TYPES, CAN_GIVE_TO, can_give, donor_types_for

EXPECTED_GIVE_TO = {
    "O-": set(ALL_TYPES),
    "O+": {"O+", "A+", "B+", "AB+"},
    "A-": {"A-", "A+", "AB-", "AB+"},
    "A+": {"A+", "AB+"},
    "B-": {"B-", "B+", "AB-", "AB+"},
    "B+": {"B+", "AB+"},
    "AB-": {"AB-", "AB+"},
    "AB+": {"AB+"},
}


def test_table_matches_prd():
    assert {k: set(v) for k, v in CAN_GIVE_TO.items()} == EXPECTED_GIVE_TO


@pytest.mark.parametrize("donor", ALL_TYPES)
@pytest.mark.parametrize("recipient", ALL_TYPES)
def test_can_give_matrix(donor, recipient):
    assert can_give(donor, recipient) == (recipient in EXPECTED_GIVE_TO[donor])


@pytest.mark.parametrize(
    ("recipient", "donors"),
    [
        ("AB+", set(ALL_TYPES)),
        ("O-", {"O-"}),
        ("O+", {"O-", "O+"}),
        ("A-", {"O-", "A-"}),
        ("A+", {"O-", "O+", "A-", "A+"}),
        ("B+", {"O-", "O+", "B-", "B+"}),
        ("AB-", {"O-", "A-", "B-", "AB-"}),
    ],
)
def test_donor_types_for(recipient, donors):
    assert donor_types_for(recipient) == donors


def test_every_type_can_give_to_itself():
    for t in ALL_TYPES:
        assert can_give(t, t)


def test_unknown_types():
    assert not can_give("unknown", "A+")
    with pytest.raises(ValueError):
        donor_types_for("C+")
