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
from abc import ABC
from datetime import datetime, date
from typing import List

from django.db import connections
from psycopg2 import sql

from geosight.importer.attribute import ImporterAttribute
from geosight.importer.sql_filter import (
    SqlFilter, SqlFilterError, field_identifier
)
from geosight.importer.utilities import date_from_timestamp

# Type of field to type of column
COLUMN_TYPES = {
    'string': 'VARCHAR',
    'varchar': 'VARCHAR',
    'number': 'DOUBLE PRECISION',
    'double precision': 'DOUBLE PRECISION',
    'int': 'INTEGER',
    'integer': 'INTEGER',
    'date': 'DATE',
}


class QueryError(Exception):
    """Error class for Query."""

    def __init__(self, message):  # noqa: DOC101,DOC103
        """Initialize the error.

        :param message: The message of error.
        :type message: str or Exception
        """
        self.message = message
        super().__init__(self.message)


class Aggregations(object):
    """Aggregation query."""

    COUNT = 'COUNT'
    SUM = 'SUM'
    MIN = 'MIN'
    MAX = 'MAX'
    AVG = 'AVG'
    MAJORITY = 'MAJORITY'
    MINORITY = 'MINORITY'


class QueryDataImporter(ABC):
    """Import data from api."""

    importer = None
    attributes = {}
    mapping = {}

    @staticmethod
    def attributes_definition(  # noqa: DOC103
            **kwargs
    ) -> List[ImporterAttribute]:
        """Return attributes of the importer.

        :param kwargs: Additional arguments.
        :type kwargs: dict
        :return: List of attributes.
        :rtype: List[ImporterAttribute]
        """
        from geosight.importer.attribute import ImporterAttributeInputType
        return [
            ImporterAttribute(
                name='filter',
                input_type=ImporterAttributeInputType.TEXT,
                required=False
            ),
            ImporterAttribute(
                name='aggregation',
                input_type=ImporterAttributeInputType.TEXT
            )
        ]

    @property
    def table(self):
        """Return the escaped name of the temporary table.

        :return: The escaped table name.
        :rtype: psycopg2.sql.Identifier
        """
        return sql.Identifier(*self.importer.data_table_name.split('.'))

    def execute(self, query, params=None):
        """Execute a composed query.

        :param query: The query.
        :type query: psycopg2.sql.Composable
        :param params: Values of the query.
        :type params: list or None
        """
        self.cursor.execute(
            query.as_string(self.cursor.connection), params
        )

    def delete_tables(self):
        """Delete all tables from database."""
        self.execute(sql.SQL('DROP TABLE IF EXISTS {}').format(self.table))

    def insert_features(self, data: list, fields: list):
        """Insert features to the temporary table.

        :param data: The data that will be inserted.
        :type data: list
        :param fields: List of fields definition.
        :type fields: list
        :raises QueryError: If the type of field is unknown.
        """
        # -------------------------------------------------
        # Create table
        fields = copy.deepcopy(fields)
        fields += [
            {
                'name': '_row_',
                'type': 'INT'
            }
        ]
        columns = []
        for field in fields:
            try:
                column_type = COLUMN_TYPES[field['type'].lower()]
            except KeyError:
                raise QueryError(
                    f'Type of field {field["name"]} is not recognized.'
                )
            columns.append(
                sql.SQL('{} {}').format(
                    sql.Identifier(field['name']), sql.SQL(column_type)
                )
            )
        self.execute(
            sql.SQL('CREATE TABLE {} ({})').format(
                self.table, sql.SQL(', ').join(columns)
            )
        )
        # -------------------------------------------------
        insert_query = sql.SQL('INSERT INTO {} VALUES ({})').format(
            self.table,
            sql.SQL(', ').join([sql.Placeholder()] * len(fields))
        )
        for idx, row in enumerate(data):
            properties = row
            properties['_row_'] = idx
            values = []
            for field in fields:
                value = properties[field['name']]
                if value == 'NULL':
                    value = None
                if value is not None and field['type'].lower() == 'date':
                    if isinstance(value, datetime):
                        value = value.strftime("%Y-%m-%d")
                    elif not isinstance(value, str):
                        value = date_from_timestamp(value).strftime("%Y-%m-%d")
                values.append(value)
            self.execute(insert_query, values)

    def querying_data(
            self, data: List, fields: List, group_field: str,
            aggregation: str, input_filter: str = None
    ) -> List:
        """Doing query data.

        :param data: The data that will query-ed.
        :type data: List
        :param fields: List of fields definition.
        :type fields: List
        :param group_field:
            Field name that will be grouped, separated by comma.
        :type group_field: str
        :param aggregation: Aggregation, e.g. ``MAX(population)``.
        :type aggregation: str
        :param input_filter: Filter of the data, e.g. ``population > 3``.
        :type input_filter: str
        :return: List of aggregated records.
        :rtype: List
        :raises QueryError:
            If the aggregation, the filter or the fields are not correct.
        """
        if not aggregation:
            raise QueryError('Aggregation is error')

        # Everything from the user is checked and escaped before it is used
        field_names = [field['name'] for field in fields]
        try:
            where = sql.SQL('')
            if input_filter and input_filter.strip():
                where = sql.SQL('WHERE {}').format(
                    SqlFilter(input_filter, field_names).build()
                )
            group = sql.SQL(', ').join([
                field_identifier(name, field_names)
                for name in group_field.split(',')
            ])
        except SqlFilterError as e:
            raise QueryError(e)

        # Aggregation
        aggregation_method = aggregation.split('(')[0]
        try:
            aggregation_field = aggregation.split('(')[1].replace(')', '')
        except IndexError:
            aggregation_field = None
        aggregation_query = None
        if aggregation_method:
            aggregation_method = aggregation_method.upper()
            if aggregation_method == Aggregations.COUNT:
                aggregation_query = sql.SQL('COUNT(_row_)')
            elif aggregation_method in [
                Aggregations.SUM, Aggregations.MIN,
                Aggregations.MAX, Aggregations.AVG,
                Aggregations.MAJORITY, Aggregations.MINORITY,
            ]:
                if not aggregation_field:
                    raise QueryError(
                        f'Aggregation {aggregation_method} needs field.'
                    )
                try:
                    aggregation_field = field_identifier(
                        aggregation_field, field_names
                    )
                except SqlFilterError as e:
                    raise QueryError(e)
                aggregation_query = sql.SQL('{}({})').format(
                    sql.SQL(aggregation_method), aggregation_field
                )
            else:
                raise QueryError(
                    f'Aggregation {aggregation_method} is not recognized.'
                )
        if not aggregation_query:
            raise QueryError('Aggregation is required.')

        # We do query
        try:
            with connections['temp'].cursor() as cursor:
                self.cursor = cursor
                self.delete_tables()

                # Insert features to database
                self.insert_features(
                    data=data,
                    fields=fields
                )
                # We do query
                query = sql.SQL(
                    'SELECT {aggregation} as value, {group}, '
                    'COUNT(_row_) as _count_ '
                    'FROM {table} data {where} '
                    'GROUP BY {group} '
                    'ORDER BY {group}'
                ).format(
                    aggregation=aggregation_query, group=group,
                    table=self.table, where=where
                )

                # This is query if majority and minority
                if aggregation_method in [
                    Aggregations.MAJORITY, Aggregations.MINORITY
                ]:
                    order = "ASC" \
                        if aggregation_method == Aggregations.MAJORITY \
                        else "DESC"
                    query = sql.SQL(
                        'SELECT {field}, {group}, '
                        'COUNT({field}) as count, '
                        'COUNT(_row_) as _count_ '
                        'FROM {table} data {where} '
                        'GROUP BY {field}, {group} '
                        'ORDER BY count {order}, {field} ASC'
                    ).format(
                        field=aggregation_field, group=group,
                        table=self.table, where=where, order=sql.SQL(order)
                    )
                self.execute(query)
                rows = self.cursor.fetchall()
                self.delete_tables()

                # Return record with unique data
                data_found = {}
                for row in rows:
                    record = {}
                    try:
                        record['value'] = float(row[0])
                    except Exception:
                        record['value'] = row[0]

                    identifier = ''
                    for idx, field in enumerate(group_field.split(',')):
                        record[field] = row[idx + 1]
                        if isinstance(record[field], date):
                            record[field] = record[field].isoformat()
                        identifier += f'{record[field]}'

                    if identifier not in data_found:
                        data_found[identifier] = {
                            'count': 0,
                            'record': None
                        }

                    data_found[identifier]['count'] += row[len(row) - 1]
                    data_found[identifier]['record'] = record

                records = []
                for identifier, value in data_found.items():
                    if value['record']:
                        record = value['record']
                        count = value['count']
                        if count > 1:
                            record['description'] = (
                                f'{aggregation_method} of {count} records'
                            )
                        records.append(record)
                return records
        except Exception as e:
            with connections['temp'].cursor() as cursor:
                self.cursor = cursor
                self.delete_tables()
            raise QueryError(e)
