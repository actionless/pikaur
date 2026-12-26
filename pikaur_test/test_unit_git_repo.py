"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from pikaur.git_repo import (
    ThirdPartyGitRepo,
    get_configured_git_repos,
    get_git_repo_dirname,
    is_git_url,
    sync_git_repo,
)
from pikaur.install_cli import InstallPackagesCLI
from pikaur.pacman import PackageDB
from pikaur.spawn import spawn
from pikaur.srcinfo import SrcInfo
from pikaur.updates import find_git_repos_updates
from pikaur_test.helpers import PikaurTestCase


class GitRepoUrlTest(PikaurTestCase):

    def test_is_git_url(self) -> None:
        for url in (
                "https://github.com/user/repo.git",
                "ssh://git@example.com:2222/user/repo",
                "file:///tmp/repo",
                "git@github.com:user/repo.git",
        ):
            with self.subTest(url=url):
                self.assertTrue(is_git_url(url))
        for path in ("PKGBUILD", "./PKGBUILD", "/some/user@host/PKGBUILD", "../some dir/PKGBUILD"):
            with self.subTest(path=path):
                self.assertFalse(is_git_url(path))

    def test_dirname(self) -> None:
        for url, expected_dirname in (
                ("https://github.com/user/repo.git", "github.com:user:repo"),
                ("https://github.com/user/repo/", "github.com:user:repo"),
                ("https://user:password@example.com/repo.git", "example.com:repo"),
                ("git@github.com:user/repo.git", "github.com:user:repo"),
                ("file:///srv/git/repo", "localhost:srv:git:repo"),
        ):
            with self.subTest(url=url):
                self.assertEqual(get_git_repo_dirname(url), expected_dirname)

    def test_configured_repos(self) -> None:
        with mock.patch("pikaur.git_repo.PikaurConfig") as config:
            config.return_value.sync.GitRepos.get_str.return_value = ""
            self.assertEqual(get_configured_git_repos(), [])
            config.return_value.sync.GitRepos.get_str.return_value = "https://a/b, https://c/d,"
            self.assertEqual(get_configured_git_repos(), ["https://a/b", "https://c/d"])


