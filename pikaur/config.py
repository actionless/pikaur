"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""

import configparser
import datetime as dt
import os
import random
import sys
from abc import ABC, abstractmethod
from collections import UserDict
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from tempfile import gettempdir
from typing import ClassVar, Final, NotRequired, TypedDict

from .i18n import PIKAUR_NAME, translate

VERSION: "Final" = "1.35.1-dev"

DEFAULT_CONFIG_ENCODING: "Final" = "utf-8"
DEFAULT_INPUT_ENCODING: "Final" = "utf-8"
DEFAULT_TIMEZONE: "Final" = dt.datetime.now().astimezone().tzinfo

BOOL: "Final" = "bool"
INT: "Final" = "int"
STR: "Final" = "str"

_DECORATION_FALLBACK: "Final" = "::"


class DeprecatedConfigValue(TypedDict):
    section: NotRequired[str]  # optionally move option to the new section
    option: NotRequired[str]  # optionally rename the option
    transform: NotRequired[Callable[[str, configparser.ConfigParser], str]]
    remove: NotRequired[bool]  # remove the value instead of migrating
    version: NotRequired[str]  # in which it was deprecated


class WarningValue(TypedDict):
    message: str
    when_value: list[str]


class ConfigValueType(TypedDict):
    data_type: str
    default: NotRequired[str]
    old_default: NotRequired[str]
    deprecated: NotRequired[DeprecatedConfigValue]
    migrated: NotRequired[bool]
    warning: NotRequired[WarningValue]


def _err_write(message: str) -> None:
    sys.stderr.write(" ".join([
        _DECORATION_FALLBACK,
        translate("error:"),
        message,
        "\n",
    ]))


def _warn_write(message: str) -> None:
    sys.stderr.write(" ".join([
        _DECORATION_FALLBACK,
        translate("warning:"),
        message,
        "\n",
    ]))


class IntOrBoolSingleton(int):

    value: ClassVar[int]

    @classmethod
    def set_value(cls, value: int) -> None:
        cls.value = value

    @classmethod
    def init_value(cls) -> int:
        return 0

    @classmethod
    def get_value(cls) -> int:
        if getattr(cls, "value", None) is None:
            cls.value = cls.init_value()
        return cls.value

    def __new__(cls) -> int:  # type: ignore[misc]
        return cls.get_value()


class PathConfig(Path, ABC):

    value: ClassVar[Path]

    @classmethod
    def set_value(cls, value: Path) -> None:
        cls.value = value

    @classmethod
    @abstractmethod
    def get_value(cls) -> Path:
        pass

    def __new__(cls) -> Path:  # type: ignore[misc]
        return cls.get_value()


class FixedPathSingleton(PathConfig):

    @classmethod
    @abstractmethod
    def init_value(cls) -> Path:
        pass

    @classmethod
    def get_value(cls) -> Path:
        if getattr(cls, "value", None) is None:
            cls.value = cls.init_value()
        return cls.value


def pre_arg_parser(key: str, fallback: str) -> str:
    """
    Normal Pikaur's argparser is using config values
    as default/fallback values for some of the args.
    Therefore when we need to know some of the CLI args
    during processing the config - we can't use it,
    and instead have here minimal argparser without such dependency.
    """
    if key in sys.argv:
        return sys.argv[
            sys.argv.index(key) + 1
        ]
    found = [
        arg.split("=", maxsplit=1)[1]
        for arg in sys.argv
        if (
            "=" in arg
            and arg.startswith(key)
        )
    ]
    if found:
        return found[0]
    return fallback


class IntOrBoolSingletonUpdateableFallback(IntOrBoolSingleton):

    @classmethod
    def update_fallback(cls, new_id: int) -> None:
        if not cls():
            cls.set_value(new_id)


class _FallbackUserId(IntOrBoolSingletonUpdateableFallback):
    """Use args.user_id instead."""

    @classmethod
    def init_value(cls) -> int:
        return int(pre_arg_parser("--user-id", "0"))


class _FallbackGroupId(IntOrBoolSingletonUpdateableFallback):
    """Use args.group_id instead."""

    @classmethod
    def init_value(cls) -> int:
        return int(pre_arg_parser("--group-id", "0"))


