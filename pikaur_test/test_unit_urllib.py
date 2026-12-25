"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
# mypy: disable-error-code=no-untyped-def

from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from secrets import randbelow
from tempfile import TemporaryDirectory
from threading import Thread

from pikaur.urllib_helper import get_gzip_from_url, read_bytes_from_url
from pikaur_test.helpers import PikaurTestCase


class UrllibTestcase(PikaurTestCase):

    temp_dir: TemporaryDirectory[str]
    server: HTTPServer
    thread: Thread
    url: str

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = TemporaryDirectory()  # pylint: disable=consider-using-with
        temp_path = Path(cls.temp_dir.name)
        cls.server = HTTPServer(
            ("127.0.0.1", 0),
            partial(SimpleHTTPRequestHandler, directory=str(temp_path)),
        )
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        with (temp_path / "index.html").open("w") as fobj:
            fobj.write("Hello World!")
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/index.html"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()
        cls.temp_dir.cleanup()

    @staticmethod
    def _get_random_domain() -> str:
        return f"http://wrong.domain{randbelow(99999999999999)}"

    def test_read_bytes(self):
        result = read_bytes_from_url(self.url, autoretry=False)
        self.assertIn(b"World", result)

    def test_read_bytes_error(self):
        with self.assertRaises(SystemExit):
            read_bytes_from_url(
                self._get_random_domain(), autoretry=False,
            )

    def test_read_bytes_error_optional(self):
        result = read_bytes_from_url(
            self._get_random_domain(), optional=True, autoretry=False,
        )
        self.assertEqual(b"", result)

    def test_read_gzip_error(self):
        with self.assertRaises(SystemExit):
            get_gzip_from_url(
                self.url, autoretry=False,
            )
