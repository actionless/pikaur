"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
# mypy: disable-error-code=no-untyped-def

from unittest import mock

from pikaur.pacman import PackageDB, RepositoryNotFoundError
from pikaur_test.helpers import PikaurTestCase, PyAlpmMock, PyAlpmPackageMock


class PacmanTestCase(PikaurTestCase):

    def test_error_item_bool_get_str(self):
        with self.assertRaises(RepositoryNotFoundError):
            PackageDB.get_repo_priority(repo_name="some_funny_repo_name")

    def test_find_repo_package_multiple_providers(self):
        pacman_reply = mock.MagicMock(
            stdout_text="reponame/jdk-openjdk", returncode=0,
        )
        pyalpm_pkgs = [
            self.create_repo_package(
                "jdk-openjdk", provides=("java-runtime",), repository="reponame",
            ),
        ]

        with (
            mock.patch.object(PackageDB, "_pacman_pformat_cache", new={}),
            mock.patch("pikaur.pacman.spawn", return_value=pacman_reply),  # as spawn_mock,

            mock.patch.object(PackageDB, "_packages_list_cache", new={}),
            mock.patch.object(PackageDB, "_packages_dict_cache", new={}),
            mock.patch.object(PackageDB, "get_alpm_handle", return_value=PyAlpmMock(pyalpm_pkgs)),
            mock.patch("pikaur.pacman.pyalpm.Package", new=PyAlpmPackageMock),
        ):
            # Actual testcase starts here 😸

            found_pkg = PackageDB.find_repo_package("java-runtime")
            self.assertIn("jdk-openjdk", found_pkg.name)
            self.assertEqual("reponame", found_pkg.db.name)

            # not sure whatever we need this one though 🤔
            # spawn_mock.assert_called_with([
            #     "pacman", "--color=never",
            #     "--sync", "java-runtime",
            #     "--print-format", "%r/%n",
            #     "--nodeps", "--nodeps",
            # ])
