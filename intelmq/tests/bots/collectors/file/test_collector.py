# SPDX-FileCopyrightText: 2016 Sebastian Wagner
#
# SPDX-License-Identifier: AGPL-3.0-or-later

# -*- coding: utf-8 -*-
"""
Testing File Collector
"""
import os
import re
import unittest
import fcntl

import intelmq.lib.exceptions as exceptions
import intelmq.lib.test as test
import intelmq.lib.utils as utils
from intelmq.bots.collectors.file.collector_file import FileCollectorBot

PATH = os.path.join(os.path.dirname(__file__), 'testfile.txt')
with open(PATH) as handle:
    EXAMPLE_FILE = handle.read()

OUTPUT = {"__type": "Report",
          "feed.name": "Example feed",
          "feed.accuracy": 100.,
          "feed.url": "file://localhost" + PATH,
          "raw": utils.base64_encode(EXAMPLE_FILE),
          "extra.file_name": "testfile.txt",
          }


class TestFileCollectorBot(test.BotTestCase, unittest.TestCase):
    """
    A TestCase for FileCollectorBot.
    """

    @classmethod
    def set_bot(cls):
        cls.bot_reference = FileCollectorBot
        file_path = os.path.dirname(__file__)
        cls.sysconfig = {'path': file_path,
                         'postfix': '.txt',
                         'delete_file': False,
                         'name': 'Example feed',
                         'chunk_size': None,
                         'chunk_replicate_header': True,
                         }

    def test_events(self):
        """ Test if correct Events have been produced. """
        self.run_bot(iterations=1)

        self.assertMessageEqual(0, OUTPUT)

    def test_file_lock(self):
        f = open(PATH, 'rb')
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.run_bot(iterations=1)
        self.assertLogMatches(f'File {PATH!r} is locked by another process, skipping.', levelname="INFO")
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()
        self.run_bot(iterations=1)
        self.assertMessageEqual(0, OUTPUT)

    def test_path_does_not_exist(self):
        """ Test if a missing directory is reported as missing. """
        missing = os.path.join(os.path.dirname(__file__), 'does-not-exist')
        with self.assertRaisesRegex(ValueError, "does not exist or could not be accessed: " + re.escape(repr(missing))):
            self.run_bot(parameters={'path': missing})

    def test_path_is_not_a_directory(self):
        """ Test if an existing path, which is not a directory, is rejected. """
        with self.assertRaises(exceptions.InvalidArgument):
            self.run_bot(parameters={'path': PATH})


if __name__ == '__main__':  # pragma: no cover
    unittest.main()
