"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""

import argparse
import sys
from pprint import pformat
from typing import TYPE_CHECKING, Any, Final, NamedTuple, NoReturn

from .argparse_extras import ArgumentParserWithUnknowns
from .config import PikaurConfig, UserCacheRoot, UserDataRoot, decoration
from .i18n import PIKAUR_NAME, translate, translate_many

if TYPE_CHECKING:
    from collections.abc import Callable

PossibleArgValuesTypes = list[str] | str | bool | int | None


class Arg(NamedTuple):
    short: str | None
    long: str | None
    default: PossibleArgValuesTypes
    doc: str | None = None
    placeholder: str | None = None
    help_only: bool = False


ArgSchema = list[Arg]


class HelpMessage(NamedTuple):
    short: str | None
    long: str | None
    doc: str | None
    placeholder: str | None = None


class IncompatibleArgumentsError(Exception):
    pass


class MissingArgumentError(Exception):
    pass


FLAG_READ_STDIN: "Final" = "-"

ANY_OPERATION: "Final" = "*"


PIKAUR_STATIC_EXECUTABLE_NAME: "Final" = "pikaur-static"


class LiteralArgs:
    NOCONFIRM: "Final" = "--noconfirm"
    HELP: "Final" = "--help"


class ColorFlagValues:
    ALWAYS: "Final" = "always"
    NEVER: "Final" = "never"


PACMAN_ACTIONS: Final[ArgSchema] = [
    Arg("S", "sync", None, None),
    Arg("Q", "query", None, None),
    Arg("D", "database", None, None),
    Arg("F", "files", None, None),
    Arg("R", "remove", None, None),
    Arg("T", "deptest", None, None),
    Arg("U", "upgrade", None, None),
    Arg("V", "version", None, None),
    Arg("h", "help", None, None),
]

PIKAUR_ACTIONS: Final[ArgSchema] = [
    Arg("P", "pkgbuild", None, None),
    Arg("G", "getpkgbuild", None, None),
    Arg("X", "extras", None, None),
    Arg(None, "interactive_package_select", None, None),
]

ALL_PACMAN_ACTIONS: Final[list[str]] = [
    schema[1] for schema in PACMAN_ACTIONS
    if schema[1] is not None
]
ALL_PIKAUR_ACTIONS: Final[list[str]] = [
    schema[1] for schema in PIKAUR_ACTIONS
    if schema[1] is not None
]
ALL_ACTIONS: "Final[list[str]]" = ALL_PACMAN_ACTIONS + ALL_PIKAUR_ACTIONS
LIST_ALL_ACTIONS: "Final[str]" = "_ALL_"


PACMAN_APPEND_OPTS: "Final[ArgSchema]" = [
    Arg(None, "ignore", None, None),
    Arg(None, "ignoregroup", None, None),  # @TODO
    Arg(None, "overwrite", None, None),
    Arg(None, "assume-installed", None, None),  # @TODO
]


ARG_DEPENDS: "Final[dict[str, dict[str, list[str]]]]" = {
    "query": {
        "upgrades": ["aur", "repo"],
    },
    ANY_OPERATION: {
        "user_id": ["group_id"],
        "group_id": ["user_id"],
    },
}

ARG_CONFLICTS: "Final[dict[str, dict[str, list[str]]]]" = {
    "sync": {
        "search": ["list", "l"],
    },
}


def print_stderr(msg: str | None = None) -> None:
    sys.stderr.write(f'{msg or ""}\n')


def pprint_stderr(msg: "Any") -> None:
    print_stderr(pformat(msg))


def print_error(message: str = "") -> None:
    print_stderr(
        " ".join((
            decoration(),
            translate("error:"),
            message,
        )),
    )


def _get_app_name() -> str:
    return sys.argv[0] if sys.argv else "pikaur"


