# SPDX-FileCopyrightText: 2016-2021 CERT.at GmbH, 2024-2026 Institute for Common Good Technology
#
# SPDX-License-Identifier: AGPL-3.0-or-later

# -*- coding: utf-8 -*-
"""
Testing GethostbynameExpertBot.
"""

import socket
import unittest
from unittest.mock import patch

from re import compile as re_compile

import intelmq.lib.test as test
from intelmq.bots.experts.gethostbyname.expert import GethostbynameExpertBot

EXAMPLE_INPUT = {"__type": "Event",
                 "source.fqdn": "iana.org",
                 "destination.fqdn": "nic.at",
                 "time.observation": "2015-01-01T00:00:00+00:00"
                 }
EXAMPLE_OUTPUT = {"__type": "Event",
                  "source.fqdn": "iana.org",
                  "destination.fqdn": "nic.at",
                  # the addresses change frequently, just test there is anything here. Syntax is checked by harmonization.
                  "source.ip": re_compile("^[0-9a-fA-F:.]+$"),
                  "destination.ip": re_compile("^[0-9a-fA-F:.]+$"),
                  "time.observation": "2015-01-01T00:00:00+00:00"
                  }
NONEXISTING_INPUT = {"__type": "Event",
                     "source.fqdn": "example.invalid",
                     "destination.fqdn": "example.invalid",
                     "time.observation": "2015-01-01T00:00:00+00:00"
                     }
EXAMPLE_URL_INPUT = {"__type": "Event",
                     "source.url": "http://iana.org",
                     }
EXAMPLE_URL_OUTPUT = {"__type": "Event",
                      "source.url": "http://iana.org",
                      "source.ip": re_compile("^[0-9a-fA-F:.]+$"),
                      }
EXISITNG_INPUT = {"__type": "Event",
                  "source.fqdn": "iana.org",
                  "destination.fqdn": "nic.at",
                  "source.ip": "10.0.0.1",
                  "destination.ip": "10.0.0.2",
                  "time.observation": "2015-01-01T00:00:00+00:00"
                  }


def _addrinfo_entry(ip):
    if ":" in ip:
        return (socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip, 0, 0, 0))
    return (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))


@test.skip_internet()
class TestGethostbynameExpertBot(test.BotTestCase, unittest.TestCase):
    """
    A TestCase for GethostbynameExpertBot.
    """

    @classmethod
    def set_bot(cls):
        cls.bot_reference = GethostbynameExpertBot
        cls.sysconfig = {'gaierrors_to_ignore': '-8,-9'}

    def test_existing(self):
        """
        Test bot with domains which exists
        """
        self.input_message = EXAMPLE_INPUT
        self.run_bot()
        self.assertMessageEqual(0, EXAMPLE_OUTPUT)

    def test_gaierrors_to_ignore_none(self):
        """
        Test parameter gaierrors_to_ignore with value none
        """
        self.input_message = EXAMPLE_INPUT
        self.run_bot(parameters={'gaierrors_to_ignore': None})

    def test_non_existing(self):
        self.input_message = NONEXISTING_INPUT
        self.run_bot()
        self.assertMessageEqual(0, NONEXISTING_INPUT)

    def test_no_fqdn(self):
        self.input_message = EXAMPLE_URL_INPUT
        self.run_bot(parameters={"fallback_to_url": False})
        self.assertMessageEqual(0, EXAMPLE_URL_INPUT)

    def test_url(self):
        self.input_message = EXAMPLE_URL_INPUT
        self.run_bot(parameters={"fallback_to_url": True})
        self.assertMessageEqual(0, EXAMPLE_URL_OUTPUT)

    def test_existing_no_overwrite(self):
        self.input_message = EXISITNG_INPUT
        self.run_bot()
        self.assertMessageEqual(0, EXISITNG_INPUT)

    def test_existing_overwrite(self):
        self.input_message = EXISITNG_INPUT
        self.run_bot(parameters={'overwrite': True})
        self.assertMessageEqual(0, EXAMPLE_OUTPUT)

    def test_gaierrors_int(self):
        """ Test an int value of gaierrors_to_ignore, as the manager automatically converts a single value to int. """
        self.input_message = EXAMPLE_INPUT
        self.run_bot(parameters={'gaierrors_to_ignore': -3})
        # We only need to check for no errors


