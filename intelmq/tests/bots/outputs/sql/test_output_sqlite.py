# SPDX-FileCopyrightText: 2025 IntelMQ Team
#
# SPDX-License-Identifier: AGPL-3.0-or-later

# -*- coding: utf-8 -*-
import unittest
from unittest import mock

import intelmq.lib.test as test
from intelmq.bots.outputs.sql.output import SQLOutputBot

INPUT1 = {"__type": "Event",
          "classification.type": "infected-system",
          "source.asn": 64496,
          }


class TestSQLiteOutputBot(test.BotTestCase, unittest.TestCase):

    @classmethod
    def set_bot(cls):
        cls.bot_reference = SQLOutputBot
        cls.default_input_message = INPUT1
        cls.sysconfig = {"engine": "sqlite",
                         "database": ":memory:",
                         "table": "tests"}

    def test_query_parameters_are_tuple(self):
        """
        Some database drivers, e.g. pymssql, do not accept a list as query parameters.
        https://github.com/certtools/intelmq/issues/2255
        """
        with mock.patch('sqlite3.connect') as mock_connect:
            mock_cur = mock_connect.return_value.cursor.return_value
            self.run_bot()

        values = mock_cur.execute.call_args[0][1]
        self.assertIsInstance(values, tuple)
        self.assertCountEqual(values, ("infected-system", 64496))


if __name__ == '__main__':  # pragma: no cover
    unittest.main()
