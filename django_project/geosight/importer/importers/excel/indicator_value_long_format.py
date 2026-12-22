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

from typing import List

from geosight.importer.attribute import ImporterAttribute
from geosight.importer.importers.base import IndicatorValueLongFormat
from ._base import BaseExcelFormatImporter


class IndicatorValueExcelLongFormat(
    BaseExcelFormatImporter, IndicatorValueLongFormat
):
    """Import data from excel in long format for indicator value."""

    description = "Import Related Table data from excel in long format."

    # A .csv upload is read the same way as a sheet of an Excel file.
    supports_csv = True

    @staticmethod
    def attributes_definition(  # noqa: DOC103
            **kwargs
    ) -> List[ImporterAttribute]:
        """Return attributes of the importer.

        sheet_name is optional here, because a CSV file has no sheets.

        :param kwargs: Passed on to the attribute definitions.
        :type kwargs: dict
        :return: The file attributes and the long format attributes.
        :rtype: List[ImporterAttribute]
        """
        return BaseExcelFormatImporter.attributes_definition(
            **{**kwargs, 'sheet_required': False}
        ) + IndicatorValueLongFormat.attributes_definition(**kwargs)
