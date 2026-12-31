from pikaur.pacman import get_pacman_command
from pikaur.spawn import spawn, interactive_spawn
from pikaur.privilege import sudo
from pikaur.i18n import translate
from pikaur.pikaprint import print_error, print_stdout


def get_orphans():
    cmd = get_pacman_command() + ["-Qtdq"]
    proc = spawn(cmd)

    output = proc.stdout_text or ""
    error = proc.stderr_text or ""

    if proc.returncode != 0:
        if proc.returncode == 1 and not output and not error:
            return []
        print_error(error.rstrip() or translate("Failed to query orphan packages."))

        raise SystemExit(proc.returncode)

    return output.splitlines()


def cli():
    packages = get_orphans()

    if not packages:
        print(translate("No orphan packages found."))
        return

    cmd = get_pacman_command() + ["-Rs"] + packages

    proc = interactive_spawn(sudo(cmd))
    
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)
