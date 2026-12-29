"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
# mypy: disable-error-code=no-untyped-def

import os
import select
import termios
import tty

from pikaur.pikspect import PikspectPopen, pikspect
from pikaur_test.helpers import PikaurTestCase


class PikspectTest(PikaurTestCase):

    def test_error_argstype(self):
        with self.assertRaises(TypeError):
            pikspect(cmd="echo")  # type: ignore[arg-type]

    def test_basic(self):
        result = pikspect(cmd=["echo", "test"])
        self.assertEqual(result.output, b"")

    def test_capture_output(self):
        result = pikspect(cmd=["echo", "test"], capture_output=True)
        self.assertEqual(result.output, b"test\r\n")

    def test_shell(self):
        result = pikspect(
            cmd=["bash", "-c", "echo foo ; sleep 0.001 ; echo bar"],
            capture_output=True,
        )
        self.assertEqual(result.output, b"foo\r\nbar\r\n")


class PikspectEraseTest(PikaurTestCase):

    BACKSPACE = b"\x08"
    DEL = b"\x7f"

    def _open_pty(self) -> tuple[int, int]:
        master_fd, slave_fd = os.openpty()
        self.addCleanup(os.close, master_fd)
        self.addCleanup(os.close, slave_fd)
        return master_fd, slave_fd

    def setUp(self) -> None:
        super().setUp()
        self.keyboard_fd, self.input_fd = self._open_pty()
        self.master_fd, self.slave_fd = self._open_pty()

        tty.setraw(self.input_fd)

        self.terminal = PikspectPopen(args=["cat"])
        self.terminal.output_file_descriptor = self.master_fd

    @staticmethod
    def _set_erase(file_descriptor: int, erase_char: bytes) -> None:
        attrs = termios.tcgetattr(file_descriptor)
        attrs[tty.CC][termios.VERASE] = erase_char
        termios.tcsetattr(file_descriptor, termios.TCSANOW, attrs)

    def _assert_readable(self, file_descriptor: int) -> None:
        readable, _, _ = select.select([file_descriptor], [], [], 1)
        self.assertTrue(readable, f"Timeout reading from file_descriptor {file_descriptor}")

    def _send(self, keys: bytes) -> bytes:
        self.assertEqual(os.write(self.keyboard_fd, keys), len(keys))

        for _ in keys:
            self._assert_readable(self.input_fd)
            char = self.terminal.user_input_reader(self.input_fd)
            self.assertEqual(os.write(self.master_fd, char), 1)

        self._assert_readable(self.slave_fd)
        return os.read(self.slave_fd, len(keys))

    def test_erase_char(self) -> None:
        for parent_erase, child_erase in (
            (self.BACKSPACE, self.DEL),
            (self.DEL, self.BACKSPACE),
            (self.BACKSPACE, self.BACKSPACE),
            (self.DEL, self.DEL),
            (b"x", b"y"),
        ):
            with self.subTest(parent=parent_erase, child=child_erase):
                self._set_erase(self.input_fd, parent_erase)
                self._set_erase(self.slave_fd, child_erase)

                self.assertEqual(
                    self._send(b"1" + parent_erase + b"2\n"),
                    b"2\n",
                )

    def test_child_switching_to_raw_mode(self) -> None:
        self._set_erase(self.input_fd, self.BACKSPACE)
        self._set_erase(self.slave_fd, self.DEL)

        self.assertEqual(self._send(b"1" + self.BACKSPACE + b"2\n"), b"2\n")

        tty.setraw(self.slave_fd)
        self.assertEqual(self._send(self.BACKSPACE), self.BACKSPACE)