class RunningAsRoot(IntOrBoolSingleton):
    @classmethod
    def init_value(cls) -> int:
        return os.geteuid() == 0


class Home(FixedPathSingleton):
    @classmethod
    def init_value(cls) -> Path:
        return Path(
            pre_arg_parser("--home-dir", "")
            or (
                None
                if os.getenv("SUDO_USER") == "root" else
                os.getenv("SUDO_HOME")
            )
            or Path.home(),
        )


class _UserTempRoot(FixedPathSingleton):
    @classmethod
    def init_value(cls) -> Path:
        return Path(gettempdir())


class _UserCacheRootDefault(FixedPathSingleton):
    @classmethod
    def init_value(cls) -> Path:
        return Path(
            pre_arg_parser("--xdg-cache-home", "")
            or os.environ.get(
                "XDG_CACHE_HOME",
            )
            or Home() / ".cache/",
        )


class UserCacheRoot(FixedPathSingleton):
    @classmethod
    def init_value(cls) -> Path:
        return Path(
            pre_arg_parser("--xdg-cache-home", "")
            or PikaurConfig().misc.CachePath.get_str()
            or os.environ.get(
                "XDG_CACHE_HOME",
            )
            or Home() / ".cache/",
        )


class PikaurCacheRoot(PathConfig):
    @classmethod
    def get_value(cls) -> Path:
        return UserCacheRoot() / "pikaur/"


class BuildCachePath(PathConfig):
    @classmethod
    def get_value(cls) -> Path:
        return PikaurCacheRoot() / "build"


class PackageCachePath(PathConfig):
    @classmethod
    def get_value(cls) -> Path:
        return PikaurCacheRoot() / "pkg"


class ConfigRoot(FixedPathSingleton):
    @classmethod
    def init_value(cls) -> Path:
        return Path(
            pre_arg_parser("--xdg-config-home", "")
            or os.environ.get(
                "XDG_CONFIG_HOME",
            )
            or Home() / ".config/",
        )


class _UserDataRootDefault(FixedPathSingleton):
    @classmethod
    def init_value(cls) -> Path:
        return Path(
            pre_arg_parser("--xdg-data-home", "")
            or os.environ.get(
                "XDG_DATA_HOME",
            )
            or Home() / ".local/share/",
        )


class UserDataRoot(FixedPathSingleton):
    @classmethod
    def init_value(cls) -> Path:
        return Path(
            pre_arg_parser("--xdg-data-home", "")
            or PikaurConfig().misc.DataPath.get_str()
            or os.environ.get(
                "XDG_DATA_HOME",
            )
            or Home() / ".local/share/",
        )


class PikaurDataRoot(FixedPathSingleton):
    @classmethod
    def init_value(cls) -> Path:
        return UserDataRoot() / "pikaur"


class _OldAurReposCachePath(PathConfig):
    # @TODO: remove this migration thing?
    @classmethod
    def get_value(cls) -> Path:
        return PikaurCacheRoot() / "aur_repos"


class AurReposCachePath(PathConfig):
    @classmethod
    def get_value(cls) -> Path:
        return PikaurDataRoot() / "aur_repos"


class BuildDepsLockPath(PathConfig):
    @classmethod
    def get_value(cls) -> Path:
        return _UserTempRoot() / "pikaur_build_deps.lock"


class PromptLockPath(PathConfig):
    @classmethod
    def get_value(cls) -> Path:
        return _UserTempRoot() / f"pikaur_prompt_{random.randint(0, 999999)}.lock"  # nosec: B311  # ruff: ignore[suspicious-non-cryptographic-random-usage]


class ConfigPath(PathConfig):
    @classmethod
    def get_value(cls) -> Path:
        config_overridden = pre_arg_parser("--pikaur-config", "")
        if config_overridden:
            return Path(config_overridden)
        return ConfigRoot() / "pikaur.conf"


class UpgradeSortingValues:
    VERSIONDIFF: "Final" = "versiondiff"
    PKGNAME: "Final" = "pkgname"
    REPO: "Final" = "repo"


class AurSearchSortingValues:
    HOTTEST: "Final" = "hottest"
    PKGNAME: "Final" = "pkgname"
    POPULARITY: "Final" = "popularity"
    NUMVOTES: "Final" = "numvotes"
    LASTMODIFIED: "Final" = "lastmodified"