def get_pacman_bool_opts(action: str | None = None) -> ArgSchema:
    if action == LIST_ALL_ACTIONS:
        result = []
        for each_action in ALL_PACMAN_ACTIONS:
            result += get_pacman_bool_opts(each_action)
        return list(set(result))
    result = []
    if action in {"sync", "interactive_package_select"}:
        result += [
            Arg("g", "groups", None, None),
            Arg("w", "downloadonly", None, None),
        ]
    if action == "query":
        result += [
            Arg("u", "upgrades", None, None),
            Arg("o", "owns", None, None),
        ]
    if action in {"query", "sync"}:
        result += [
            Arg("s", "search", None, None),
        ]
    if action in {"query", "sync", "interactive_package_select"}:
        result += [
            Arg("l", "list", None, None),
        ]
    result += [
        Arg("q", "quiet", default=False, doc=None),
        Arg("v", "verbose", None, None),
        Arg(None, "debug", None, None),
        Arg(None, "noconfirm", None, None),
        Arg(None, "needed", default=False, doc=None),
    ]
    return result


def get_pikaur_bool_opts(action: str | None = None) -> ArgSchema:
    result: ArgSchema = []
    if PIKAUR_NAME == PIKAUR_STATIC_EXECUTABLE_NAME:
        result += [
            Arg(
                None, "force-pacman-cli-db",
                None,
                translate("use pacman-cli-based fallback alpm database reader"),
            ),
        ]
    if action == LIST_ALL_ACTIONS:
        for each_action in ALL_ACTIONS:
            result += get_pikaur_bool_opts(each_action)
        return list(set(result))
    if action in {"sync", "pkgbuild", "query", "interactive_package_select"}:
        result += [
            Arg(
                "a", "aur", None,
                translate("query packages from AUR only"),
            ),
        ]
    if action in {"sync", "pkgbuild", "interactive_package_select"}:
        result += [
            Arg(
                "k", "keepbuild", PikaurConfig().build.KeepBuildDir.get_bool(),
                translate("don't remove build dir after the build"),
            ),
            Arg(
                None, "keepbuilddeps", PikaurConfig().build.KeepBuildDeps.get_bool(),
                translate("don't remove build dependencies between and after the builds"),
            ),
            Arg(
                "o", "repo", None, translate("query packages from repository only"),
            ),
            Arg(
                None, "noedit", PikaurConfig().review.NoEdit.get_bool(),
                translate("don't prompt to edit PKGBUILDs and other build files"),
            ),
            Arg(
                None, "edit", None,
                translate("prompt to edit PKGBUILDs and other build files"),
            ),
            Arg(
                None, "rebuild", None,
                translate("always rebuild AUR packages"),
            ),
            Arg(
                None, "skip-failed-build", PikaurConfig().build.SkipFailedBuild.get_bool(),
                translate("skip failed builds"),
            ),
            Arg(
                None, "hide-build-log", None,
                translate("hide build log"),
            ),
            Arg(
                None, "skip-aur-pull", None,
                translate("don't pull already cloned PKGBUILD"),
            ),
        ]
    if action in {"sync", "interactive_package_select"}:
        result += [
            Arg(
                None, "namesonly", default=False,
                doc=translate("search only in package names"),
            ),
            Arg(
                None, "nodiff", PikaurConfig().review.NoDiff.get_bool(),
                translate("don't prompt to show the build files diff"),
            ),
            Arg(
                None, "ignore-outofdate", PikaurConfig().sync.IgnoreOutofdateAURUpgrades.get_bool(),
                translate("ignore AUR packages' updates which marked 'outofdate'"),
            ),
        ]
    if action == "query":
        result += [
            Arg(
                None, "repo", None,
                translate("query packages from repository only"),
            ),
        ]
    if action == "getpkgbuild":
        result += [
            Arg(
                "d", "deps", None,
                translate("download also AUR dependencies"),
            ),
        ]
    if action == "pkgbuild":
        result += [
            Arg(
                "i", "install", None,
                translate("install built package"),
            ),
        ]
    if action == "extras":
        result += [
            Arg(
                "d", "dep-tree",
                None,
                translate("visualize package dependency tree"),
            ),
            Arg(
                "t", "req-tree",
                None,
                translate("visualize package requirements tree"),
            ),
            Arg(
                "o", "remove-orphans",
                None,
                translate("remove orphans packages."),
            ),
            Arg(
                "q", "quiet", None,
                translate("less verbose output"),
                help_only=True,
            ),
            Arg(
                "s", "say",
                None,
                translate(
                    "pika-print message in decorated balloon."
                    " See `{pikaur} -Xsh` for more options.",
                ).format(pikaur=_get_app_name()),
            ),
        ]
    result += [
        Arg(
            None, "print-commands", PikaurConfig().ui.PrintCommands.get_bool(),
            translate("print spawned by pikaur subshell commands"),
        ),
        Arg(
            None, "pikaur-debug", None,
            translate("show only debug messages specific to pikaur"),
        ),
        # undocumented options:
        Arg(None, "print-args-and-exit", None, None),
        Arg(None, "internal-url-fetch", None, None),
    ]
    return result


