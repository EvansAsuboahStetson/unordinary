"""Existing local regression tests deliberately run in the pre-account compatibility mode.

Account tests opt in explicitly and exercise the default account-enabled behavior.
"""
import pytest

@pytest.fixture(scope='session',autouse=True)
def legacy_pilot_for_existing_tests():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv('UNORDINARY_HOUSEHOLD_AUTH','0')
        patch.delenv('UNORDINARY_MEDIA_SOCKET',raising=False)
        patch.setenv('UNORDINARY_TEST_IN_PROCESS_VIDEO','1')
        patch.delenv('UNORDINARY_VIDEO_HOUSEHOLD_MIB',raising=False)
        patch.delenv('UNORDINARY_VIDEO_LIBRARY_MIB',raising=False)
        yield
