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
__date__ = '13/06/2023'
__copyright__ = ('Copyright 2023, Unicef')

import copy
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse

from geosight.data.models.indicator import Indicator, IndicatorGroup
from geosight.permission.models.factory import PERMISSIONS
from geosight.permission.tests._base import BasePermissionTest

User = get_user_model()


class IndicatorListApiTest(BasePermissionTest.TestCase):
    """Test for context list api."""

    payload = {
        'name': 'name',
        'group': 'group'
    }

    def create_resource(self, user):
        """Create resource function."""
        payload = copy.deepcopy(self.payload)
        group = IndicatorGroup.objects.create(name=payload['group'])
        del payload['group']
        return Indicator.permissions.create(
            user=user,
            group=group,
            **payload
        )

    def get_resources(self, user):
        """Create resource function."""
        return Indicator.permissions.list(user).order_by('id')

    def test_list_api(self):
        """Test list API."""
        url = reverse('indicator-list-api')
        self.permission.organization_permission = PERMISSIONS.NONE.name
        self.permission.public_permission = PERMISSIONS.NONE.name
        self.permission.save()

        # Check the list returned
        response = self.assertRequestGetView(url, 200)  # Non login
        self.assertEqual(len(response.json()), 0)

        response = self.assertRequestGetView(url, 200, self.viewer)  # Viewer
        self.assertEqual(len(response.json()), 0)

        response = self.assertRequestGetView(url, 200, self.contributor)
        self.assertEqual(len(response.json()), 0)

        response = self.assertRequestGetView(url, 200, self.creator)  # Creator
        self.assertEqual(len(response.json()), 0)

        response = self.assertRequestGetView(url, 200, self.viewer_in_group)
        self.assertEqual(len(response.json()), 0)

        response = self.assertRequestGetView(url, 200, self.creator_in_group)
        self.assertEqual(len(response.json()), 0)

        response = self.assertRequestGetView(
            url, 200, self.resource_creator)  # Creator
        self.assertEqual(len(response.json()), 1)

        response = self.assertRequestGetView(url, 200, self.admin)  # Admin
        self.assertEqual(len(response.json()), 1)

        # sharing
        self.permission.update_user_permission(
            self.contributor, PERMISSIONS.READ.name)
        response = self.assertRequestGetView(
            url, 200, self.contributor)  # Contributor
        self.assertEqual(len(response.json()), 1)

        self.permission.update_group_permission(
            self.group, PERMISSIONS.READ.name)
        response = self.assertRequestGetView(url, 200, self.viewer_in_group)
        self.assertEqual(len(response.json()), 1)
        response = self.assertRequestGetView(url, 200, self.creator_in_group)
        self.assertEqual(len(response.json()), 1)

        self.permission.public_permission = PERMISSIONS.LIST.name
        self.permission.save()

        response = self.assertRequestGetView(url, 200, self.viewer)  # Viewer
        self.assertEqual(len(response.json()), 1)

        self.permission.organization_permission = PERMISSIONS.LIST.name
        self.permission.save()

        response = self.assertRequestGetView(url, 200)  # Viewer
        self.assertEqual(len(response.json()), 1)

    def test_delete_api(self):
        """Test list API."""
        resource = self.create_resource(self.creator)
        url = reverse('indicator-detail-api', kwargs={'pk': resource.id})
        self.assertRequestDeleteView(url, 403)
        self.assertRequestDeleteView(url, 403, self.viewer)
        self.assertRequestDeleteView(url, 403, self.contributor)
        self.assertRequestDeleteView(url, 403, self.resource_creator)

        response = self.assertRequestGetView(
            reverse('indicator-list-api'), 200, self.creator)
        self.assertEqual(len(response.json()), 1)

        self.assertRequestDeleteView(url, 200, self.creator)
        response = self.assertRequestGetView(
            reverse('indicator-list-api'), 200, self.creator)
        self.assertEqual(len(response.json()), 0)

    def test_similarity_api(self):
        """Test similarity API."""
        Indicator.objects.create(name='Indicator A')
        Indicator.objects.create(name='Indicator B')
        Indicator.objects.create(name='Indicator C')
        Indicator.objects.create(name='Example A')
        url = reverse('indicator-search-similarity-api')
        self.assertRequestPostView(url, 403, {"name": "indicator"})
        response = self.assertRequestPostView(
            url, 200, {"name": "indicator"}, self.admin
        )
        data = response.data
        self.assertEqual(len(data), 3)
        self.assertEqual(data[0]['name'], 'Indicator A')
        self.assertEqual(data[0]['name_score'], 0.8333333)
        self.assertEqual(data[1]['name'], 'Indicator B')
        self.assertEqual(data[1]['name_score'], 0.8333333)
        self.assertEqual(data[2]['name'], 'Indicator C')
        self.assertEqual(data[2]['name_score'], 0.8333333)

        response = self.assertRequestPostView(
            url, 200, {"name": "example"}, self.admin
        )
        data = response.data
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['name'], 'Example A')
        self.assertEqual(data[0]['name_score'], 0.8)

        response = self.assertRequestPostView(
            url, 200, {"name": "dicator A"}, self.admin
        )
        data = response.data
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['name'], 'Indicator A')
        self.assertEqual(data[0]['name_score'], 0.5714286)

        response = self.assertRequestPostView(
            url, 200, {"name": "Example A"}, self.admin
        )
        data = response.data
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['name'], 'Example A')
        self.assertEqual(data[0]['name_score'], 1)

    def test_similarity_api_with_quote(self):
        """Test similarity API with quote and percent in the input."""
        name = "Children's health 100%"
        Indicator.objects.create(name=name, description="It's 50%")
        response = self.assertRequestPostView(
            reverse('indicator-search-similarity-api'), 200,
            {"name": name, "description": "It's 50%"}, self.admin
        )
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], name)
        self.assertEqual(response.data[0]['name_score'], 1)
        self.assertEqual(response.data[0]['description_score'], 1)

    def test_similarity_api_sql_injection(self):
        """Test similarity API does not execute SQL from the input."""
        url = reverse('indicator-search-similarity-api')
        select = (
            "id, name, description from geosight_data_indicator "
            "UNION SELECT 1, 1, 1, 'injected', 'injected') as q -- "
        )
        payloads = [
            {
                "name": "zzz",
                "description": f"zzz') as description_score, {select}"
            },
            {
                "name": (
                    f"zzz') as name_score, 1 as description_score, {select}"
                )
            },
        ]
        for payload in payloads:
            response = self.assertRequestPostView(
                url, 200, payload, self.viewer
            )
            self.assertNotIn(
                'injected', [row['name'] for row in response.data]
            )

    def test_similarity_api_hide_error(self):
        """Test similarity API does not return the raw error."""
        with patch.object(
                Indicator, 'search', side_effect=Exception('raw db error')
        ):
            response = self.assertRequestPostView(
                reverse('indicator-search-similarity-api'), 400,
                {"name": "indicator"}, self.admin
            )
        self.assertNotIn('raw db error', response.content.decode())
