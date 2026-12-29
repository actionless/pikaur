"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
# mypy: disable-error-code=no-untyped-def

from contextlib import nullcontext
from io import StringIO
from unittest.mock import patch

from pikaur.pikspect import PikspectPopen, pikspect
from pikaur_test.helpers import PikaurTestCase


class PikspectTest(PikaurTestCase):

    def test_error_argstype(self):
        with self.assertRaises(TypeError):
            pikspect(cmd="echo")  # type: ignore[arg-type]

    def test_backspace_accepts_bs_and_del_terminal_codes(self):
        terminal = PikspectPopen(args=["echo"])
        with (
            patch.object(terminal, "resize_sub_terminal_if_needed"),
            patch("pikaur.pikspect.PrintLock", return_value=nullcontext()),
            patch("pikaur.pikspect.sys.stdout", new_callable=StringIO),
        ):
            for keycode in (b"\x08", b"\x7f"):
                with patch("pikaur.pikspect.os.read", return_value=keycode):
                    self.assertEqual(terminal.user_input_reader(1), b"\x7f")
            with patch("pikaur.pikspect.os.read", return_value=b"2"):
                self.assertEqual(terminal.user_input_reader(1), b"2")

    def test_basic(self):
        result = pikspect(cmd=["echo", "test"])
        self.assertEqual(result.output, b"")
        result = pikspect(cmd=["echo", "test"], capture_output=True)
        self.assertEqual(result.output, b"test\r\n")
        result = pikspect(
            cmd=["bash", "-c", "echo foo ; sleep 0.1 ; echo bar"],
            capture_output=True,
        )
        self.assertEqual(result.output, b"foo\r\nbar\r\n")