class DiffPagerValues:
    AUTO: "Final" = "auto"
    ALWAYS: "Final" = "always"
    NEVER: "Final" = "never"


CONFIG_YES_VALUES: "Final" = ("yes", "y", "true", "1")


type ConfigSection = dict[str, ConfigValueType]
type ConfigSchemaType = dict[str, ConfigSection]


class ConfigSchema(UserDict[str, ConfigSection]):

    config_schema: ConfigSchemaType | None = None

    def __new__(cls) -> ConfigSchemaType:  # type: ignore[misc]
        if not cls.config_schema:
            cls.config_schema = {
                "sync": {
                    "AlwaysShowPkgOrigin": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "DevelPkgsExpiration": {
                        "data_type": INT,
                        "default": "-1",
                    },
                    "UpgradeSorting": {
                        "data_type": STR,
                        "default": UpgradeSortingValues.VERSIONDIFF,
                    },
                    "ShowDownloadSize": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "IgnoreOutofdateAURUpgrades": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                },
                "build": {
                    "KeepBuildDir": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "KeepDevBuildDir": {
                        "data_type": BOOL,
                        "default": "yes",
                    },
                    "KeepBuildDeps": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "GpgDir": {
                        "data_type": STR,
                        "default": ("/etc/pacman.d/gnupg/" if RunningAsRoot() else ""),
                    },
                    "SkipFailedBuild": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "NoEdit": {
                        "data_type": BOOL,
                        "deprecated": {
                            "section": "review",
                            "option": "NoEdit",
                            "version": "1.7",
                        },
                    },
                    "DontEditByDefault": {
                        "data_type": BOOL,
                        "deprecated": {
                            "section": "review",
                            "option": "DontEditByDefault",
                            "version": "1.7",
                        },
                    },
                    "NoDiff": {
                        "data_type": BOOL,
                        "deprecated": {
                            "section": "review",
                            "option": "NoDiff",
                            "version": "1.7",
                        },
                    },
                    "GitDiffArgs": {
                        "data_type": STR,
                        "deprecated": {
                            "section": "review",
                            "option": "GitDiffArgs",
                            "version": "1.7",
                        },
                    },
                    "IgnoreArch": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    # Long-time deprecated, to be removed:
                    "AlwaysUseDynamicUsers": {
                        "data_type": STR,
                        "deprecated": {
                            "remove": True,
                            "version": "1.16",
                        },
                    },
                    "DynamicUsers": {
                        "data_type": STR,
                        "deprecated": {
                            "remove": True,
                            "version": "1.34",
                        },
                    },
                },
                "review": {
                    "NoEdit": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "DontEditByDefault": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "NoDiff": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "GitDiffArgs": {
                        "data_type": STR,
                        "default": "--ignore-space-change,--ignore-all-space",
                        "deprecated": {
                            "section": "review",
                            "option": "GitDiffCmd",
                            "transform": (
                                lambda old_value, _config:
                                "git -C {{repo_path}} diff " + old_value.replace(",", " ")
                                + " {{last_install_hash}} {{current_hash}} -- ."
                            ),
                            "version": "1.35",
                        },
                    },
                    "GitDiffCmd": {
                        "data_type": STR,
                        "default": (
                            "git -C {{repo_path}} diff --ignore-space-change "
                            "--ignore-all-space {{last_install_hash}} {{current_hash}} -- ."
                        ),
                    },
                    "DiffPager": {
                        "data_type": STR,
                        "default": DiffPagerValues.AUTO,
                    },
                    "HideDiffFiles": {
                        "data_type": STR,
                        "default": ".SRCINFO",
                    },
                },
                "colors": {
                    "Version": {
                        "data_type": INT,
                        "default": "10",
                    },
                    "VersionDiffOld": {
                        "data_type": INT,
                        "default": "11",
                    },
                    "VersionDiffNew": {
                        "data_type": INT,
                        "default": "9",
                    },
                },
                "ui": {
                    "RequireEnterConfirm": {
                        "data_type": BOOL,
                        "default": "yes",
                    },
                    "DiffPager": {
                        "data_type": STR,
                        "deprecated": {
                            "section": "review",
                            "option": "DiffPager",
                            "version": "1.7",
                        },
                    },
                    "PrintCommands": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "AurSearchSorting": {
                        "data_type": STR,
                        "default": AurSearchSortingValues.HOTTEST,
                    },
                    "DisplayFirstSubmitted": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "DisplayLastUpdated": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "GroupByRepository": {
                        "data_type": BOOL,
                        "default": "yes",
                    },
                    "ReverseSearchSorting": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "WarnAboutPackageUpdates": {
                        "data_type": STR,
                        "default": "",
                    },
                    "WarnAboutNonDefaultPrivilegeEscalationTool": {
                        "data_type": BOOL,
                        "default": "yes",
                    },
                    "Decoration": {
                        "data_type": STR,
                        # "default": "::",
                        "default": "🎄",
                        # "default": "⚡️",
                    },
                },
                "misc": {
                    "AurHost": {
                        "data_type": STR,
                        "deprecated": {
                            "section": "network",
                            "option": "AurUrl",
                            "transform": lambda old_value, _config: f"https://{old_value}",
                            "version": "1.7",
                        },
                    },
                    "NewsUrl": {
                        "data_type": STR,
                        "deprecated": {
                            "section": "network",
                            "option": "NewsUrl",
                            "version": "1.7",
                        },
                    },
                    "CachePath": {
                        "data_type": STR,
                        "default": "",
                        "old_default": str(_UserCacheRootDefault()),  # 1.35
                    },
                    "DataPath": {
                        "data_type": STR,
                        "default": "",
                        "old_default": str(_UserDataRootDefault()),   # 1.35
                        # @TODO: mark version for other old_default-s
                    },
                    "PacmanPath": {
                        "data_type": STR,
                        "default": "pacman",
                    },
                    "PrivilegeEscalationTool": {
                        "data_type": STR,
                        "default": "sudo",
                    },
                    "PrivilegeEscalationTarget": {
                        "data_type": STR,
                        "default": "pikaur",
                    },
                    "UserId": {
                        "data_type": INT,
                        "default": "0",
                    },
                    "GroupId": {
                        "data_type": INT,
                        "default": "0",
                    },
                    "PreserveEnv": {
                        "data_type": STR,
                        "default": (
                            "PKGDEST,VISUAL,EDITOR,http_proxy,https_proxy,ftp_proxy"
                            ",HTTP_PROXY,HTTPS_PROXY,FTP_PROXY,ALL_PROXY"
                        ),
                    },
                    # Long ago deprecated but not auto-removed previously:
                    "SudoLoopInterval": {
                        "data_type": INT,
                        "deprecated": {
                            "remove": True,
                            "version": "1.35",
                        },
                    },
                },
                "network": {
                    "AurUrl": {
                        "data_type": STR,
                        "default": "https://aur.archlinux.org",
                    },
                    "NewsUrl": {
                        "data_type": STR,
                        "default": "https://archlinux.org/feeds/news/",
                        "old_default": "https://www.archlinux.org/feeds/news/",
                    },
                    "NoNews": {
                        "data_type": BOOL,
                        "default": "no",
                    },
                    "Socks5Proxy": {
                        "data_type": STR,
                        "default": "",
                    },
                    "AurHttpProxy": {
                        "data_type": STR,
                        "default": "",
                    },
                    "AurHttpsProxy": {
                        "data_type": STR,
                        "default": "",
                    },
                    "AurApiConcurrency": {
                        "data_type": INT,
                        "default": "1",
                    },
                    "AurCloneConcurrency": {
                        "data_type": INT,
                        "default": "4",
                    },
                },
            }
        return cls.config_schema