def get_pacman_str_opts(action: str | None = None) -> ArgSchema:
    if action == LIST_ALL_ACTIONS:
        result = []
        for each_action in ALL_PACMAN_ACTIONS:
            result += get_pacman_str_opts(each_action)
        return list(set(result))
    return [
        Arg(None, "color", None, None),
        Arg("b", "dbpath", None, None),
        Arg("r", "root", None, None),
        Arg(None, "arch", None, None),  # @TODO
        Arg(None, "cachedir", None, None),  # @TODO
        Arg(None, "config", None, None),
        Arg(None, "gpgdir", None, None),
        Arg(None, "hookdir", None, None),
        Arg(None, "logfile", None, None),
        Arg(None, "print-format", None, None),  # @TODO
    ]


def get_pikaur_str_opts(action: str | None = None) -> ArgSchema:
    result: ArgSchema = [
        Arg(
            None, "home-dir",
            None,
            translate("alternative home directory location"),
            "path",
        ),
        Arg(
            None, "xdg-cache-home",
            str(UserCacheRoot()),
            translate("alternative package cache directory location"),
            "path",
        ),
        Arg(
            None, "xdg-config-home",
            None,
            translate("alternative configuration file directory location"),
            "path",
        ),
        Arg(
            None, "xdg-data-home",
            str(UserDataRoot()),
            translate("alternative database directory location"),
            "path",
        ),
        Arg(
            None, "preserve-env",
            PikaurConfig().misc.PreserveEnv.get_str(),
            translate("preserve environment variables (comma-separated) or '*' to preserve all"),
            "env1,env2",
        ),
        Arg(
            None, "pacman-path",
            PikaurConfig().misc.PacmanPath.get_str(),
            translate("override path to pacman executable"),
            "path",
        ),
    ]
    if PIKAUR_NAME == PIKAUR_STATIC_EXECUTABLE_NAME:
        result += [
            Arg(
                None, "pacman-conf-path",
                "pacman-conf",
                translate("override path to pacman-conf executable"),
                "path",
            ),
        ]
    if action == LIST_ALL_ACTIONS:
        for each_action in ALL_ACTIONS:
            result += get_pikaur_str_opts(each_action)
        return list(set(result))
    if action in {"sync", "pkgbuild", "interactive_package_select"}:
        result += [
            Arg(
                None, "mflags",
                None,
                translate("cli args to pass to makepkg"),
                "--flag1,--flag2",
            ),
            Arg(
                None, "makepkg-config",
                None,
                translate("path to custom makepkg config"),
                "path",
            ),
            Arg(
                None, "makepkg-path",
                None,
                translate("override path to makepkg executable"),
                "path",
            ),
            Arg(
                None, "pikaur-config",
                None,
                translate("path to custom pikaur config"),
                "path",
            ),
            Arg(
                None, "build-gpgdir",
                PikaurConfig().build.GpgDir.get_str(),
                translate("set GnuPG home directory used when validating package sources"),
                "path",
            ),
            Arg(
                None, "privilege-escalation-target",
                PikaurConfig().misc.PrivilegeEscalationTarget.get_str(),
                "choices: pikaur, pacman",
                "name",
            ),
        ]
    if action == "getpkgbuild":
        result += [
            Arg(
                "o", "output-dir",
                None,
                translate("path where to clone PKGBUILDs"),
                "path",
            ),
        ]
    return result


