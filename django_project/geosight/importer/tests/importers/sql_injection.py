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

import uuid
from types import SimpleNamespace

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connections
from django.test.testcases import TestCase

from geosight.importer.importers.query_data import (
    QueryDataImporter, QueryError
)

User = get_user_model()


class SqlInjectionTest(TestCase):
    """Test that inputs of the importer can't inject the SQL."""

    databases = '__all__'

    fields = [
        {'name': 'ucode', 'type': 'string'},
        {'name': 'population', 'type': 'number'},
        {'name': 'Area Name', 'type': 'string'},
        {'name': 'day', 'type': 'date'},
    ]

    def setUp(self):
        """To setup test."""
        with connections['temp'].cursor() as cursor:
            # Injected query should fail instead of waiting for locked table
            cursor.execute("SET LOCAL lock_timeout = '2s'")
            cursor.execute(
                f'CREATE SCHEMA IF NOT EXISTS {settings.TEMP_SCHEMA_NAME}'
            )
        self.table = f'temp_data_{uuid.uuid4().hex}'
        self.query = QueryDataImporter()
        self.query.importer = SimpleNamespace(
            data_table_name=f'{settings.TEMP_SCHEMA_NAME}.{self.table}'
        )

    def run_query(self, **kwargs):
        """Run the query.

        :param kwargs: Parameters that are replaced.
        :type kwargs: dict
        :return: Value by ucode.
        :rtype: dict
        """
        params = {
            'data': [
                {
                    'ucode': 'A', 'population': 1,
                    'Area Name': "O'Brien", 'day': '2020-01-01'
                },
                {
                    'ucode': 'B', 'population': 5,
                    'Area Name': '100% (new)', 'day': '2020-06-01'
                },
                {
                    'ucode': 'C', 'population': 10,
                    'Area Name': None, 'day': '2999-01-01'
                },
            ],
            'fields': self.fields,
            'group_field': 'ucode',
            'aggregation': 'MAX(population)',
            **kwargs
        }
        return {
            row['ucode']: row['value']
            for row in self.query.querying_data(**params)
        }

    def assert_filter(self, input_filter, codes):
        """Assert codes that are returned by the filter.

        :param input_filter: The filter.
        :type input_filter: str
        :param codes: Expected codes.
        :type codes: str
        """
        with self.subTest(input_filter):
            self.assertEqual(
                ''.join(sorted(self.run_query(input_filter=input_filter))),
                codes
            )

    def test_supported_filters(self):
        """Test all filters that are created by the filter form."""
        for input_filter, codes in [
            ('', 'ABC'),
            ('population > 3', 'BC'),
            ('population>=5 AND population <= 5', 'B'),
            ('population <> 5', 'AC'),
            ('population > -1.5', 'ABC'),
            ('POPULATION = 5', 'B'),
            ('population BETWEEN 1 AND 5', 'AB'),
            ("ucode = 'A' or ucode = 'C'", 'AC'),
            ("ucode IN ('A','B')", 'AB'),
            ("ucode NOT IN ('A','B')", 'C'),
            ("ucode IN ('')", ''),
            ("ucode = 'A' OR ucode = 'B' AND population > 5", 'A'),
            ("(ucode = 'A' OR ucode = 'B') AND population > 3", 'B'),
            ("NOT ucode = 'A'", 'BC'),
            ('"Area Name" = "O\'Brien"', 'A'),
            ("\"Area Name\" = 'O''Brien'", 'A'),
            ("\"Area Name\" LIKE '%100% (%'", 'B'),
            ("\"Area Name\" NOT LIKE '%new%'", 'A'),
            ('"Area Name" IS NULL', 'C'),
            ('"Area Name" IS NOT NULL', 'AB'),
            ("day >= '2020-06-01T00:00:00'", 'BC'),
            (
                "day BETWEEN '2020-01-01T00:00:00' "
                "AND '2020-12-01T00:00:00'", 'AB'
            ),
            ("day > now() - interval '1 days'", 'C'),
            ("day < now() + interval '2 years'", 'AB'),
        ]:
            self.assert_filter(input_filter, codes)

    def test_aggregations(self):
        """Test aggregations."""
        for aggregation, value in [
            ('COUNT', 1), ('COUNT()', 1), ('SUM(population)', 5),
            ('MIN(population)', 5), ('AVG(population)', 5),
            ('MAJORITY(population)', 5), ('MINORITY(population)', 5),
        ]:
            with self.subTest(aggregation):
                self.assertEqual(
                    self.run_query(aggregation=aggregation)['B'], value
                )

    def assert_rejected(self, **kwargs):
        """Assert the input is rejected before any query is executed.

        :param kwargs: Parameters of the query.
        :type kwargs: dict
        """
        with self.subTest(str(kwargs)):
            with self.assertRaises(QueryError):
                self.run_query(**kwargs)
            with connections['temp'].cursor() as cursor:
                cursor.execute(
                    'SELECT to_regclass(%s)',
                    [self.query.importer.data_table_name]
                )
                self.assertIsNone(cursor.fetchone()[0])

    def test_filter_injection(self):
        """Test filters that try to inject the SQL."""
        user = f'public.{User._meta.db_table}'
        for input_filter in [
            # Change other table
            f"1=1); UPDATE {user} SET password='hacked'; --",
            f"ucode = 'A'); UPDATE {user} SET password='hacked'; --",
            # Read other table
            f"ucode = 'A') UNION SELECT 1, password, 1 FROM {user} --",
            f"ucode = (SELECT password FROM {user} LIMIT 1)",
            f"EXISTS (SELECT 1 FROM {user} WHERE password LIKE 's%')",
            # Functions
            "ucode = pg_read_file('/etc/passwd')",
            'pg_sleep(1) IS NULL',
            'population > pg_sleep(1)',
            # Comments and others
            "ucode = 'A' --",
            "ucode = 'A' /* */",
            "ucode = 'A' OR 1=1",
            "ucode = E'\\' OR 1=1 --'",
            'ucode = $$A$$',
            "ucode = 'A'::text",
            # Unknown field and incomplete
            "password = 'A'",
            "ucode = 'A",
            'ucode =',
            '(ucode IS NULL',
            '(' * 5000,
        ]:
            self.assert_rejected(
                input_filter=input_filter, fields=self.fields[:2]
            )

    def test_value_injection(self):
        """Test values that look like SQL are just text."""
        user = f'public.{User._meta.db_table}'
        attack = f"x'); UPDATE {user} SET password='hacked'; --"
        escaped = attack.replace("'", "''")
        data = [
            {
                'ucode': attack, 'population': 1,
                'Area Name': 'back\\slash', 'day': None
            }
        ]
        self.assertEqual(
            self.run_query(data=data, input_filter=f"ucode = '{escaped}'"),
            {attack: 1}
        )
        self.assert_filter(f"ucode = '{escaped}'", '')
        self.assert_filter("ucode = '\\'' OR 1=1 --'", '')

    def test_other_inputs_injection(self):
        """Test aggregation, group and fields that try to inject the SQL."""
        user = f'public.{User._meta.db_table}'
        for aggregation in [
            f'MAX((SELECT password FROM {user} LIMIT 1))',
            'MAX(pg_sleep(1))',
            'MAX(population), pg_sleep(1',
            'PG_SLEEP(1)',
            'MAJORITY(password)',
        ]:
            self.assert_rejected(aggregation=aggregation)
        self.assert_rejected(group_field=f'ucode FROM {user}; --')
        self.assert_rejected(group_field='ucode,password')
        self.assert_rejected(
            fields=[
                {
                    'name': 'ucode',
                    'type': f'VARCHAR); DROP TABLE {user} CASCADE; --'
                }
            ]
        )

        # Name of field is escaped
        name = f'a VARCHAR); DROP TABLE {user} CASCADE; --'
        self.assertEqual(
            self.run_query(
                data=[{'ucode': 'A', name: 'x'}],
                fields=[
                    {'name': 'ucode', 'type': 'string'},
                    {'name': name, 'type': 'string'}
                ],
                aggregation='COUNT'
            ),
            {'A': 1}
        )
        with connections['temp'].cursor() as cursor:
            cursor.execute('SELECT to_regclass(%s)', [user])
            self.assertIsNotNone(cursor.fetchone()[0])
