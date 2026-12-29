"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""

from typing import Any
from unittest.mock import MagicMock, patch

from pikaur.exceptions import DependencyError
from pikaur.pacman import PackageDB, find_sysupgrade_packages
from pikaur_test.helpers import MockPackageDbPacmanSpawn, PikaurTestCase

BROKEN_DEP_ERROR = (
    "error: failed to prepare transaction (could not satisfy dependencies)\n"
    ":: installing qemu-common (9.2.0-1) breaks dependency "
    "'qemu-common=9.1.2-1' required by qemu-system-cris\n"
)


def _pacman(cmd: list[str], *_args: Any, **_kwargs: Any) -> MagicMock:
    if "qemu-common=9.1.2-1" in cmd:
        return MagicMock(returncode=0, stdout_text="extra/qemu-common", stderr_text="")
    return MagicMock(returncode=1, stdout_text="", stderr_text=BROKEN_DEP_ERROR)


class SysupgradeConflictTest(PikaurTestCase):

    def find_packages(
            self, conflicts: tuple[str, ...], found_conflicts: dict[str, list[str]],
    ) -> list[str]:
        new_pkg = self.create_repo_package("qemu-common")
        new_pkg.conflicts = list(conflicts)
        local_pkg = self.create_repo_package("qemu-system-cris")
        with (
            MockPackageDbPacmanSpawn(PackageDB, mock_function=_pacman),
            patch("pikaur.pacman.parse_args", return_value=MagicMock(sysupgrade=1)),
            patch("pikaur.pacman.get_pacman_command", return_value=["pacman"]),
            patch.object(PackageDB, "get_repo_dict", return_value={"extra/qemu-common": new_pkg}),
            patch.object(PackageDB, "get_repo_pkg_exact", return_value=new_pkg),
            patch.object(PackageDB, "get_local_dict", return_value={local_pkg.name: local_pkg}),
        ):
            return [
                pkg.name
                for pkg in find_sysupgrade_packages(found_conflicts=found_conflicts)
            ]

    def test_conflicting_local_package(self) -> None:
        found_conflicts: dict[str, list[str]] = {}
        names = self.find_packages(("qemu-system-cris", ), found_conflicts)
        self.assertEqual(names, ["qemu-common"])
        self.assertEqual(found_conflicts, {"qemu-common": ["qemu-system-cris"]})

    def test_broken_dependency_without_conflict(self) -> None:
        found_conflicts: dict[str, list[str]] = {}
        with self.assertRaises(DependencyError):
            self.find_packages((), found_conflicts)
        self.assertEqual(found_conflicts, {})
