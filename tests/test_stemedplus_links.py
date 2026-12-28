# SPDX-License-Identifier: AGPL-3.0-or-later
"""Links that invite researchers to join STEMEd+ Commons and set up a profile."""
from oem import datasets as D


def test_profile_and_join_links():
    assert D.PROFILE_HELPER_URL == "https://stemedplus.github.io/stemed-start-here/profile-helper/"
    assert D.STEMEDPLUS_JOIN_URL == "https://stemedplus.org/join-stemed/"
