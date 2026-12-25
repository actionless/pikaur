"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
from typing import TYPE_CHECKING

from .args import (
    HelpMessage,
    LiteralArgs,
    get_help,
    get_pikaur_long_opts,
    parse_args,
    reconstruct_args,
)
from .i18n import PIKAUR_NAME, translate
from .pikaprint import (
    ColorsHighlight,
    color_line,
    print_stdout,
)
from .spawn import spawn

if TYPE_CHECKING:
    from typing import Final

FIRST_COLUMN_MARGIN: "Final" = 5
FIRST_COLUMN_WIDTH: "Final" = 18


def _format_options_help(options: list[HelpMessage]) -> str:
    parts: list[str] = []
    indent = "\n" + " " * (FIRST_COLUMN_MARGIN + FIRST_COLUMN_WIDTH)

    for help_msg in options:
        if not help_msg.doc:
            continue

        short_opt = f"-{help_msg.short}," if help_msg.short else ""
        long_opt = f" --{help_msg.long}" if help_msg.long else ""
        placeholder = f" <{help_msg.placeholder}>" if help_msg.placeholder else ""
        padding = FIRST_COLUMN_WIDTH - len(long_opt) - len(placeholder)

        parts.extend([
            "\n" if parts else "",
            color_line(f"{short_opt:>{FIRST_COLUMN_MARGIN}}", ColorsHighlight.green),
            color_line(long_opt, ColorsHighlight.cyan),
            color_line(placeholder, ColorsHighlight.yellow),
            " " * padding if padding > 0 else indent,
            help_msg.doc,
        ])

    return "".join(parts)


def cli_print_help() -> None:
    args = parse_args()

    if not (args.pkgbuild or args.getpkgbuild or args.extras):
        proc = spawn([
            args.pacman_path,
            *reconstruct_args(args, ignore_args=get_pikaur_long_opts()),
        ])
        if not proc.stdout_text:
            no_response_from_pacman = translate("No response from Pacman")
            raise RuntimeError(no_response_from_pacman)
        pacman_help = proc.stdout_text.replace(
            "pacman", PIKAUR_NAME,
        ).replace(
            "options:",
            "\n" + color_line(translate("Common pacman options:"), ColorsHighlight.blue),
        )
    else:
        pacman_help = ""

    if LiteralArgs.HELP in pacman_help:
        pacman_help += (
            "\n"
            + translate("pikaur-specific operations:") + "\n    "
            + translate("pikaur {-P --pkgbuild}    [options] [file(s)]") + "\n    "
            + translate("pikaur {-G --getpkgbuild} [options] <package(s)>") + "\n    "
            + translate("pikaur {-X --extras}      [options] [package(s)]")
        )
    if args.pkgbuild:
        pacman_help = (
            translate("usage:  pikaur {-P --pkgbuild} [options] <file(s)>") + "\n\n" +
            translate(
                "All common pacman options as when doing `pacman -U <pkg_file>`. See `pacman -Uh`.",
            )
        )
    if args.getpkgbuild:
        pacman_help = (
            translate("usage:  pikaur {-G --getpkgbuild} [options] <package(s)>")
        )
    if args.extras:
        pacman_help = (
            translate("usage:  pikaur {-X --extras} [options] [package(s)]")
        )

    pikaur_options_help = get_help()

    print_stdout("".join([
        pacman_help,
        (
            "\n" + color_line(translate("Pikaur-specific options:"), ColorsHighlight.blue) + "\n"
            if pikaur_options_help else
            ""
        ),
        _format_options_help(pikaur_options_help),
    ]))
