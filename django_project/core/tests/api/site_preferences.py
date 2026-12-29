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

from django.contrib.auth.models import AnonymousUser
from django.core import signing
from django.test import RequestFactory

from core.context_processors.global_context import global_context
from core.models.preferences import SitePreferences
from core.models.profile import ROLES
from core.tests.base_tests import TestCase
from core.tests.model_factories import create_user
from geosight.georepo.request import GeorepoRequest


class SitePreferencesExposureTest(TestCase):
    """Test the secrets of the preferences are not rendered on the pages."""

    def test_machine_info_fetcher_config(self):
        """Test the config of machine info fetcher is not on the page."""
        pref = SitePreferences.preferences()
        pref.machine_info_fetcher_config = {
            'api_key': 'machine-info-secret',
            'user_email': 'machine-info@example.com'
        }
        pref.save()

        request = RequestFactory().get('/')
        for user in [AnonymousUser(), create_user(ROLES.SUPER_ADMIN.name)]:
            request.user = user
            context = global_context(request)
            self.assertNotIn(
                'machine_info_fetcher_config', context['preferences']
            )
            # This is what base.html renders
            self.assertNotIn('machine-info', context['preferences_js'])

    def test_georepo_api_key_level_4(self):
        """Test the level 4 key is just used by server, not on the page."""
        pref = SitePreferences.preferences()
        pref.georepo_api_key_level_1 = signing.dumps('georepo-level-1')
        pref.georepo_api_key_level_1_email = 'level-1@example.com'
        pref.georepo_api_key_level_4 = signing.dumps('georepo-level-4')
        pref.georepo_api_key_level_4_email = 'level-4@example.com'

        request = RequestFactory().get('/')
        users = [AnonymousUser(), create_user(ROLES.SUPER_ADMIN.name)]
        for using_user_api_key in [True, False]:
            pref.georepo_using_user_api_key = using_user_api_key
            pref.save()
            for user in users:
                request.user = user
                context = global_context(request)
                self.assertEqual(
                    context['preferences']['georepo_api']['api_key'],
                    'georepo-level-1'
                )
                self.assertNotIn('level-4', context['preferences_js'])

            # Request from server still uses level 4
            self.assertEqual(
                GeorepoRequest().urls.headers['Authorization'],
                'Token georepo-level-4'
            )
