import unittest
from unittest.mock import patch 

from pikaur.extras import remove_orphans


class RemoveOrphansTest(unittest.TestCase):
    
    def test_get_orphans(self):
        with (
            patch.object(
                remove_orphans,
                "get_pacman_command",
                return_value=["pacman"],
            ),
            patch.object(
                remove_orphans,
                "spawn",
            )as mock_spawn,
        ):
            mock_spawn.return_value.stdout_text = "sl\nexample\n"
            mock_spawn.return_value.stderr_text = ""
            mock_spawn.return_value.returncode = 0

            self.assertEqual(
                remove_orphans.get_orphans(),
                ["sl", "example"],
            )

            mock_spawn.assert_called_once_with(
                ["pacman", "-Qtdq"],
            )
