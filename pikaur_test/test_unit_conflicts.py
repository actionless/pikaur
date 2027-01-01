"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
# mypy: disable-error-code=no-untyped-def

from unittest.mock import patch

from pikaur import conflicts
from pikaur.pikatypes import AURInstallInfo, AURPackageInfo
from pikaur_test.helpers import PikaurTestCase


class ConflictsTest(PikaurTestCase):

    def test_find_aur_conflicts_keeps_both_directions(self):
        # "newpkg" conflicts with installed "oldpkg", and installed
        # "otherpkg" conflicts with "newpkg": both must be reported,
        # the second direction must not overwrite the first.
        aur_pkg = AURPackageInfo(
            packagebase="newpkg",
            name="newpkg",
            version="1",
            conflicts=["oldpkg"],
        )
        local_pkgs = {
            "oldpkg": self.create_local_package("oldpkg"),
            "otherpkg": self.create_local_package("otherpkg", conflicts=("newpkg", )),
        }
        with (
            patch.object(conflicts, "find_repo_deps_of_aur_pkgs", return_value=[]),
            patch.object(
                conflicts.PackageDB, "get_local_dict", return_value=local_pkgs,
            ),
            patch.object(
                conflicts.PackageDB, "get_local_provided_dict", return_value={},
            ),
            patch.object(conflicts, "get_remote_package_version", return_value="1"),
        ):
            result = conflicts.find_aur_conflicts(
                [AURInstallInfo(package=aur_pkg)],
                repo_packages_names=[],
                skip_checkdeps_for_pkgnames=[],
            )
        self.assertEqual(result, {"newpkg": ["oldpkg", "otherpkg"]})