class ThirdPartyGitRepoTest(PikaurTestCase):
    """Test cloning and updating of the real (but local) git repo."""

    source_path: Path
    url: str

    def setUp(self) -> None:
        super().setUp()
        temp_dir = TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        temp_path = Path(temp_dir.name)
        self.source_path = temp_path / "source"
        self.url = f"file://{self.source_path}"
        # default branch in AUR is always `master` - make sure it's not required here:
        self.git("init", "--initial-branch=main", str(self.source_path), path=temp_path)
        for patcher in (
                mock.patch("pikaur.git_repo.GitReposPath", return_value=temp_path / "git_repos"),
                mock.patch("pikaur.git_repo.isolate_root_cmd", side_effect=lambda cmd: cmd),
                mock.patch("pikaur.git_repo.wrap_proxy_env", side_effect=lambda cmd: cmd),
                # don't require `makepkg`, .SRCINFO is being committed by the tests instead:
                mock.patch.object(SrcInfo, "regenerate"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def git(self, *args: str, path: Path | None = None) -> str:
        result = spawn([
            "git", "-C", str(path or self.source_path),
            "-c", "user.name=Pikaur Test",
            "-c", "user.email=pikaur-test@example.com",
            "-c", "commit.gpgsign=false",
            *args,
        ])
        self.assertEqual(result.returncode, 0, result.stderr_text)
        return (result.stdout_text or "").strip()

    def commit_pkg(self, name: str, version: str, *, subdir: str = ".") -> str:
        pkg_path = self.source_path / subdir
        pkg_path.mkdir(exist_ok=True)
        (pkg_path / "PKGBUILD").write_text(f"pkgname={name}\npkgver={version}\npkgrel=1\n")
        (pkg_path / ".SRCINFO").write_text(
            f"pkgbase = {name}\n\tpkgver = {version}\n\tpkgrel = 1\n\npkgname = {name}\n",
        )
        self.git("add", ".")
        self.git("commit", "-m", f"{name}: {version}")
        return self.git("rev-parse", "HEAD")

    def sync(self) -> ThirdPartyGitRepo:
        repo, success = sync_git_repo(self.url)
        self.assertTrue(success)
        return repo

    def test_single_package_repo(self) -> None:
        first_hash = self.commit_pkg("foo", "1")
        repo = self.sync()
        self.assertEqual(repo.find_pkgbuilds(), [repo.path / "PKGBUILD"])
        self.assertEqual(repo.current_hash, first_hash)

        # changes in the generated .SRCINFO shouldn't prevent from pulling:
        (repo.path / ".SRCINFO").write_text("changed")
        second_hash = self.commit_pkg("foo", "2")
        self.assertEqual(self.sync().current_hash, second_hash)
        self.assertIn("pkgver=2", (repo.path / "PKGBUILD").read_text())

    def test_multiple_packages_repo(self) -> None:
        foo_hash = self.commit_pkg("foo", "1", subdir="foo")
        bar_hash = self.commit_pkg("bar", "1", subdir="bar")
        (self.source_path / "docs").mkdir()
        repo = self.sync()
        self.assertEqual(
            repo.find_pkgbuilds(),
            [repo.path / "bar/PKGBUILD", repo.path / "foo/PKGBUILD"],
        )
        # each package should be reviewed only when it was changed itself:
        self.assertEqual(ThirdPartyGitRepo(repo.path / "foo").current_hash, foo_hash)
        self.assertEqual(ThirdPartyGitRepo(repo.path / "bar").current_hash, bar_hash)

    def test_failed_clone(self) -> None:
        _repo, success = sync_git_repo(f"{self.url}-which-does-not-exist")
        self.assertFalse(success)

    def test_get_pkgbuilds_for_install(self) -> None:
        self.git("commit", "--allow-empty", "-m", "Initial commit")
        with self.assertRaises(SystemExit):
            InstallPackagesCLI.get_pkgbuilds_from_git_repo(self.url)
        self.commit_pkg("foo", "1")
        self.assertEqual(
            InstallPackagesCLI.get_pkgbuilds_from_git_repo(self.url),
            [self.sync().path / "PKGBUILD"],
        )

    def find_updates(
            self, installed: dict[str, str], ignored: list[str] | None = None,
    ) -> tuple[dict[str, list[str]], list[str]]:
        local_packages = {
            name: self.create_repo_package(name, version=version)
            for name, version in installed.items()
        }
        with (
                mock.patch("pikaur.updates.get_configured_git_repos", return_value=[self.url]),
                mock.patch(
                    "pikaur.updates.find_packages_not_from_repo", return_value=list(installed),
                ),
                mock.patch(
                    "pikaur.updates.get_ignored_pkgnames_from_patterns", return_value=ignored or [],
                ),
                mock.patch("pikaur.updates.print_ignored_package"),
                mock.patch.object(PackageDB, "get_local_dict", return_value=local_packages),
        ):
            return find_git_repos_updates()

    def test_find_updates(self) -> None:
        for name in ("old", "actual", "ignored", "not-installed"):
            self.commit_pkg(name, "2", subdir=name)
        updates, found_pkg_names = self.find_updates(
            {"old": "1-1", "actual": "2-1", "ignored": "1-1", "from-aur": "1-1"},
            ignored=["ignored"],
        )
        repo_path = self.sync().path
        self.assertEqual(updates, {str(repo_path / "old/PKGBUILD"): ["old"]})
        self.assertCountEqual(found_pkg_names, ["old", "actual", "ignored"])

    def test_no_configured_repos(self) -> None:
        with mock.patch("pikaur.updates.get_configured_git_repos", return_value=[]):
            self.assertEqual(find_git_repos_updates(), ({}, []))
