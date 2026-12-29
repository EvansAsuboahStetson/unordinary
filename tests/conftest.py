"""Existing local regression tests deliberately run in the pre-account compatibility mode.

Account tests opt in explicitly and exercise the default account-enabled behavior.
"""
import pytest

@pytest.fixture(scope='session',autouse=True)
def legacy_pilot_for_existing_tests():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv('UNORDINARY_HOUSEHOLD_AUTH','0')
        yield