def get_pikaur_int_opts(action: str | None = None) -> ArgSchema:
    result = []
    if action == LIST_ALL_ACTIONS:
        for each_action in ALL_ACTIONS:
            result += get_pikaur_int_opts(each_action)
        return list(set(result))
    config = PikaurConfig()
    result += [
        Arg(
            None, "user-id", config.misc.UserId.get_int(),
            translate("user ID to run makepkg if pikaur started from root"),
        ),
        Arg(
            None, "group-id", config.misc.GroupId.get_int(),
            translate("group ID to run makepkg if pikaur started from root"),
        ),
        Arg(
            None, "aur-api-concurrency", config.network.AurApiConcurrency.get_int(),
            translate("how many simultaneous API queries to do from AUR"),
            "number",
        ),
        Arg(
            None, "aur-clone-concurrency", config.network.AurCloneConcurrency.get_int(),
            translate("how many simultaneous git-clones/pulls to do from AUR"),
            "number",
        ),
    ]
    if action == "extras":
        result += [
            Arg(
                "l", "level",
                2,
                translate("dependency tree level"),
                "number",
            ),
        ]
    return result


def get_pacman_count_opts(action: str | None = None) -> ArgSchema:
    if action == LIST_ALL_ACTIONS:
        result = []
        for each_action in ALL_PACMAN_ACTIONS:
            result += get_pacman_count_opts(each_action)
        return list(set(result))
    result = [
        Arg("y", "refresh", 0, None),
        Arg("c", "clean", 0, None),
    ]
    if action in {"sync", "interactive_package_select"}:
        result += [
            Arg("u", "sysupgrade", 0, None),
        ]
    if action in {"sync", "query", "interactive_package_select"}:
        result += [
            Arg("i", "info", 0, None),
        ]
    if action in {"database", "query"}:
        result += [
            Arg("k", "check", 0, None),
        ]
    if action in ALL_PACMAN_ACTIONS:
        result += [
            Arg("d", "nodeps", 0, None),
        ]
    return result


def get_pikaur_count_opts(action: str | None = None) -> ArgSchema:
    result = []
    if action == LIST_ALL_ACTIONS:
        for each_action in ALL_ACTIONS:
            result += get_pikaur_count_opts(each_action)
        return list(set(result))
    if action in {"sync", "interactive_package_select"}:
        result += [
            Arg(
                None, "devel", 0,
                translate("always sysupgrade '-git', '-svn' and other dev packages"),
            ),
        ]
    return result


def get_all_pikaur_options(action: str | None = None) -> ArgSchema:
    return (
        PIKAUR_ACTIONS +
        get_pikaur_bool_opts(action=action) +
        get_pikaur_str_opts(action=action) +
        get_pikaur_count_opts(action=action) +
        get_pikaur_int_opts(action=action)
    )


def get_pikaur_long_opts() -> list[str]:
    return [
        arg.long.replace("-", "_")
        for arg in get_all_pikaur_options()
        if (arg.long is not None) and (not arg.help_only)
    ]


def get_pacman_long_opts() -> list[str]:  # pragma: no cover
    return [
        long_opt.replace("-", "_")
        for _short_opt, long_opt, _default, _help, help_only, _placeholder
        in (
            PACMAN_ACTIONS +
            get_pacman_bool_opts() +
            get_pacman_str_opts() +
            PACMAN_APPEND_OPTS +
            get_pacman_count_opts()
        )
        if (long_opt is not None) and (not help_only)
    ]


