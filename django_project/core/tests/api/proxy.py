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

from unittest.mock import patch

from core.models.profile import ROLES
from core.tests.base_tests import APITestCase
from core.tests.model_factories import create_user


class ProxyApiTest(APITestCase):
    """Test the server can not be used to open any url."""

    def test_no_open_proxy(self):
        """Test proxy does not exist, for anonymous and for admin."""
        admin = create_user(ROLES.SUPER_ADMIN.name, password=self.password)
        with patch('requests.get') as mock_get:
            mock_get.return_value.content = b'internal'
            mock_get.return_value.status_code = 200
            mock_get.return_value.headers = {'Content-Type': 'text/plain'}
            for url in ['/proxy', '/proxy/']:
                for user in [None, admin]:
                    self.assertRequestGetView(
                        f'{url}?url=http://redis:6379/', 404, user=user
                    )
            mock_get.assert_not_called()
