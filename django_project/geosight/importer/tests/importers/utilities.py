# coding=utf-8
"""
GeoSight is UNICEF's geospatial web-based business intelligence platform.

Contact : geosight-no-reply@unicef.org

.. note:: This program is free software; you can redistribute it and/or modify
    it under the terms of the GNU Affero General Public License as published by
    the Free Software Foundation; either version 3 of the License, or
    (at your option) any later version.

"""
__author__ = 'irwan@kartoza.com'
__date__ = '02/04/2024'
__copyright__ = ('Copyright 2023, Unicef')

from unittest.mock import patch

from core.tests.base_tests import TestCase
from geosight.importer.utilities import (
    get_data_from_record, get_nested, ImporterError
)

INJECTION_KEY = (
    'x"] if False else getattr(__import__("os"), "getlogin")() or ["x'
)


class ImporterUtilitiesTest(TestCase):
    """Base for Importer."""

    def test_get_data_from_record(self):
        """Test get_data_from_record."""
        record = {
            'a': 'a',
            'b': 'b',
            'b.b': 'b.b',
            'c': {
                'd': 'd',
                'e': {
                    'f': 'f'
                }
            }
        }

        # Check if not required
        self.assertEqual(
            get_data_from_record('a', record, required=False), 'a'
        )
        self.assertEqual(
            get_data_from_record('b.b', record, required=False), 'b.b'
        )
        self.assertEqual(
            get_data_from_record('c.d', record, required=False), 'd'
        )
        self.assertEqual(
            get_data_from_record('aa', record, required=False), None
        )

        # Check if required
        self.assertEqual(
            get_data_from_record('a', record, required=True), 'a'
        )
        self.assertEqual(
            get_data_from_record('b.b', record, required=True), 'b.b'
        )
        self.assertEqual(
            get_data_from_record('c.d', record, required=True), 'd'
        )
        with self.assertRaises(ImporterError):
            get_data_from_record('aa', record, required=True)

    def test_get_data_from_record_injection(self):
        """Test the key is never executed as code."""
        record = {'a': 'a'}
        with patch('os.getlogin', return_value='injected') as mocked:
            self.assertIsNone(get_data_from_record(INJECTION_KEY, record))
            with self.assertRaises(ImporterError):
                get_data_from_record(INJECTION_KEY, record, required=True)
            with self.assertRaises(KeyError):
                get_nested(record, INJECTION_KEY.split('.'))
            mocked.assert_not_called()

        # It is just a column name
        self.assertEqual(
            get_data_from_record(INJECTION_KEY, {INJECTION_KEY: 'value'}),
            'value'
        )
