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
__date__ = '29/12/2026'
__copyright__ = ('Copyright 2026, Unicef')

import json
import os
import tempfile

from django.core.exceptions import SuspiciousOperation
from django.test import RequestFactory

from core.api.base import FilteredAPI
from core.tests.base_tests import TestCase
from geosight.data.models.dashboard import Dashboard


class FilteredAPITest(TestCase):
    """Test that unsafe parameters can't be used on the filter."""

    def setUp(self):
        """To setup test."""
        Dashboard.objects.create(name='Name 1')
        Dashboard.objects.create(name='Name 2')

    def filter(self, params):
        """Filter dashboards by parameters.

        :param params: Parameters of the request.
        :type params: dict
        :return: Names of the dashboards.
        :rtype: list[str]
        """
        request = RequestFactory().get('/', params)
        query = FilteredAPI().filter_query(
            request, Dashboard.objects.all(), []
        )
        return sorted(query.values_list('name', flat=True))

    def test_filter(self):
        """Test the correct filter still works."""
        self.assertEqual(self.filter({}), ['Name 1', 'Name 2'])
        self.assertEqual(self.filter({'name': 'Name 1'}), ['Name 1'])
        self.assertEqual(self.filter({'name': '!Name 1'}), ['Name 2'])
        self.assertEqual(
            self.filter({'name__in': 'Name 1,Name 2'}), ['Name 1', 'Name 2']
        )
        self.assertEqual(self.filter({'name__contains': '2'}), ['Name 2'])

    def test_private_arguments(self):
        """Test private arguments of the django query."""
        for param in [
            '_connector', '_negated', 'project_project__connector'
        ]:
            with self.subTest(param):
                with self.assertRaises(SuspiciousOperation):
                    self.filter({param: 'OR 1=1 OR'})

    def test_spatial_fields(self):
        """Test spatial fields can't be used to write a file."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'attack.tif')
            value = json.dumps({
                'driver': 'GTiff', 'name': path, 'srid': 4326,
                'width': 1, 'height': 1, 'bands': [{'data': [1]}]
            })
            for param in [
                'extent', 'extent__within', 'extent__contains',
                'project_extent__within'
            ]:
                with self.subTest(param):
                    error = None
                    try:
                        self.filter({param: value})
                    except Exception as e:
                        error = e
                    self.assertFalse(os.path.exists(path))
                    self.assertIsInstance(error, SuspiciousOperation)
