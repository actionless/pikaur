"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
# mypy: disable-error-code=no-untyped-def

import sys
from unittest import mock

from pikaur.args import parse_args
from pikaur.main import OutputEncodingWrapper, cli_dynamic_select
from pikaur.pikatypes import AURPackageInfo
from pikaur_test.helpers import PikaurTestCase


class MainHelperFuncsTest(PikaurTestCase):

    def test_dynamic_select_as_root(self):
        packages = [
            AURPackageInfo(name=name, packagebase=name, version="1.0")
            for name in ["test-search-first", "test-search-selected"]
        ]

        with (
                mock.patch("sys.argv", new=[
                    "pikaur", "--user-id=953", "--group-id=953", "--color=never", "search-term",
                ]),
                mock.patch("pikaur.args.CachedArgs.args", new=None),
                mock.patch("pikaur.main.RunningAsRoot", return_value=True),
                mock.patch("pikaur.main.search_packages", return_value=packages),
                mock.patch("pikaur.main.get_multiple_numbers_input", return_value=[2]),
                mock.patch("pikaur.main.InstallPackagesCLI") as install,
        ):
            self.assertEqual(parse_args().positional, ["search-term"])
            cli_dynamic_select()

            install.assert_called_once_with()
            args = parse_args()
            self.assertEqual(args.positional, ["aur/test-search-selected"])
            self.assertTrue(args.sync)
            self.assertFalse(args.interactive_package_select)
            self.assertEqual(args.user_id, 953)
            self.assertEqual(args.group_id, 953)

    def test_output_encoding_wrapper(self):
        real_stdout = sys.stdout
        real_stderr = sys.stderr
        with OutputEncodingWrapper():
            # self.assertNotEqual(real_stderr, sys.stderr)

            # fails if testrunner (like nosetests) capturing output:
            # self.assertNotEqual(real_stdout, sys.stdout)

            print("test")
        self.assertEqual(real_stdout, sys.stdout)
        self.assertEqual(real_stderr, sys.stderr)

    def test_output_encoding_wrapper_2(self):
        real_stdout = sys.stdout
        real_stderr = sys.stderr
        with (
                self.assertRaises(SystemExit),
                OutputEncodingWrapper(),
        ):
            # self.assertNotEqual(real_stderr, sys.stderr)

            # fails if testrunner (like nosetests) capturing output:
            # self.assertNotEqual(real_stdout, sys.stdout)

            raise RuntimeError("test")  # ruff: ignore[string-literal-in-exception]
        self.assertEqual(real_stdout, sys.stdout)
        self.assertEqual(real_stderr, sys.stderr)

    def test_output_encoding_wrapper_ascii(self):
        with mock.patch("pikaur.main.DEFAULT_INPUT_ENCODING", new="ascii"):
            real_stdout = sys.stdout
            real_stderr = sys.stderr
            with OutputEncodingWrapper():
                # self.assertNotEqual(real_stderr, sys.stderr)

                # fails if testrunner (like nosetests) capturing output:
                # self.assertNotEqual(real_stdout, sys.stdout)

                print("test")
            self.assertEqual(real_stdout, sys.stdout)
            self.assertEqual(real_stderr, sys.stderr)