def get_key_type(section_name: str, key_name: str) -> str | None:
    config_value: ConfigValueType | None = ConfigSchema().get(section_name, {}).get(key_name, None)
    if not config_value:
        return None
    return config_value.get("data_type")


def write_config(config: configparser.ConfigParser | None = None) -> None:
    if not config:
        config = configparser.ConfigParser()
    need_write = False
    for section_name, section in ConfigSchema().items():
        if section_name not in config:
            config[section_name] = {}
        for option_name, option_schema in section.items():
            if option_schema.get("migrated"):
                need_write = True
                continue
            if option_schema.get("deprecated"):
                continue
            if option_name not in config[section_name]:
                config[section_name][option_name] = option_schema["default"]
                need_write = True
    if need_write:
        config_root = ConfigRoot()
        config_path = ConfigPath()
        if not config_root.exists():
            config_root.mkdir(parents=True)
        with config_path.open("w", encoding=DEFAULT_CONFIG_ENCODING) as configfile:
            config.write(configfile)
        if custom_user_id := _FallbackUserId():
            custom_group_id = _FallbackGroupId()
            if not custom_group_id:
                _err_write(translate(
                    "Either both UserId and GroupId or neither of them should be set",
                ))
            for path in (
                config_root,
                config_path,
            ):
                os.chown(path, custom_user_id, custom_group_id)


