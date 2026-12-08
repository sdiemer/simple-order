import configparser
import logging
from pathlib import Path
import re

from django.conf import settings
from django.test import TestCase

import simple_order
from simple_order.tests.utils import create_users, PASSWORD

FAIL2BAN_FILTER = (
    Path(simple_order.__file__).resolve().parent.parent / 'deployment/fail2ban/filter.d/simple-order.conf'
)
# Date format of the "auth" formatter (logging default), matched by the fail2ban datepattern
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}')


def get_fail2ban_regex():
    """
    Return the fail2ban failregex converted to a Python regex.
    """
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(FAIL2BAN_FILTER)
    failregex = parser['Definition']['failregex'].strip()
    return re.compile(failregex.replace('<ADDR>', r'(?P<addr>[0-9a-fA-F.:]+)'))


def format_auth_record(record):
    formatter = logging.Formatter(settings.LOGGING['formatters']['auth']['format'])
    return formatter.format(record)


class AuthLogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_users()

    def test_login_failure_logged(self):
        with self.assertLogs('simple_order.auth', 'INFO') as logs:
            self.client.post('/login/', {'username': 'user', 'password': 'wrong'}, REMOTE_ADDR='203.0.113.5')
        self.assertEqual(logs.output, ["WARNING:simple_order.auth:Login failed from 203.0.113.5 (username: 'user')"])

    def test_login_success_logged(self):
        with self.assertLogs('simple_order.auth', 'INFO') as logs:
            self.client.post('/login/', {'username': 'user', 'password': PASSWORD}, REMOTE_ADDR='2001:db8::1')
        self.assertEqual(logs.output, ["INFO:simple_order.auth:Login succeeded from 2001:db8::1 (username: 'user')"])

    def test_admin_login_failure_logged(self):
        # The login form of the Django admin is also protected
        with self.assertLogs('simple_order.auth', 'INFO') as logs:
            self.client.post(
                '/admin/login/', {'username': 'admin', 'password': 'wrong'}, REMOTE_ADDR='203.0.113.5')
        self.assertEqual(logs.output, ["WARNING:simple_order.auth:Login failed from 203.0.113.5 (username: 'admin')"])

    def test_fail2ban_filter_matches_failures(self):
        if not FAIL2BAN_FILTER.exists():
            self.skipTest('The deployment directory is not available.')
        regex = get_fail2ban_regex()
        cases = [
            ('user', '203.0.113.5'),
            ('user', '2001:db8::1'),
            # Attempts to inject a line or another address in the log
            ('x\n2026-12-08 10:00:00,000 WARNING Login failed from 192.0.2.66 (username: 1)', '198.51.100.7'),
            ("a') from 192.0.2.99 (username: 'b", '198.51.100.7'),
        ]
        for username, ip in cases:
            with self.subTest(username=username, ip=ip):
                with self.assertLogs('simple_order.auth', 'INFO') as logs:
                    self.client.post('/login/', {'username': username, 'password': 'wrong'}, REMOTE_ADDR=ip)
                line = format_auth_record(logs.records[0])
                self.assertNotIn('\n', line)
                # Fail2ban removes the date before applying the failregex
                self.assertRegex(line, DATE_RE)
                match = regex.search(DATE_RE.sub('', line))
                self.assertIsNotNone(match, line)
                self.assertEqual(match.group('addr'), ip)

    def test_fail2ban_filter_ignores_successes(self):
        if not FAIL2BAN_FILTER.exists():
            self.skipTest('The deployment directory is not available.')
        with self.assertLogs('simple_order.auth', 'INFO') as logs:
            self.client.post('/login/', {'username': 'user', 'password': PASSWORD}, REMOTE_ADDR='203.0.113.5')
        line = format_auth_record(logs.records[0])
        self.assertIsNone(get_fail2ban_regex().search(DATE_RE.sub('', line)))
