"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""

from unittest.mock import MagicMock, patch

from pikaur.install_info_fetcher import InstallInfoFetcher
from pikaur.pacman import PackageDB, ProvidedDependency
from pikaur.pikatypes import AURInstallInfo, AURPackageInfo, RepoInstallInfo
from pikaur.version import VersionMatcher
from pikaur_test.helpers import PikaurTestCase


class MarkDependentTest(PikaurTestCase):

    def mark_dependent(
            self,
            *,
            repo_deps: list[RepoInstallInfo],
            aur_updates: list[AURInstallInfo],
            aur_deps: list[AURInstallInfo],
    ) -> None:
        nodejs = self.create_repo_package("nodejs")
        with (
            patch("pikaur.install_info_fetcher.parse_args", return_value=MagicMock(sysupgrade=0)),
            patch.object(InstallInfoFetcher, "get_all_packages_info"),
            patch.object(PackageDB, "get_local_dict", return_value={}),
            patch.object(PackageDB, "get_local_pkgnames", return_value=[]),
            patch.object(PackageDB, "get_repo_provided_dict", return_value={
                "nodejs": [ProvidedDependency(
                    name="nodejs", package=nodejs, version_matcher=VersionMatcher("nodejs"),
                )],
            }),
        ):
            fetcher = InstallInfoFetcher(
                install_package_names=["arduino-ide"],
                not_found_repo_pkgs_names=[],
                manually_excluded_packages_names=[],
                pkgbuilds_packagelists={},
            )
            fetcher.repo_packages_install_info = []
            fetcher.new_repo_deps_install_info = repo_deps
            fetcher.repo_replacements_install_info = []
            fetcher.thirdparty_repo_packages_install_info = []
            fetcher.new_thirdparty_repo_deps_install_info = []
            fetcher.thirdparty_repo_replacements_install_info = []
            fetcher.aur_updates_install_info = aur_updates
            fetcher.aur_deps_install_info = aur_deps
            fetcher.mark_dependent()

    def test_aur_dep_keeps_its_name(self) -> None:
        """AUR dep also providing a repo dep should not be renamed to it (issue #938)."""
        yarn = RepoInstallInfo(package=self.create_repo_package("yarn", depends=("nodejs", )))
        arduino = AURInstallInfo(package=AURPackageInfo(
            packagebase="arduino-ide", name="arduino-ide", version="2.3.11-1",
            makedepends=["nodejs-lts-iron-bin", "yarn"],
        ))
        nodejs_lts = AURInstallInfo(package=AURPackageInfo(
            packagebase="nodejs-lts-iron-bin", name="nodejs-lts-iron-bin", version="20.20.2-1",
            provides=["nodejs=20.20.2"],
        ))
        self.mark_dependent(repo_deps=[yarn], aur_updates=[arduino], aur_deps=[nodejs_lts])
        self.assertEqual(nodejs_lts.name, "nodejs-lts-iron-bin")
        self.assertEqual(nodejs_lts.new_version, "20.20.2-1")
        self.assertIsNone(nodejs_lts.provided_by)
        self.assertEqual(
            {info.name for info in nodejs_lts.required_by or ()}, {"arduino-ide", "yarn"},
        )

    def test_repo_provider_is_marked(self) -> None:
        """Repo package chosen as a provider should be shown under the requested name."""
        nodejs_lts = RepoInstallInfo(
            package=self.create_repo_package("nodejs-lts-jod", provides=("nodejs=22.0.0", )),
        )
        arduino = AURInstallInfo(package=AURPackageInfo(
            packagebase="arduino-ide", name="arduino-ide", version="2.3.11-1",
            makedepends=["nodejs"],
        ))
        self.mark_dependent(repo_deps=[nodejs_lts], aur_updates=[arduino], aur_deps=[])
        self.assertEqual(nodejs_lts.name, "nodejs")
        self.assertEqual(nodejs_lts.new_version, "")
        self.assertEqual([pkg.name for pkg in nodejs_lts.provided_by or ()], ["nodejs"])


class GitReposPackagesTest(PikaurTestCase):

    def test_git_repos_packages_are_not_updated_from_aur(self) -> None:
        """Packages from the configured git repos should not be looked for in AUR."""
        updates = [
            AURInstallInfo(package=AURPackageInfo(packagebase=name, name=name, version="2-1"))
            for name in ("from-aur", "from-git-repo")
        ]
        with (
            patch("pikaur.install_info_fetcher.parse_args", return_value=MagicMock(sysupgrade=0)),
            patch.object(InstallInfoFetcher, "get_all_packages_info"),
            patch.object(InstallInfoFetcher, "exclude_ignored_packages"),
            patch.object(InstallInfoFetcher, "package_is_ignored", return_value=False),
            patch.object(PackageDB, "get_local_dict", return_value={}),
            patch("pikaur.install_info_fetcher.find_aur_packages", return_value=([], [])),
            patch(
                "pikaur.install_info_fetcher.find_aur_updates",
                return_value=(updates, ["not-in-aur", "from-git-repo-only"], {}),
            ),
            patch("pikaur.install_info_fetcher.print_not_found_packages") as print_not_found,
        ):
            fetcher = InstallInfoFetcher(
                install_package_names=[],
                not_found_repo_pkgs_names=[],
                manually_excluded_packages_names=[],
                pkgbuilds_packagelists={},
                git_repos_pkgnames=["from-git-repo", "from-git-repo-only"],
            )
            fetcher.aur_updates_install_info = []
            fetcher.args = MagicMock(sysupgrade=1)
            fetcher.get_aur_pkgs_info([])
        self.assertEqual([info.name for info in fetcher.aur_updates_install_info], ["from-aur"])
        print_not_found.assert_called_once_with(["not-in-aur"])