def str_to_bool(value: str) -> bool:
    return value.lower() in CONFIG_YES_VALUES


class PikaurConfigItem:

    def __init__(self, section: configparser.SectionProxy, key: str) -> None:
        self.section = section
        self.key = key
        self.value = self.section.get(key)
        self._type_error_template = translate(
            "'{key}' is '{actual}' instead of '{expected}', value='{value}'",
        )

    def get_bool(self) -> bool:
        if (actual := get_key_type(self.section.name, self.key)) != BOOL:
            not_bool_error = self._type_error_template.format(
                key=self.key, expected=BOOL, actual=actual, value=self.value,
            )
            raise TypeError(not_bool_error)
        if self.value is None:
            return False
        return str_to_bool(self.value)

    def get_int(self) -> int:
        if (actual := get_key_type(self.section.name, self.key)) != INT:
            not_int_error = self._type_error_template.format(
                key=self.key, expected=INT, actual=actual, value=self.value,
            )
            raise TypeError(not_int_error)
        if self.value is None:
            return 0
        return int(self.value)

    def get_str(self) -> str:
        # note: it's basically needed only for mypy
        if (actual := get_key_type(self.section.name, self.key)) != STR:
            not_str_error = self._type_error_template.format(
                key=self.key, expected=STR, actual=actual, value=self.value,
            )
            raise TypeError(not_str_error)
        return str(self.value)

    def __str__(self) -> str:
        return self.get_str()

    def __hash__(self) -> int:
        return hash(self.get_str())

    def __eq__(self, item: object) -> bool:
        return hash(self) == hash(item)


class PikaurConfigSection:

    section: configparser.SectionProxy

    def __init__(self, section: configparser.SectionProxy) -> None:
        self.section = section

    def __getattr__(self, attr: str) -> PikaurConfigItem:
        return PikaurConfigItem(self.section, attr)

    def __repr__(self) -> str:
        return str(self.section)


