import unittest
from unittest.mock import patch

from pikaur.extras import remove_orphans


class RemoveOrphansTest(unittest.TestCase):

    def test_get_orphans(self) -> None:
        with (
            patch.object(remove_orphans, "get_pacman_command", return_value=["pacman"]),
            patch.object(remove_orphans, "spawn")as mock_spawn,
        ):
            mock_spawn.return_value.stdout_text = "sl\nexample\n"
            mock_spawn.return_value.stderr_text = ""
            mock_spawn.return_value.returncode = 0

            self.assertEqual(remove_orphans.get_orphans(), ["sl", "example"])

            mock_spawn.assert_called_once_with(["pacman", "-Qtdq"])

    def test_no_orphans(self) -> None:
        with (
            patch.object(remove_orphans, "get_pacman_command", return_value=["pacman"]),
            patch.object(remove_orphans, "spawn") as mock_spawn,
        ):
            mock_spawn.return_value.stdout_text = ""
            mock_spawn.return_value.stderr_text = ""
            mock_spawn.return_value.returncode = 1

            self.assertEqual(remove_orphans.get_orphans(), [])

    def test_skip_removal(self) -> None:
        with (
            patch.object(remove_orphans, "get_orphans", return_value=[]),
            patch.object(remove_orphans, "sudo") as mock_sudo,
            patch.object(remove_orphans, "interactive_spawn") as mock_spawn,
        ):
            remove_orphans.cli()

            mock_sudo.assert_not_called()
            mock_spawn.assert_not_called()

    def test_remove_orphans(self) -> None:
        with (
            patch.object(remove_orphans, "get_orphans", return_value=["sl", "example"]),
            patch.object(remove_orphans, "get_pacman_command", return_value=["pacman"]),
            patch.object(
                remove_orphans,
                "sudo",
                return_value=["sudo", "pacman", "-Rs", "sl", "example"],
            ) as mock_sudo,
            patch.object(remove_orphans, "interactive_spawn") as mock_spawn,
        ):
            mock_spawn.return_value.returncode = 0

            remove_orphans.cli()

            mock_sudo.assert_called_once_with(["pacman", "-Rs", "sl", "example"])
            mock_spawn.assert_called_once_with(["sudo", "pacman", "-Rs", "sl", "example"])
