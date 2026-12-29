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

from abc import ABC
from typing import List

import requests

from geosight.importer.attribute import ImporterAttribute
from geosight.importer.exception import ImporterError
from geosight.importer.utilities import get_data_from_record, get_nested


class BaseAPIImporter(ABC):
    """Import data from api."""

    attributes = {}
    mapping = {}

    @staticmethod
    def attributes_definition(  # noqa: DOC103
            **kwargs
    ) -> List[ImporterAttribute]:
        """Return attributes of the importer.

        :param kwargs: Optional keyword arguments.
        :type kwargs: dict
        :return: List of importer attribute definitions.
        :rtype: list[ImporterAttribute]
        """
        from geosight.importer.attribute import ImporterAttributeInputType
        return [
            ImporterAttribute(
                name='api_url',
                input_type=ImporterAttributeInputType.TEXT
            ),
            ImporterAttribute(
                name='key_feature_list',
                input_type=ImporterAttributeInputType.TEXT,
                required=False
            )
        ]

    def get_json_value(self, json, key) -> List:
        """Return value of json by the dotted key.

        :param json: The json to look up.
        :type json: dict
        :param key: Dotted path of the value.
        :type key: str
        :return: The value.
        :rtype: list
        """
        return get_nested(json, key.split('.'))

    def get_records(self) -> List:
        """Get records form upload session.

        Returning records and headers

        :return: List of records.
        :rtype: list
        :raises ImporterError:
            If a required attribute is missing or the request failed.
        """
        api_url = self.attributes.get('api_url', None)
        key_feature_list = self.attributes.get('key_feature_list', None)
        if not api_url:
            raise ImporterError('api_url is required')
        if not key_feature_list:
            raise ImporterError('key_feature_list is required')

        self._update('Fetching data.')
        try:
            response = requests.get(api_url)
            response.raise_for_status()
            json = response.json()
            try:
                records = self.get_json_value(json, key_feature_list)
                for record in records:
                    for key, value in self.mapping.items():
                        try:
                            record[value] = get_data_from_record(key, record)
                        except KeyError:
                            pass
                self._update('Format data.')
                return records

            except KeyError as e:
                raise ImporterError(f'{e}.')
        except (
                requests.exceptions.RequestException,
                requests.exceptions.HTTPError) as e:
            raise ImporterError(f'{e}')