class TestGethostbynameExpertBotMocked(test.BotTestCase, unittest.TestCase):
    """
    Deterministic unit tests for GethostbynameExpertBot using mocked socket.getaddrinfo.
    """

    @classmethod
    def set_bot(cls):
        cls.bot_reference = GethostbynameExpertBot
        cls.sysconfig = {'gaierrors_to_ignore': '-8,-9'}

    @patch('socket.getaddrinfo')
    def test_multiple_ipv4_and_ipv6_deduplicated(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.0.2.1", 0)),
            (socket.AF_INET, socket.SOCK_DGRAM, 17, "", ("192.0.2.1", 0)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.0.2.2", 0)),
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2001:db8::1", 0, 0, 0)),
            (socket.AF_INET6, socket.SOCK_DGRAM, 17, "", ("2001:0db8::1", 0, 0, 0)),
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fe80::1%eth0", 0, 0, 2)),
            (socket.AF_INET6, socket.SOCK_DGRAM, 17, "", ("fe80::1", 0, 0, 0)),
        ]
        self.input_message = {
            "__type": "Event",
            "source.fqdn": "example.com",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.run_bot()
        self.assertOutputQueueLen(4)
        for idx, expected_ip in enumerate(["192.0.2.1", "192.0.2.2", "2001:db8::1", "fe80::1"]):
            self.assertMessageEqual(idx, {
                "__type": "Event",
                "source.fqdn": "example.com",
                "source.ip": expected_ip,
                "time.observation": "2015-01-01T00:00:00+00:00",
            })
        mock_getaddrinfo.assert_called_once_with("example.com", None)

    @patch('socket.getaddrinfo')
    def test_ipv6_only_domain(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = [_addrinfo_entry("2001:db8::42")]
        self.input_message = {
            "__type": "Event",
            "source.fqdn": "ipv6only.example",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.run_bot()
        self.assertOutputQueueLen(1)
        self.assertMessageEqual(0, {
            "__type": "Event",
            "source.fqdn": "ipv6only.example",
            "source.ip": "2001:db8::42",
            "time.observation": "2015-01-01T00:00:00+00:00",
        })

    @patch('socket.getaddrinfo')
    def test_source_and_destination_cartesian_product(self, mock_getaddrinfo):
        def fake_getaddrinfo(host, port):
            if host == "src.example":
                return [_addrinfo_entry("192.0.2.1"), _addrinfo_entry("2001:db8::1")]
            if host == "dst.example":
                return [_addrinfo_entry("198.51.100.1"), _addrinfo_entry("2001:db8::2")]
            raise socket.gaierror(-2, "Name or service not known")

        mock_getaddrinfo.side_effect = fake_getaddrinfo
        self.input_message = {
            "__type": "Event",
            "source.fqdn": "src.example",
            "destination.fqdn": "dst.example",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.run_bot()
        self.assertOutputQueueLen(4)
        expected_pairs = [
            ("192.0.2.1", "198.51.100.1"),
            ("192.0.2.1", "2001:db8::2"),
            ("2001:db8::1", "198.51.100.1"),
            ("2001:db8::1", "2001:db8::2"),
        ]
        for idx, (src_ip, dst_ip) in enumerate(expected_pairs):
            self.assertMessageEqual(idx, {
                "__type": "Event",
                "source.fqdn": "src.example",
                "destination.fqdn": "dst.example",
                "source.ip": src_ip,
                "destination.ip": dst_ip,
                "time.observation": "2015-01-01T00:00:00+00:00",
            })
        self.assertEqual(mock_getaddrinfo.call_count, 2)

    @patch('socket.getaddrinfo')
    def test_no_overwrite_skips_resolution(self, mock_getaddrinfo):
        existing_event = {
            "__type": "Event",
            "source.fqdn": "example.com",
            "source.ip": "10.0.0.1",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.input_message = existing_event
        self.run_bot()
        self.assertOutputQueueLen(1)
        self.assertMessageEqual(0, existing_event)
        mock_getaddrinfo.assert_not_called()

    @patch('socket.getaddrinfo')
    def test_overwrite_multiple_ips(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = [
            _addrinfo_entry("192.0.2.10"),
            _addrinfo_entry("2001:db8::10"),
        ]
        self.input_message = {
            "__type": "Event",
            "source.fqdn": "example.com",
            "source.ip": "10.0.0.1",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.run_bot(parameters={'overwrite': True})
        self.assertOutputQueueLen(2)
        for idx, expected_ip in enumerate(["192.0.2.10", "2001:db8::10"]):
            self.assertMessageEqual(idx, {
                "__type": "Event",
                "source.fqdn": "example.com",
                "source.ip": expected_ip,
                "time.observation": "2015-01-01T00:00:00+00:00",
            })

    @patch('socket.getaddrinfo')
    def test_invalid_and_empty_results_preserve_event(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = [
            _addrinfo_entry("0.0.0.0"),
            _addrinfo_entry("192.0.2.5"),
        ]
        base_event = {
            "__type": "Event",
            "source.fqdn": "example.com",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.input_message = base_event
        self.run_bot()
        self.assertOutputQueueLen(1)
        self.assertMessageEqual(0, {**base_event, "source.ip": "192.0.2.5"})

        mock_getaddrinfo.return_value = [_addrinfo_entry("0.0.0.0")]
        self.input_message = base_event
        self.run_bot()
        self.assertOutputQueueLen(1)
        self.assertMessageEqual(0, base_event)

        mock_getaddrinfo.return_value = []
        self.input_message = base_event
        self.run_bot()
        self.assertOutputQueueLen(1)
        self.assertMessageEqual(0, base_event)

    @patch('socket.getaddrinfo')
    def test_url_fallback_multiple_ips(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = [
            _addrinfo_entry("192.0.2.20"),
            _addrinfo_entry("2001:db8::20"),
        ]
        self.input_message = {
            "__type": "Event",
            "source.url": "https://example.com/path",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.run_bot(parameters={"fallback_to_url": True})
        self.assertOutputQueueLen(2)
        for idx, expected_ip in enumerate(["192.0.2.20", "2001:db8::20"]):
            self.assertMessageEqual(idx, {
                "__type": "Event",
                "source.url": "https://example.com/path",
                "source.ip": expected_ip,
                "time.observation": "2015-01-01T00:00:00+00:00",
            })

    @patch('socket.getaddrinfo')
    def test_ignored_gaierror_preserves_resolved_source_events(self, mock_getaddrinfo):
        def fake_getaddrinfo(host, port):
            if host == "src.example":
                return [_addrinfo_entry("192.0.2.1"), _addrinfo_entry("2001:db8::1")]
            raise socket.gaierror(-2, "Name or service not known")

        mock_getaddrinfo.side_effect = fake_getaddrinfo
        self.input_message = {
            "__type": "Event",
            "source.fqdn": "src.example",
            "destination.fqdn": "missing.invalid",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.run_bot()
        self.assertOutputQueueLen(2)
        for idx, expected_ip in enumerate(["192.0.2.1", "2001:db8::1"]):
            self.assertMessageEqual(idx, {
                "__type": "Event",
                "source.fqdn": "src.example",
                "destination.fqdn": "missing.invalid",
                "source.ip": expected_ip,
                "time.observation": "2015-01-01T00:00:00+00:00",
            })

    @patch('socket.getaddrinfo')
    def test_unignored_gaierror_sends_no_partial_events(self, mock_getaddrinfo):
        def fake_getaddrinfo(host, port):
            if host == "src.example":
                return [_addrinfo_entry("192.0.2.1"), _addrinfo_entry("2001:db8::1")]
            raise socket.gaierror(-3, "Temporary failure in name resolution")

        mock_getaddrinfo.side_effect = fake_getaddrinfo
        self.input_message = {
            "__type": "Event",
            "source.fqdn": "src.example",
            "destination.fqdn": "dst.example",
            "time.observation": "2015-01-01T00:00:00+00:00",
        }
        self.run_bot(allowed_error_count=1)
        self.assertOutputQueueLen(0)


if __name__ == '__main__':  # pragma: no cover
    unittest.main()
