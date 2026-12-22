# SPDX-FileCopyrightText: 2015 National CyberSecurity Center
#
# SPDX-License-Identifier: AGPL-3.0-or-later

# -*- coding: utf-8 -*-
import re

from intelmq.lib import utils
from intelmq.lib.bot import ParserBot

REGEX_IP = re.compile(r"^[^ \t]+")
REGEX_TIMESTAMP = re.compile(r"# ([^ \t]+ [^ \t]+)")


class BruteForceBlockerParserBot(ParserBot):
    """Parse the Danger Rulez feed"""

    def process(self):
        report = self.receive_message()

        raw_report = utils.base64_decode(report.get("raw"))
        for row in raw_report.splitlines():

            if not row or row.startswith('#'):
                continue

            event = self.new_event(report)

            match = REGEX_IP.search(row)
            ip = None
            if match:
                ip = match.group()

            match = REGEX_TIMESTAMP.search(row)
            timestamp = None
            if match:
                timestamp = match.group(1) + " UTC"

            if not timestamp:
                raise ValueError('No timestamp found.')
            elif not ip:
                raise ValueError('No ip found.')

            event.add('time.source', timestamp)
            event.add('source.ip', ip)
            event.add('classification.type', 'brute-force')
            event.add("raw", row)

            self.send_message(event)
        self.acknowledge_message()


BOT = BruteForceBlockerParserBot
