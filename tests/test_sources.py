import unittest
from unittest.mock import patch

from tools.lock_sources import inspect
from tools.routing import read


class SourceTest(unittest.TestCase):
    def test_drift_and_missing_source(self):
        pin=read('sources/lock.json')[0]
        with patch('tools.lock_sources.fetch',return_value=b'changed source'):
            self.assertEqual(inspect(pin)['status'],'REVIEW')
        with patch('tools.lock_sources.fetch',side_effect=OSError('offline')):
            self.assertEqual(inspect(pin)['status'],'BLOCKED')
        self.assertEqual(pin['status'],'MATCH')
