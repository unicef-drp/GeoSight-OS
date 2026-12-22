# coding=utf-8
"""
GeoSight is UNICEF's geospatial web-based business intelligence platform.

Contact : geosight-no-reply@unicef.org

.. note:: This program is free software; you can redistribute it and/or modify
    it under the terms of the GNU Affero General Public License as published by
    the Free Software Foundation; either version 3 of the License, or
    (at your option) any later version.

"""
__author__ = 'Jan Burdziej'
__date__ = '02/12/2026'
__copyright__ = ('Copyright 2023, Unicef')

from datetime import datetime

from django.urls import reverse

from geosight.data.models import IndicatorType
from geosight.data.tests.model_factories import IndicatorF
from geosight.georepo.request.data import GeorepoEntity
from geosight.georepo.tests.model_factories.reference_layer import (
    ReferenceLayerF
)
from geosight.permission.models.factory import PERMISSIONS
from geosight.permission.tests._base import BasePermissionTest


class IndicatorValueVersionsApiTest(BasePermissionTest.TestCase):
    """Latest value per place when a place has several boundary versions.

    The same place (concept uuid) can have values stored under the ucode
    of an older boundary version (V1) and of a newer one (V2).
    With ``latest_value_by=concept_uuid`` the place is counted once.
    """

    def create_resource(self, user):
        """Create resource function."""
        return None

    def get_resources(self, user):
        """Create resource function."""
        return None

    def _entity(
            self, ucode, concept_uuid, start_date, admin_level=0,
            parent=None
    ):
        """Create an entity of a boundary version."""
        data = {
            'name': ucode,
            'ucode': ucode,
            'concept_uuid': concept_uuid,
            'admin_level': admin_level,
            'start_date': start_date,
        }
        if parent:
            data['parents'] = [{'ucode': parent, 'admin_level': 0}]
        GeorepoEntity(data).get_or_create(self.ref)

    def _value(self, ucode, date_str, value, admin_level=0):
        """Save a value under a ucode."""
        self.indicator.save_value(
            datetime.strptime(date_str, '%Y-%m-%d'), ucode, value,
            reference_layer=self.ref, admin_level=admin_level
        )

    def setUp(self):
        """To setup test."""
        super().setUp()
        self.ref = ReferenceLayerF()

        # Country with two versions, different dates
        self._entity('DOM_V1', 'concept-dom', '2020-01-01T00:00:00Z')
        self._entity('DOM_V2', 'concept-dom', '2024-01-01T00:00:00Z')
        # Country with one version
        self._entity('HTI_V1', 'concept-hti', '2020-01-01T00:00:00Z')
        # Country with two versions, same start date (as the demo data)
        self._entity('KEN_V1', 'concept-ken', '2023-11-30T00:00:00Z')
        self._entity('KEN_V2', 'concept-ken', '2023-11-30T00:00:00Z')
        # Provinces at V2 while their country stays at V1
        self._entity(
            'DOM_0001_V1', 'concept-dom-1', '2020-01-01T00:00:00Z', 1, 'DOM_V1'
        )
        self._entity(
            'DOM_0001_V2', 'concept-dom-1', '2024-01-01T00:00:00Z', 1, 'DOM_V1'
        )

        self.indicator = IndicatorF(
            name='Versions', creator=self.creator,
            type=IndicatorType.FLOAT
        )
        permission = self.indicator.permission
        permission.public_permission = PERMISSIONS.READ_DATA.name
        permission.save()

        # Country level
        self._value('DOM_V1', '2025-01-01', 100)
        self._value('DOM_V2', '2026-01-01', 120)
        self._value('HTI_V1', '2025-06-01', 50)
        self._value('KEN_V1', '2025-01-01', 1)
        self._value('KEN_V2', '2025-01-01', 10)
        # Province level, same date for both versions
        self._value('DOM_0001_V1', '2025-01-01', 10, 1)
        self._value('DOM_0001_V2', '2025-01-01', 12, 1)

    def _statistic(self, params, code=200):
        """Return the statistic response."""
        url = (
            f"{reverse('indicators_data-statistic')}"
            f"?indicator_id__in={self.indicator.id}"
            f"&latest_value=true&{params}"
        )
        return self.assertRequestGetView(url, code)

    def _list(self, params):
        """Return the values of the list endpoint, by geom_id."""
        url = (
            f"{reverse('indicators_data-list')}"
            f"?indicator_id__in={self.indicator.id}&page_size=100&{params}"
        )
        response = self.assertRequestGetView(url, 200, user=self.admin)
        return {
            row['geometry_code']: row['value']
            for row in response.json()['results']
        }

    def test_default_latest_value_per_ucode(self):
        """Without latest_value_by, each ucode keeps its own latest value."""
        result = self._statistic(
            'admin_level=0&aggregate_methods=sum,count'
        ).json()
        # DOM_V1 + DOM_V2 + HTI_V1 + KEN_V1 + KEN_V2
        self.assertEqual(result['count'], 5)
        self.assertEqual(result['sum'], 281)

    def test_latest_value_by_concept_uuid(self):
        """With latest_value_by=concept_uuid, each place is counted once."""
        result = self._statistic(
            'admin_level=0&aggregate_methods=sum,count'
            '&latest_value_by=concept_uuid'
        ).json()
        # DOM_V2 (newest date) + HTI_V1 + KEN_V2 (later stored row)
        self.assertEqual(result['count'], 3)
        self.assertEqual(result['sum'], 180)

    def test_latest_value_by_concept_uuid_grouped(self):
        """The grouped statistic uses the same latest values."""
        response = self._statistic(
            'admin_level=0&aggregate_methods=sum'
            '&latest_value_by=concept_uuid&group_by=indicator_id'
        )
        self.assertEqual(
            response.json(),
            [{'indicator_id': self.indicator.id, 'sum': 180}]
        )

    def test_latest_value_by_concept_uuid_last_known_window(self):
        """Last known value up to a date: newest value in the window."""
        result = self._statistic(
            'admin_level=0&aggregate_methods=sum,count'
            '&latest_value_by=concept_uuid'
            '&date__gte=2000-01-01&date__lte=2025-12-31'
        ).json()
        # DOM_V1 (DOM_V2 is after the window) + HTI_V1 + KEN_V2
        self.assertEqual(result['count'], 3)
        self.assertEqual(result['sum'], 160)

    def test_latest_value_by_concept_uuid_period_window(self):
        """Period only: values dated inside the period."""
        result = self._statistic(
            'admin_level=0&aggregate_methods=sum,count'
            '&latest_value_by=concept_uuid'
            '&date__gte=2026-01-01&date__lte=2026-12-31'
        ).json()
        self.assertEqual(result['count'], 1)
        self.assertEqual(result['sum'], 120)

    def test_latest_value_by_concept_uuid_same_date(self):
        """Same date: the newer boundary version wins."""
        result = self._statistic(
            'admin_level=1&aggregate_methods=sum,count'
            '&latest_value_by=concept_uuid'
        ).json()
        # Provinces at V2 under a country at V1: DOM_0001_V2
        self.assertEqual(result['count'], 1)
        self.assertEqual(result['sum'], 12)

    def test_latest_value_by_concept_uuid_country_filter(self):
        """Country concept filter keeps V2 provinces of a V1 country."""
        result = self._statistic(
            'admin_level=1&aggregate_methods=sum'
            '&latest_value_by=concept_uuid'
            '&country_concept_uuid__in=concept-dom'
        ).json()
        self.assertEqual(result['sum'], 12)

    def test_latest_value_by_invalid(self):
        """Only concept_uuid is accepted."""
        self._statistic(
            'aggregate_methods=sum&latest_value_by=name', 400
        )

    def test_indicator_list_version_fields(self):
        """The map request returns what the dashboard needs per version.

        The dashboard keeps the latest row of each ucode, then one row per
        concept uuid: the newest date, then the later entity start date,
        then the higher id.
        """
        url = (
            f"{reverse('indicator_data-list', args=[self.indicator.id])}"
            f"?page_size=100&admin_level=0&distinct=geom_id"
            f"&sort=geom_id,-date"
            f"&fields=geometry_code,value,concept_uuid,date,"
            f"entity_start_date,id"
            f"&country_concept_uuid__in=concept-dom,concept-hti,concept-ken"
        )
        response = self.assertRequestGetView(url, 200, user=self.admin)
        rows = {
            row['geometry_code']: row for row in response.json()['results']
        }
        self.assertEqual(
            sorted(rows.keys()),
            ['DOM_V1', 'DOM_V2', 'HTI_V1', 'KEN_V1', 'KEN_V2']
        )
        self.assertEqual(rows['DOM_V1']['concept_uuid'], 'concept-dom')
        self.assertEqual(rows['DOM_V2']['concept_uuid'], 'concept-dom')
        self.assertLess(
            rows['DOM_V1']['entity_start_date'],
            rows['DOM_V2']['entity_start_date']
        )
        # Same date and same start date: the later stored row wins
        self.assertEqual(
            rows['KEN_V1']['entity_start_date'],
            rows['KEN_V2']['entity_start_date']
        )
        self.assertLess(rows['KEN_V1']['id'], rows['KEN_V2']['id'])

    def test_history_is_kept(self):
        """All stored rows stay available."""
        values = self._list('admin_level=0')
        self.assertEqual(len(values), 5)
        values = self._list('admin_level=1')
        self.assertEqual(len(values), 2)
