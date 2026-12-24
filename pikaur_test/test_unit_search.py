"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""

from typing import Final
from unittest.mock import MagicMock, patch

from pikaur.aur import AurRPCErrors
from pikaur.exceptions import AURError
from pikaur.pikatypes import AURPackageInfo
from pikaur.search_cli import package_search_thread_aur
from pikaur_test.helpers import PikaurTestCase

AUR_PACKAGES: Final = ("foo", "foo-git", "foo-bar", "foo-bar-git", "bar", "bar-git")


def fake_aur_rpc_search(query: str) -> list[AURPackageInfo]:
    if len(query) == 1:
        raise AURError(url="", error=AurRPCErrors.QUERY_TOO_SMALL)
    return [
        AURPackageInfo(packagebase=name, name=name, version="1-1")
        for name in AUR_PACKAGES
        if query in name
    ]


class SearchMultiwordTest(PikaurTestCase):

    def search_aur(self, *queries: str) -> list[str]:
        with (
            patch(
                "pikaur.search_cli.parse_args",
                return_value=MagicMock(namesonly=False, quiet=True),
            ),
            patch("pikaur.search_cli.aur_rpc_search", side_effect=fake_aur_rpc_search),
            patch("pikaur.search_cli.print_error"),
        ):
            return [pkg.name for pkg in package_search_thread_aur(list(queries))]

    def test_all_words_match(self) -> None:
        self.assertEqual(self.search_aur("foo", "bar", "git"), ["foo-bar-git"])

    def test_word_without_matches(self) -> None:
        """Packages should match all the words, wherever the word without matches is."""
        self.assertEqual(self.search_aur("foo", "git", "nothing"), [])
        self.assertEqual(self.search_aur("nothing", "foo", "git"), [])
        self.assertEqual(self.search_aur("foo", "nothing", "git"), [])

    def test_no_common_matches_after_filter(self) -> None:
        """The word should not be ignored when a filter removes all of its matches."""
        self.assertEqual(self.search_aur("foo-git", "bar", "r"), [])
        self.assertEqual(self.search_aur("foo", "bar", "r"), ["foo-bar", "foo-bar-git"])
