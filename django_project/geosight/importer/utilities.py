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

import math
from datetime import datetime

from pyexcel_xls import get_data as xls_get
from pyexcel_xlsx import get_data as xlsx_get

from geosight.importer.exception import ImporterError


def clean_value(value):
    """Clean value.

    :param value: The value to be cleaned.
    :type value: any
    :return: Stripped value, or None if it is empty.
    :rtype: any
    """
    try:
        value = value.strip()
    except AttributeError:
        pass
    if value is None or value == '':
        return None
    return value


def get_nested(data, keys: list):
    """Return the nested value of data by the list of keys.

    :param data: The data to look up.
    :type data: dict
    :param keys: The keys, from the outermost to the innermost.
    :type keys: list
    :return: The value.
    :rtype: any
    """
    for key in keys:
        data = data[key]
    return data


def get_data_from_record(
        key: str, record: dict, data_type=str, required=False
):
    """Return data from record.

    :param key: Column name, or dotted path of nested data.
    :type key: str
    :param record: The record to look up.
    :type record: dict
    :param data_type: Type of the data.
    :type data_type: type
    :param required: Raise an error if the key does not exist.
    :type required: bool
    :return: The value, or None if the key does not exist.
    :rtype: any
    :raises ImporterError: If the key is required and does not exist.
    """
    key = key.strip()

    values = []
    for keys in [[key], key.split('.')]:
        try:
            values.append(get_nested(record, keys))
        except (TypeError, KeyError):
            values.append(KeyError)

    if required:
        if values[0] == KeyError and values[1] == KeyError:
            raise ImporterError(f'{key} does not exist')

    for value in values:
        if value is not KeyError:
            return value
    return None


def json_from_excel(content, sheet_name):
    """Return json from excel.

    :param content: Path or file of the excel.
    :type content: any
    :param sheet_name: Name of the sheet.
    :type sheet_name: str
    :return: List of rows, keyed by the header.
    :rtype: list
    :raises ImporterError: If the content is not excel.
    """
    try:
        try:
            sheet = xlsx_get(content)
        except Exception:
            sheet = xls_get(content)
    except Exception:
        raise ImporterError('File is not excel.')

    records = sheet[sheet_name][0:]
    headers = sheet[sheet_name][0]

    data = []
    for record in records[1:]:
        if not record:
            continue
        row = {}
        for idx, header in enumerate(headers):
            try:
                row[header] = f'{record[idx]}'
            except (ValueError, IndexError):
                pass
        if row:
            data.append(row)

    return data


def date_from_timestamp(value) -> datetime:
    """Return datetime from timestamp.

    :param value: Timestamp in seconds or milliseconds.
    :type value: any
    :return: The datetime, or None if it is not a timestamp.
    :rtype: datetime
    """
    try:
        digits = int(math.log10(value))
        if digits == 12:
            value = value / 1000
        elif digits != 9:
            return None
        return datetime.fromtimestamp(value)
    except TypeError:
        return value