class PikaurArgs(argparse.Namespace):
    unknown_args: list[str]
    raw: list[str]
    positional: list[str]
    read_stdin: bool = False

    # typehints:
    # @TODO: remove? :
    # nodeps: bool | None
    # owns: bool | None
    # check: bool | None
    clean: int
    config: str | None
    dbpath: str | None
    devel: int
    ignore: list[str]
    info: bool | None
    keepbuild: bool | None
    level: int
    namesonly: bool
    needed: bool
    output_dir: str | None
    quiet: bool
    refresh: int
    root: str | None
    sysupgrade: int

    aur_api_concurrency: int | None
    aur_clone_concurrency: int | None
    build_gpgdir: str
    interactive_package_select: bool = False
    makepkg_config: str | None
    makepkg_path: str | None
    mflags: str | None
    pacman_conf_path: str
    pacman_path: str
    preserve_env: str = ""
    skip_aur_pull: bool | None
    print_commands: bool = False
    pikaur_debug: bool = False
    say: bool = False

    def __init__(self) -> None:
        self.positional = []
        super().__init__()

    def __getattr__(self, name: str) -> PossibleArgValuesTypes:
        transformed_name = name.replace("-", "_")
        result: PossibleArgValuesTypes = getattr(
            super(),
            name,
            getattr(self, transformed_name) if transformed_name in dir(self) else None,
        )
        return result

    def post_process_args(self) -> None:
        new_ignore: list[str] = []
        for ignored in self.ignore or []:
            new_ignore += ignored.split(",")
        self.ignore = new_ignore

        if self.debug:
            self.pikaur_debug = True

        if self.pikaur_debug or self.verbose:
            self.print_commands = True

        action_found = False
        for action_name in ALL_ACTIONS:
            if getattr(self, action_name):
                action_found = True
        if not action_found and self.positional:
            self.interactive_package_select = True

    def validate(self) -> None:
        for operation, operation_depends in ARG_DEPENDS.items():
            if getattr(self, operation) or operation == ANY_OPERATION:
                for arg_depend_on, dependant_args in operation_depends.items():
                    if not getattr(self, arg_depend_on):
                        for arg_name in dependant_args:
                            if getattr(self, arg_name):
                                raise MissingArgumentError(arg_depend_on, arg_name)
        for operation, operation_conflicts in ARG_CONFLICTS.items():
            if getattr(self, operation) or operation == ANY_OPERATION:
                for args_conflicts, conflicting_args in operation_conflicts.items():
                    if getattr(self, args_conflicts):
                        for arg_name in conflicting_args:
                            if getattr(self, arg_name):
                                raise IncompatibleArgumentsError(args_conflicts, arg_name)

    @classmethod
    def from_namespace(
            cls,
            namespace: argparse.Namespace,
            unknown_args: list[str],
            raw_args: list[str],
    ) -> "PikaurArgs":
        result = cls()
        for key, value in namespace.__dict__.items():
            setattr(result, key, value)
        result.unknown_args = unknown_args
        if unknown_args and (result.pikaur_debug or result.debug):
            print_stderr(translate("WARNING, unknown args: {}").format(unknown_args))
        result.raw = raw_args
        result.post_process_args()
        return result

    @property
    def raw_without_pikaur_specific(self) -> list[str]:
        result = self.raw[:]
        for arg in ("--pikaur-debug", ):
            if arg in result:
                result.remove(arg)
        return result


class PikaurArgumentParser(ArgumentParserWithUnknowns):

    def error(self, message: str) -> NoReturn:  # pyrefly: ignore
        exc = sys.exc_info()[1]
        if exc:
            raise exc
        super().error(message)

    def parse_pikaur_args(self, raw_args: list[str]) -> PikaurArgs:
        extra_positionals = []
        args_to_parse = raw_args.copy()
        if "--" in raw_args:
            separator_index = args_to_parse.index("--")
            extra_positionals = args_to_parse[separator_index + 1:]
            args_to_parse = args_to_parse[:separator_index]
        # parsed_args, unknown_args = self.parse_known_args(args_to_parse)
        parsed_args, unknown_args = self.parse_known_intermixed_args(args_to_parse)
        parsed_args.positional += extra_positionals  # pyrefly: ignore
        return PikaurArgs.from_namespace(
            namespace=parsed_args,
            unknown_args=unknown_args,
            raw_args=raw_args,
        )

    def add_letter_andor_opt(
            self,
            *,
            action: str | None = None,
            letter: str | None = None,
            opt: str | None = None,
            default: PossibleArgValuesTypes | None = None,
            arg_type: "Callable[[str], Any] | None" = None,
    ) -> None:
        if action:
            if letter and opt:
                self.add_argument(
                    "-" + letter, "--" + opt, action=action, default=default,
                )
            elif opt:
                self.add_argument(
                    "--" + opt, action=action, default=default,
                )
            elif letter:
                self.add_argument(
                    "-" + letter, action=action, default=default,
                )
        elif arg_type:
            if letter and opt:
                self.add_argument(
                    "-" + letter, "--" + opt, default=default, type=arg_type,
                )
            elif opt:
                self.add_argument(
                    "--" + opt, default=default, type=arg_type,
                )
            elif letter:
                self.add_argument(
                    "-" + letter, default=default, type=arg_type,
                )
        else:  # ruff: ignore[collapsible-else-if]
            if letter and opt:
                self.add_argument(
                    "-" + letter, "--" + opt, default=default,
                )
            elif opt:
                self.add_argument(
                    "--" + opt, default=default,
                )
            elif letter:
                self.add_argument(
                    "-" + letter, default=default,
                )


