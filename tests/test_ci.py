import os
import unittest
from unittest.mock import patch

from utils.ci import check_database_url


class StartupConfigurationTests(unittest.TestCase):
    def test_isolated_database_allowed(self):
        value = "postgresql://ci:ci@127.0.0.1:5432/bot_ci"
        with patch.dict(os.environ, {"TEST_DATABASE_URL": value}, clear=True):
            self.assertEqual(check_database_url(), value)

    def test_non_test_databases_rejected(self):
        for value in ("", "postgresql://ci:ci@localhost:5432/bot_cake",
                      "postgresql://ci:ci@remote.example:5432/bot_ci",
                      "postgresql://ci:ci@localhost/bot_ci?host=remote.example"):
            with self.subTest(value=value), patch.dict(
                os.environ, {"TEST_DATABASE_URL": value}, clear=True
            ), self.assertRaises(SystemExit):
                check_database_url()