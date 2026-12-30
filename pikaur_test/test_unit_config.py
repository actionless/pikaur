"""Licensed under GPLv3, see https://www.gnu.org/licenses/"""
# mypy: disable-error-code=no-untyped-def
# pylint: disable=invalid-name

import configparser
import os
import sys
from pathlib import Path
from unittest import TestCase, mock

import pikaur.config as pikaur_config
from pikaur.config import ConfigSchema, ConfigSchemaType, PikaurConfigItem
from pikaur_test.helpers import PikaurTestCase

EXAMPLE_CONFIG_SCHEMA: ConfigSchemaType = {
    "test_section": {
        "SomeBoolProperty": {
            "data_type": "bool",
        },
        "SomeIntProperty": {
            "data_type": "int",
        },
        "SomeStrProperty": {
            "data_type": "str",
        },
    },
}


class PikaurConfigItemTestCase(PikaurTestCase):

    config_item_bool: PikaurConfigItem
    config_item_int: PikaurConfigItem
    config_item_str: PikaurConfigItem
    config_patcher: mock._patch[ConfigSchemaType]  # pylint: disable=unsubscriptable-object

    @classmethod
    def setUpClass(cls):
        example_config_schema: ConfigSchemaType = ConfigSchema().copy()
        example_config_schema.update(EXAMPLE_CONFIG_SCHEMA)
        cls.config_patcher = mock.patch(
            "pikaur.config.ConfigSchema.config_schema", new=example_config_schema,
        )
        cls.config_patcher.start()
        parser = configparser.RawConfigParser()
        parser.add_section("test_section")
        config_section = configparser.SectionProxy(
            parser=parser,
            name="test_section",
        )
        config_section["SomeBoolProperty"] = "yes"
        config_section["SomeIntProperty"] = "2"
        config_section["SomeStrProperty"] = "pkgname"
        # @TODO: implement allowed value and test for trying to set unallowed value:
        # config_section["SomeStrProperty"] = "foo"
        cls.config_item_bool = PikaurConfigItem(
            section=config_section,
            key="SomeBoolProperty",
        )
        cls.config_item_int = PikaurConfigItem(
            section=config_section,
            key="SomeIntProperty",
        )
        cls.config_item_str = PikaurConfigItem(
            section=config_section,
            key="SomeStrProperty",
        )

    @classmethod
    def tearDownClass(cls):
        cls.config_patcher.stop()

    def test_get_value_bool(self):
        value = self.config_item_bool.value
        typed_value = self.config_item_bool.get_bool()
        self.assertEqual(value, "yes")
        self.assertEqual(typed_value, True)
        self.assertIsInstance(typed_value, bool)

    def test_get_value_int(self):
        value = self.config_item_int.value
        typed_value = self.config_item_int.get_int()
        self.assertEqual(value, "2")
        self.assertEqual(typed_value, 2)
        self.assertIsInstance(typed_value, int)

    def test_get_value_str(self):
        value = self.config_item_str.value
        typed_value = self.config_item_str.get_str()
        self.assertEqual(value, typed_value)
        self.assertEqual(value, str(self.config_item_str))
        self.assertEqual(typed_value, "pkgname")
        self.assertIsInstance(typed_value, str)

    def test_error_item_bool_get_str(self):
        with self.assertRaises(TypeError):
            self.config_item_bool.get_str()
        with self.assertRaises(TypeError):
            str(self.config_item_bool)

    def test_error_item_bool_get_int(self):
        with self.assertRaises(TypeError):
            self.config_item_bool.get_int()

    def test_error_item_int_get_str(self):
        with self.assertRaises(TypeError):
            self.config_item_int.get_str()
        with self.assertRaises(TypeError):
            str(self.config_item_int)

    def test_error_item_int_get_bool(self):
        with self.assertRaises(TypeError):
            self.config_item_int.get_bool()

    def test_error_item_str_get_bool(self):
        with self.assertRaises(TypeError):
            self.config_item_str.get_bool()

    def test_error_item_str_get_int(self):
        with self.assertRaises(TypeError):
            self.config_item_str.get_int()


class CachePathResolutionTestCase(TestCase):

    def resolve(self, argv: list[str], env: dict[str, str], config_value: str) -> Path:
        fake_config = mock.Mock()
        fake_config.misc.CachePath.get_str.return_value = config_value
        with (
            mock.patch.object(sys, "argv", argv),
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(pikaur_config, "PikaurConfig", return_value=fake_config),
            mock.patch.object(pikaur_config, "Home", return_value=Path("/home/tester")),
        ):
            return pikaur_config.UserCacheRoot.init_value()

    def test_command_line_overrides_config_and_environment(self):
        self.assertEqual(
            self.resolve(
                ["pikaur", "--xdg-cache-home", "/cli/cache"],
                {"XDG_CACHE_HOME": "/xdg/cache"},
                "/config/cache",
            ),
            Path("/cli/cache"),
        )

    def test_config_cache_path_overrides_xdg_cache_home(self):
        self.assertEqual(
            self.resolve(["pikaur"], {"XDG_CACHE_HOME": "/xdg/cache"}, "/config/cache"),
            Path("/config/cache"),
        )

    def test_xdg_cache_home_is_used_when_config_has_no_cache_path(self):
        self.assertEqual(
            self.resolve(["pikaur"], {"XDG_CACHE_HOME": "/xdg/cache"}, ""),
            Path("/xdg/cache"),
        )

    def test_home_cache_is_used_when_no_cache_path_is_configured(self):
        self.assertEqual(
            self.resolve(["pikaur"], {}, ""),
            Path("/home/tester/.cache"),
        )