class CachedArgs:
    args: PikaurArgs | None = None


def debug_args(args: list[str], parsed_args: PikaurArgs) -> NoReturn:  # pragma: no cover
    print_stderr("Input:")
    pprint_stderr(args)
    print_stderr()
    parsed_dict = vars(parsed_args)
    pikaur_long_opts = get_pikaur_long_opts()
    pacman_long_opts = get_pacman_long_opts()
    pikaur_dict = {}
    pacman_dict = {}
    misc_args = {}
    for arg, value in parsed_dict.items():
        if arg in pikaur_long_opts:
            pikaur_dict[arg] = value
        elif arg in pacman_long_opts:
            pacman_dict[arg] = value
        else:
            misc_args[arg] = value
    print_stderr("PIKAUR parsed args:")
    pprint_stderr(pikaur_dict)
    print_stderr()
    print_stderr("PACMAN parsed args:")
    pprint_stderr(pacman_dict)
    print_stderr()
    print_stderr("MISC parsed args:")
    pprint_stderr(misc_args)
    print_stderr()
    print_stderr("Reconstructed pacman args:")
    pprint_stderr(reconstruct_args(parsed_args))
    print_stderr()
    print_stderr("Reconstructed pacman args without -S:")
    pprint_stderr(reconstruct_args(parsed_args, ignore_args=["sync"]))
    print_stderr()
    print_stderr("Unknown config values:")
    print_stderr(
        str(PikaurConfig().find_unknown_values()),
    )
    print_stderr()
    print_stderr("</END>")
    sys.exit(0)


def get_parser_for_action(
        app: str,
        args: list[str],
) -> tuple[PikaurArgumentParser, list[HelpMessage]]:

    parser = PikaurArgumentParser(prog=app, add_help=False)
    parser.add_argument("positional", nargs="*")
    for arg in (
            PACMAN_ACTIONS + PIKAUR_ACTIONS
    ):
        if not arg.help_only:
            parser.add_letter_andor_opt(
                action="store_true", letter=arg.short, opt=arg.long, default=arg.default,
            )
    parsed_action = parser.parse_pikaur_args(args)
    pikaur_action: str | None = None
    for action_name in ALL_ACTIONS:
        if getattr(parsed_action, action_name) and action_name != "help":
            pikaur_action = action_name

    help_msgs: list[HelpMessage] = []
    for action_type, opt_list, is_pikaur, arg_type in (
            ("store_true", get_pacman_bool_opts(action=pikaur_action), False, None),
            ("store_true", get_pikaur_bool_opts(action=pikaur_action), True, None),
            ("count", get_pacman_count_opts(action=pikaur_action), False, None),
            ("count", get_pikaur_count_opts(action=pikaur_action), True, None),
            ("append", PACMAN_APPEND_OPTS, False, None),
            (None, get_pacman_str_opts(action=pikaur_action), False, None),
            (None, get_pikaur_str_opts(action=pikaur_action), True, None),
            (None, get_pikaur_int_opts(action=pikaur_action), True, int),
    ):
        for arg in opt_list:
            if not arg.help_only:
                if arg_type:
                    parser.add_letter_andor_opt(
                        action=action_type, letter=arg.short, opt=arg.long, default=arg.default,
                        arg_type=arg_type,
                    )
                else:
                    parser.add_letter_andor_opt(
                        action=action_type, letter=arg.short, opt=arg.long, default=arg.default,
                    )
            if is_pikaur:
                help_msgs.append(
                    HelpMessage(
                        arg.short, arg.long, arg.doc,
                        arg.placeholder or (arg.long if (action_type is None) else None),
                    ),
                )

    if pikaur_action is None:
        return parser, []
    return parser, help_msgs


