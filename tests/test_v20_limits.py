"""v0.20 configurable usage limits: profile, CMS override, billing and generation caps (limits.py)."""

import pytest

from prepzy_check import limits as L
from prepzy_check.billing import FREE_LIMITS, PAID_LIMITS, Billing, BillingError
from prepzy_check.db import Store



@pytest.fixture()
def store():
    return Store(":memory:")


def test_standard_profile_is_the_published_limits(store):
    u = L.UsageLimits(store, {"PREPZY_LIMITS_PROFILE": "standard"})
    assert u.plan("free") == FREE_LIMITS and u.plan("paid") == PAID_LIMITS
    assert u.generation(10, 50) == (10, 50)


def test_auto_is_local_only_for_a_loopback_request_outside_production(store):
    dev = L.UsageLimits(store, {})
    prod = L.UsageLimits(store, {"PREPZY_ENV": "production"})
    assert dev.profile() == "standard"                       # no request marked: a test client, a remote peer
    token = L.mark_request("127.0.0.1")
    try:
        assert dev.profile() == "local" and dev.plan("free")["practice"] == L.UNLIMITED
        assert dev.generation(10, 50) == (50, 5000)
        assert prod.profile() == "standard" and prod.plan("free") == FREE_LIMITS
    finally:
        L.reset_request(token)
    token = L.mark_request("203.0.113.9")
    try:
        assert dev.profile() == "standard"
    finally:
        L.reset_request(token)


def test_cms_override_wins_and_is_validated(store):
    u = L.UsageLimits(store, {"PREPZY_LIMITS_PROFILE": "standard"})
    view = u.update({"free": {"practice": 40, "tutor": "unlimited", "check": None},
                     "generation": {"daily_item_cap": 2000}}, "st_1")
    assert u.plan("free") == {**FREE_LIMITS, "practice": 40, "tutor": L.UNLIMITED}
    assert u.plan("paid") == PAID_LIMITS
    assert u.generation(10, 50) == (10, 2000)
    assert view["updated_by"] == "st_1" and view["plans"]["free"][0]["override"] == 40
    u.update({}, "st_1")                                     # an empty body clears every override
    assert u.plan("free") == FREE_LIMITS
    for bad in ({"free": {"practice": -1}}, {"free": {"nope": 1}}, {"x": {}}, {"paid": {"check": 1.5}},
                {"generation": {"max_items_per_run": 0}}, {"free": {"practice": True}}):
        with pytest.raises(L.LimitsError):
            u.update(bad, "st_1")


def test_billing_obeys_the_effective_limit(store):
    b = Billing(store, env={"PREPZY_LIMITS_PROFILE": "standard"})
    b.limits.update({"free": {"check": 1}}, "st_1")
    assert b.entitlement("s1")["limits"]["check"] == 1
    b.consume("s1", "check")
    with pytest.raises(BillingError):
        b.consume("s1", "check")
    b.limits.update({"free": {"check": "unlimited"}}, "st_1")
    assert b.consume("s1", "check")["limits"]["check"] == L.UNLIMITED