class PikaurConfig:

    _config: configparser.ConfigParser

    @classmethod
    def get_config(cls) -> configparser.ConfigParser:
        if not getattr(cls, "_config", None):
            config_path = ConfigPath()
            cls._config = configparser.ConfigParser()
            if not config_path.exists():
                write_config()
            cls._config.read(config_path, encoding=DEFAULT_CONFIG_ENCODING)
            cls.migrate_config()
            cls.validate_config()
            _FallbackUserId.update_fallback(int(cls._config["misc"]["UserId"]))
            _FallbackGroupId.update_fallback(int(cls._config["misc"]["GroupId"]))
            write_config(config=cls._config)
        return cls._config

    def __getattr__(self, attr: str) -> PikaurConfigSection:
        return PikaurConfigSection(self.get_config()[attr])

    @classmethod
    def find_unknown_values(cls) -> list[str]:
        results = []
        schema = {
            section_name: {
                option_name.lower(): True
                for option_name in section
            }
            for section_name, section
            in ConfigSchema().items()
        }
        for section_name, section in cls._config.items():
            for option_name, value in section.items():
                if not schema.get(section_name, {}).get(option_name):
                    results.append(f"[{section_name}]{option_name}={value}")
        return results

    @classmethod
    def _migrate_deprecated_config_key(
            cls,
            option_schema: ConfigValueType,
            section_name: str,
            option_name: str,
    ) -> None:
        new_section_name: str = option_schema["deprecated"].get("section", section_name)
        new_option_name: str = option_schema["deprecated"].get("option", option_name)
        transform: Callable[
            [str, configparser.ConfigParser], str,
        ] | None = option_schema["deprecated"].get("transform")
        remove = bool(option_schema["deprecated"].get("remove"))

        if remove and (option_name in cls._config[section_name]):
            _warn_write(" ".join([
                translate(
                    'Removing [{}]{}="{}" config option...',
                ).format(
                    section_name, option_name,
                    cls._config[new_section_name][new_option_name],
                ),
                "\n",
            ]))
            del cls._config[section_name][option_name]
            ConfigSchema()[section_name][option_name]["migrated"] = True

        else:
            old_value_was_migrated = False
            value_to_migrate = None
            if (section_name in cls._config) and ((
                    new_section_name not in cls._config
            ) or (
                cls._config[new_section_name].get(new_option_name) is None
            )):
                value_to_migrate = cls._config[section_name].get(option_name)
                if value_to_migrate is not None:
                    if transform:
                        new_value = transform(value_to_migrate, cls._config)
                    else:
                        new_value = value_to_migrate
                    if new_section_name not in cls._config:
                        cls._config[new_section_name] = {}
                    cls._config[new_section_name][new_option_name] = new_value
                    ConfigSchema()[new_section_name][new_option_name]["migrated"] = True
                    old_value_was_migrated = True

            old_value_was_removed = False
            if (
                    section_name in cls._config
            ) and (
                option_name in cls._config[section_name]
            ):
                del cls._config[section_name][option_name]
                ConfigSchema()[section_name][option_name]["migrated"] = True
                old_value_was_removed = True

            if old_value_was_migrated or old_value_was_removed:
                _warn_write(" ".join([
                    translate(
                        'Migrating [{}]{}="{}" config option to [{}]{}="{}"...',
                    ).format(
                        section_name, option_name,
                        value_to_migrate or "",
                        new_section_name, new_option_name,
                        cls._config[new_section_name][new_option_name],
                    ),
                    "\n",
                ]))

    @classmethod
    def _migrate_deprecated_config_value(
            cls,
            option_schema: ConfigValueType,
            section_name: str,
            option_name: str,
    ) -> None:
        old_default = option_schema["old_default"]
        try:
            current_value = cls._config[section_name][option_name]
        except (KeyError, configparser.NoSectionError):
            return
        if current_value == old_default:
            new_default_value = option_schema["default"]
            cls._config[section_name][option_name] = new_default_value
            ConfigSchema()[section_name][option_name]["migrated"] = True
            _warn_write(" ".join([
                translate(
                    'Migrating [{}]{}="{}" config option to ="{}"...',
                ).format(
                    section_name, option_name, current_value,
                    new_default_value,
                ),
                "\n",
            ]))

    @classmethod
    def migrate_config(cls) -> None:
        for section_name, section in ConfigSchema().items():
            for option_name, option_schema in section.items():
                if option_schema.get("warning"):
                    cls._handle_warning(option_schema, section_name, option_name)
                if option_schema.get("old_default"):
                    cls._migrate_deprecated_config_value(option_schema, section_name, option_name)
                elif option_schema.get("deprecated"):
                    cls._migrate_deprecated_config_key(option_schema, section_name, option_name)

    @classmethod
    def validate_config(cls) -> None:
        pacman_path = cls._config["misc"]["PacmanPath"]
        if pacman_path in {PIKAUR_NAME, sys.argv[0]} or pacman_path.endswith(f"/{PIKAUR_NAME}"):
            _err_write("BAM! I am a shell bomb.")
            sys.exit(1)

    @classmethod
    def _handle_warning(
            cls,
            option_schema: ConfigValueType,
            section_name: str,
            option_name: str,
    ) -> None:
        try:
            current_value = cls._config[section_name][option_name]
        except (KeyError, configparser.NoSectionError):
            return
        if current_value in option_schema["warning"]["when_value"]:
            _warn_write("\n".join([
                f"  [{section_name}]{option_name} = {current_value}",
                option_schema["warning"]["message"],
                "\n",
            ]))


@lru_cache
def decoration() -> str:
    return PikaurConfig().ui.Decoration.get_str()