def _parse_args(args: list[str] | None = None) -> tuple[PikaurArgs, list[HelpMessage]]:
    args = args or sys.argv[1:]
    app_name = _get_app_name()
    parser, help_msgs = get_parser_for_action(app=app_name, args=args)
    parsed_args = parser.parse_pikaur_args(args)

    if (
            parsed_args.positional
            and FLAG_READ_STDIN in parsed_args.positional
            and not sys.stdin.isatty()
    ):
        parsed_args.positional.remove(FLAG_READ_STDIN)
        parsed_args.read_stdin = True

    if parsed_args.print_args_and_exit:  # pragma: no cover
        debug_args(args, parsed_args)

    try:
        parsed_args.validate()
    except IncompatibleArgumentsError as exc:
        print_error(
            translate("options {} can't be used together.").format(
                ", ".join([f"'--{opt}'" for opt in exc.args]),
            ),
        )
        sys.exit(1)
    except MissingArgumentError as exc:
        print_error(
            translate_many(
                "option {} can't be used without {}.",
                "options {} can't be used without {}.",
                len(exc.args[1:]),
            ).format(
                ", ".join([f"'--{opt}'" for opt in exc.args[1:]]),
                f"'--{exc.args[0]}'",
            ),
        )
        sys.exit(1)
    return parsed_args, help_msgs


def parse_args(args: list[str] | None = None) -> PikaurArgs:
    if CachedArgs.args:
        return CachedArgs.args
    parsed_args, _help = _parse_args(args=args)
    CachedArgs.args = parsed_args
    return parsed_args


def get_help() -> list[HelpMessage]:
    _parsed_args, help_msgs = _parse_args()
    return help_msgs


def reconstruct_args(parsed_args: PikaurArgs, ignore_args: list[str] | None = None) -> list[str]:
    if not ignore_args:
        ignore_args = []
    for arg in get_all_pikaur_options(
            action=LIST_ALL_ACTIONS,
    ):
        if arg.long and not arg.help_only:
            ignore_args.append(arg.long.replace("-", "_"))
    count_args = []
    for arg in get_pacman_count_opts(action=LIST_ALL_ACTIONS):
        if arg.help_only:
            continue
        if arg.short:
            count_args.append(arg.short)
        if arg.long:
            count_args.append(arg.long.replace("-", "_"))
    reconstructed_args = {
        f"--{key}" if len(key) > 1 else f"-{key}": value
        for key, value in vars(parsed_args).items()
        if value
        if key not in ignore_args + count_args + [
            "raw", "unknown_args", "positional", "read_stdin",  # computed members
        ] + [
            arg.long
            for arg in get_pacman_str_opts(
                action=LIST_ALL_ACTIONS,
            ) + PACMAN_APPEND_OPTS
            if arg.long and not arg.help_only
        ]
    }
    result = list(set(
        list(reconstructed_args.keys()) + parsed_args.unknown_args,
    ))
    for args_key, value in vars(parsed_args).items():
        for arg in (
                get_pacman_count_opts(action=LIST_ALL_ACTIONS)
        ):
            if (not arg.long) or arg.help_only:
                continue
            opt = arg.long.replace("-", "_")
            if (
                    value
                    and (
                        opt == args_key
                    ) and (
                        opt not in ignore_args
                    ) and (
                        arg.short not in ignore_args
                    )
            ):
                result += ["--" + opt] * value
    return result


if __name__ == "__main__":
    parse_args()
