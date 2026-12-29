"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
# mypy: disable-error-code=no-untyped-def

from pikaur.pacman import PackageDB, RepositoryNotFoundError
from pikaur_test.helpers import MockPackageDbAlpm, MockPackageDbPacmanSpawn, PikaurTestCase


class PacmanTestCase(PikaurTestCase):

    def test_error_item_bool_get_str(self):
        with self.assertRaises(RepositoryNotFoundError):
            PackageDB.get_repo_priority(repo_name="some_funny_repo_name")

    def test_get_repo_pkg_resolve_multiple_providers(self):
        with (
            MockPackageDbPacmanSpawn(
                PackageDB, stdout_text="reponame/jdk-openjdk", returncode=0,
            ),  # as spawn_mock,
            MockPackageDbAlpm(
                PackageDB, repo_data=[
                    self.create_repo_package(
                        "jdk-openjdk", provides=("java-runtime",), repository="reponame",
                    ),
                ],
            ),
        ):

            found_pkg = PackageDB.get_repo_pkg_resolve("java-runtime")
            self.assertIn("jdk-openjdk", found_pkg.name)
            self.assertEqual("reponame", found_pkg.db.name)

            # not sure whatever we need this one though 🤔
            # spawn_mock.assert_called_with([
            #     "pacman", "--color=never",
            #     "--sync", "java-runtime",
            #     "--print-format", "%r/%n",
            #     "--nodeps", "--nodeps",
            # ])
