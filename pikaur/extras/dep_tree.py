import sys
from typing import NamedTuple

from pikaur.i18n import translate
from pikaur.pacman import PackageDB
from pikaur.pikaprint import (
    ColorsHighlight,
    bold_line,
    color_line,
    format_paragraph,
    get_term_width,
    print_error,
    print_stdout,
)
from pikaur.pikatypes import InstallInfo
from pikaur.print_department import pretty_format_upgradeable
from pikaur.version import VersionMatcher


class ItemType:
    PACKAGE = "pkg"
    TITLE = "title"


class StackItem(NamedTuple):
    item_type: str  # 'pkg' or 'title'
    content: str  # Package name or title text
    level: int  # Current level in the dependency tree


def compute_padding(
        current_level: int, global_padding: int = 1, branch_padding: int = 2,
) -> tuple[str, str]:
    """Compute padding for levels and descriptions."""
    if current_level:
        desc_spaces = (
            " " * global_padding + (" |" + " " * branch_padding) * current_level
        )
        level_spaces = (
            " " * global_padding + (" |" + " " * branch_padding) * (current_level - 1)
            + (" |" + "-" * branch_padding)
        )
    else:
        desc_spaces = level_spaces = (
            " " * global_padding
        )
    return level_spaces, desc_spaces


def print_package_info(
    install_info: InstallInfo, level_spaces: str, desc_spaces: str, *, description: bool,
) -> None:
    """Print formatted information for a given package."""
    output = "\n".join(
        (
            level_spaces
            + pretty_format_upgradeable(
                [install_info],
                required_by_installed=True,
                template=(
                    # "{pkg_name}{spacing}"
                    "{pkg_name}"
                    " {current_version}{spacing2}"
                    # "{version_separator}{new_version}{spacing3}"
                    "{pkg_size}{days_old}{out_of_date}"
                    "{required_by_installed}"
                    "{verbose}"
                ),
            ).splitlines()[0],
            *(
                [
                    "\n".join(
                        desc_spaces + line
                        for line in format_paragraph(
                            install_info.description or "",
                            padding=2,
                            width=get_term_width() - len(level_spaces),
                        ).splitlines()
                    ),
                ]
                if description
                else []
            ),
        ),
    )
    print_stdout(output)


def add_requirements_to_stack(
        stack: list[StackItem], install_info: InstallInfo, current_level: int,
) -> None:
    """Add package dependencies to the processing stack."""
    next_level = current_level + 1

    if install_info.optional_for_installed:
        stack.extend([
            StackItem(ItemType.PACKAGE, dep_name, next_level)
            for dep_name in reversed(install_info.optional_for_installed)
        ])
        stack.append(
            StackItem(
                ItemType.TITLE, color_line(" optional for:", ColorsHighlight.purple), next_level,
            ),
        )

    if install_info.required_by_installed:
        stack.extend([
            StackItem(ItemType.PACKAGE, dep_name, next_level)
            for dep_name in reversed(install_info.required_by_installed)
        ])
        stack.append(
            StackItem(
                ItemType.TITLE, color_line(" required by:", ColorsHighlight.cyan), next_level,
            ),
        )


def add_dependencies_to_stack(
        stack: list[StackItem], install_info: InstallInfo, current_level: int,
) -> None:
    """Add package dependencies to the processing stack."""
    next_level = current_level + 1
    local_pkgs_dict = PackageDB.get_local_dict()
    all_local_provided_packages = PackageDB.get_local_provided_dict()

    if install_info.package.optdepends:
        for opt_dep in reversed(install_info.package.optdepends):
            dep_name = opt_dep.split(":", maxsplit=1)[0]
            stack.append(
                StackItem(
                    ItemType.PACKAGE,
                    dep_name if (
                        dep_name in local_pkgs_dict
                        or dep_name in all_local_provided_packages
                    ) else opt_dep,
                    next_level,
                ),
            )
        stack.append(
            StackItem(
                ItemType.TITLE, color_line(" optional deps:", ColorsHighlight.purple), next_level,
            ),
        )

    if install_info.package.depends:
        stack.extend([
            StackItem(
                ItemType.PACKAGE, VersionMatcher(dep_name, is_pkg_deps=True).pkg_name, next_level,
            )
            for dep_name in reversed(install_info.package.depends)
        ])
        stack.append(
            StackItem(
                ItemType.TITLE, color_line(" depends on:", ColorsHighlight.cyan), next_level,
            ),
        )


def process_stack_item(
        item: StackItem, already_processed: set[str],
        max_level: int, stack: list[StackItem],
        *,
        description: bool,
        reverse_lookup: bool,
) -> None:
    """Process a single item from the stack."""
    global_padding = 1
    branch_padding = 2
    local_pkgs_dict = PackageDB.get_local_dict()

    if item.item_type == ItemType.PACKAGE:
        level_spaces, desc_spaces = compute_padding(item.level, global_padding, branch_padding)
        if item.content in local_pkgs_dict:
            pkgs = [local_pkgs_dict[item.content]]
        else:
            all_local_provided_packages = PackageDB.get_local_provided_dict()
            if item.content in all_local_provided_packages:
                pkgs = [x.package for x in all_local_provided_packages[item.content]]
            else:
                pkgs = []
                print_stdout(desc_spaces + color_line(item.content, ColorsHighlight.black))
        for pkg in pkgs:
            install_info = InstallInfo(package=pkg)

            if item.content in already_processed:
                print_package_info(install_info, level_spaces, desc_spaces, description=False)
                print_stdout(desc_spaces + "^")
                return

            print_package_info(install_info, level_spaces, desc_spaces, description=description)
            already_processed.add(item.content)

            if item.level < max_level:
                if reverse_lookup:
                    add_requirements_to_stack(stack, install_info, item.level)
                else:
                    add_dependencies_to_stack(stack, install_info, item.level)

    elif item.item_type == ItemType.TITLE:
        _level_spaces, desc_spaces = compute_padding(item.level - 1, global_padding, branch_padding)
        print_stdout(desc_spaces + item.content)

    else:
        raise NotImplementedError


def cli(
        pkgname: str, max_level: int = 2,
        *,
        description: bool = True, reverse_lookup: bool = False,
) -> None:
    """Entry point for the CLI."""
    local_pkgs_dict = PackageDB.get_local_dict()

    if pkgname not in local_pkgs_dict:
        print_error(translate("{pkg} is not installed").format(pkg=bold_line(pkgname)))
        raise SystemExit(6)

    already_processed: set[str] = set()
    stack = [StackItem(ItemType.PACKAGE, pkgname, 0)]

    while stack:
        current_item = stack.pop()
        process_stack_item(
            current_item, already_processed, max_level, stack,
            description=description,
            reverse_lookup=reverse_lookup,
        )


if __name__ == "__main__":
    cli(pkgname=sys.argv[1], max_level=2)
