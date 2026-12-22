# coding=utf-8
"""
GeoSight is UNICEF's geospatial web-based business intelligence platform.

Contact : geosight-no-reply@unicef.org

.. note:: This program is free software; you can redistribute it and/or modify
    it under the terms of the GNU Affero General Public License as published by
    the Free Software Foundation; either version 3 of the License, or
    (at your option) any later version.

"""
__author__ = 'adiress@college.harvard.edu'
__date__ = '24/10/2026'
__copyright__ = ('Copyright 2023, Unicef')

import os
from datetime import date

from django.core.files import File
from django.core.files.uploadedfile import SimpleUploadedFile

from core.settings.utils import ABS_PATH
from geosight.data.models.indicator import IndicatorValue
from geosight.h3grid.models import H3ReferenceLayer
from geosight.importer.importers.base.indicator_value import (
    AdminLevelType, IndicatorDataType, ImporterTimeDataType
)
from geosight.importer.importers.excel.indicator_value_long_format import (
    IndicatorValueExcelLongFormat
)
from geosight.importer.importers.excel.indicator_value_wide_format import (
    IndicatorValueExcelWideFormat
)
from geosight.importer.importers.excel.related_table_wide_format import (
    RelatedTableExcelWideFormat
)
from geosight.importer.importers.sharepoint.excel.indicator_value_long_format \
    import IndicatorValueSharepointExcelLongFormat
from geosight.importer.models import Importer, ImportType, InputFormat
from geosight.importer.models.log import LogStatus
from geosight.importer.tests.importers._base import (
    BaseIndicatorValueImporterTest
)

# H3 cells used in the test spreadsheets
CELL_RES7_A = '877a6e42cffffff'
CELL_RES7_B = '877a6e552ffffff'
CELL_RES7_C = '877a6e421ffffff'
CELL_RES6 = '867a6e42fffffff'

# The same rows as h3_long.xlsx: 3 valid cells and a bad one on row 4
H3_LONG_CSV = (
    'h3_id,value\n'
    f'{CELL_RES7_A},1\n'
    f'{CELL_RES7_B},2\n'
    'not-an-h3-id,3\n'
    f'{CELL_RES6},4\n'
).encode('utf-8')


def data_file(name):
    """Return the path of a test spreadsheet."""
    return ABS_PATH('geosight', 'h3grid', 'tests', 'data', name)


class H3ImportTest(BaseIndicatorValueImporterTest):
    """Import H3 cell IDs through the Excel Long importer."""

    def setUp(self):
        """Create an H3 reference layer and an importer that uses it."""
        super().setUp()
        self.h3_layer = H3ReferenceLayer.objects.create(
            identifier='h3-import-test', name='H3 import test'
        )
        self.importer = Importer.objects.create(
            import_type=ImportType.INDICATOR_VALUE,
            input_format=InputFormat.EXCEL_LONG,
            reference_layer=self.h3_layer
        )
        self.attributes = {
            'sheet_name': 'Sheet 1',
            'row_number_for_header': 1,
            'key_administration_code': 'h3_id',
            'indicator_data_type': IndicatorDataType.BY_VALUE,
            'indicator_data_value': self.indicator_2.id,
            'admin_level_type': AdminLevelType.BY_VALUE,
            'admin_level_value': 1,
            'key_value': 'value',
            'date_time_data_type': ImporterTimeDataType.BY_VALUE,
            'date_time_data_value': '2010-01-01'
        }

    def run_import(self, filename, attributes=None):
        """Run the importer with a test spreadsheet and return its log."""
        with open(data_file(filename), 'rb') as _file:
            self.importer.save_attributes(
                {**self.attributes, **(attributes or {})},
                {'file': File(_file, name=os.path.basename(_file.name))}
            )
        self.importer.run()
        return self.importer.importerlog_set.all().last()

    def test_valid_rows_saved_and_bad_row_reported(self):
        """3 valid rows are stored and the bad row's number is reported."""
        log = self.run_import('h3_long.xlsx')

        values = IndicatorValue.objects.filter(indicator=self.indicator_2)
        self.assertEqual(values.count(), 3)
        self.assertEqual(
            dict(values.values_list('geom_id', 'admin_level')),
            {CELL_RES7_A: 7, CELL_RES7_B: 7, CELL_RES6: 6}
        )

        # The bad row (row 4) is in the error summary
        self.assertEqual(log.status, LogStatus.SUCCESS)
        self.assertIn('Row 4', log.note)

    def test_reimport_creates_no_duplicates(self):
        """Importing the same file twice keeps one value per cell."""
        self.run_import('h3_long.xlsx')
        self.run_import('h3_long.xlsx')
        self.assertEqual(
            IndicatorValue.objects.filter(
                indicator=self.indicator_2
            ).count(),
            3
        )

    def test_multi_indicator_shortcode_column(self):
        """Each row is stored under the indicator from its shortcode."""
        self.run_import(
            'h3_long_multi_indicator.xlsx', {
                'indicator_data_type': IndicatorDataType.DATA_DRIVEN,
                'indicator_data_field': 'indicator_shortcode',
                'indicator_data_value': None
            }
        )
        self.assertEqual(
            set(
                IndicatorValue.objects.filter(
                    indicator=self.indicator_1
                ).values_list('geom_id', flat=True)
            ),
            {CELL_RES7_A, CELL_RES7_C}
        )
        self.assertEqual(
            set(
                IndicatorValue.objects.filter(
                    indicator=self.indicator_2
                ).values_list('geom_id', flat=True)
            ),
            {CELL_RES7_A, CELL_RES6}
        )

    # ------------------------------------------------------------------
    # CSV files
    # ------------------------------------------------------------------
    def run_csv_import(self, content, attributes=None, name='h3_long.csv'):
        """Run the importer with the content of a CSV file.

        No sheet_name is given, because a CSV file has no sheets.

        :param content: Content of the CSV file.
        :type content: bytes
        :param attributes: Attributes that replace the default ones.
        :type attributes: dict
        :param name: Name of the uploaded file.
        :type name: str
        :return: The log of the import.
        :rtype: ImporterLog
        """
        csv_attributes = {**self.attributes, **(attributes or {})}
        csv_attributes.pop('sheet_name')
        self.importer.save_attributes(
            csv_attributes, {'file': SimpleUploadedFile(name, content)}
        )
        self.importer.run()
        return self.importer.importerlog_set.all().last()

    def test_csv_valid_rows_saved_and_bad_row_reported(self):
        """A CSV file imports the same way as the Excel file."""
        log = self.run_csv_import(H3_LONG_CSV)

        # CSV cells are text: the values are saved as numbers
        values = IndicatorValue.objects.filter(indicator=self.indicator_2)
        self.assertEqual(
            dict(values.values_list('geom_id', 'value')),
            {CELL_RES7_A: 1, CELL_RES7_B: 2, CELL_RES6: 4}
        )
        self.assertEqual(
            dict(values.values_list('geom_id', 'admin_level')),
            {CELL_RES7_A: 7, CELL_RES7_B: 7, CELL_RES6: 6}
        )

        # The bad row (row 4) is in the error summary
        self.assertEqual(log.status, LogStatus.SUCCESS)
        self.assertIn('Row 4', log.note)

    def test_csv_saved_by_excel(self):
        """A "CSV UTF-8" file from Excel is read.

        Excel starts the file with a byte order mark and ends the lines
        with CRLF. The mark must not become part of the first header.
        """
        content = b'\xef\xbb\xbf' + H3_LONG_CSV.replace(b'\n', b'\r\n')
        self.run_csv_import(content)
        self.assertEqual(
            set(
                IndicatorValue.objects.filter(
                    indicator=self.indicator_2
                ).values_list('geom_id', flat=True)
            ),
            {CELL_RES7_A, CELL_RES7_B, CELL_RES6}
        )

    def test_csv_reimport_creates_no_duplicates(self):
        """Importing the same CSV twice keeps one value per cell."""
        self.run_csv_import(H3_LONG_CSV)
        self.run_csv_import(H3_LONG_CSV)
        self.assertEqual(
            IndicatorValue.objects.filter(
                indicator=self.indicator_2
            ).count(),
            3
        )

    def test_csv_indicator_and_date_columns(self):
        """The indicator and the date of each row come from its columns.

        This is the layout of somalia_format_sample.csv. The header is on
        row 2 and one value has a comma, so it is quoted.
        """
        content = (
            'Somalia sample\n'
            'H3ID,indicator,value,date,note\n'
            f'{CELL_RES7_A},IND1,1,2020-01-01,"one, quoted"\n'
            f'{CELL_RES7_A},IND2,2.5,2020-01-01,\n'
            f'{CELL_RES7_C},IND1,3,2021-06-30,\n'
        ).encode('utf-8')
        log = self.run_csv_import(
            content, {
                'row_number_for_header': 2,
                'key_administration_code': 'H3ID',
                'indicator_data_type': IndicatorDataType.DATA_DRIVEN,
                'indicator_data_field': 'indicator',
                'indicator_data_value': None,
                'date_time_data_type': ImporterTimeDataType.DATA_DRIVEN,
                'date_time_data_field': 'date',
                'date_time_data_format': '%Y-%m-%d',
                'date_time_data_value': None
            }
        )
        self.assertEqual(log.status, LogStatus.SUCCESS)
        self.assertEqual(
            set(
                IndicatorValue.objects.filter(
                    indicator=self.indicator_1
                ).values_list('geom_id', 'date', 'value')
            ),
            {
                (CELL_RES7_A, date(2020, 1, 1), 1),
                (CELL_RES7_C, date(2021, 6, 30), 3)
            }
        )
        self.assertEqual(
            set(
                IndicatorValue.objects.filter(
                    indicator=self.indicator_2
                ).values_list('geom_id', 'date', 'value')
            ),
            {(CELL_RES7_A, date(2020, 1, 1), 2.5)}
        )

    def test_csv_not_utf8_is_rejected(self):
        """A CSV file in another encoding fails and says what to do."""
        content = (
            'h3_id,value,name\n'
            f'{CELL_RES7_A},1,Garoow\u00e9\n'
        ).encode('cp1252')
        log = self.run_csv_import(content)
        self.assertEqual(log.status, LogStatus.FAILED)
        self.assertIn('UTF-8', log.note)
        self.assertFalse(
            IndicatorValue.objects.filter(indicator=self.indicator_2).exists()
        )

    def test_csv_with_semicolons_is_rejected(self):
        """A semicolon-separated file fails instead of importing nothing."""
        log = self.run_csv_import(H3_LONG_CSV.replace(b',', b';'))
        self.assertEqual(log.status, LogStatus.FAILED)
        self.assertIn('not comma-separated', log.note)
        self.assertFalse(
            IndicatorValue.objects.filter(indicator=self.indicator_2).exists()
        )

    def test_csv_extension_in_capitals(self):
        """The extension is matched in any case."""
        self.run_csv_import(H3_LONG_CSV, name='H3_LONG.CSV')
        self.assertEqual(
            IndicatorValue.objects.filter(
                indicator=self.indicator_2
            ).count(),
            3
        )

    def test_csv_empty_file_is_rejected(self):
        """An empty CSV file fails with a message instead of a traceback."""
        log = self.run_csv_import(b'')
        self.assertEqual(log.status, LogStatus.FAILED)
        self.assertEqual(log.note, 'The file has no header at row 1.')

    def test_excel_still_needs_sheet_name(self):
        """sheet_name is optional for CSV only: Excel fails without it."""
        log = self.run_import('h3_long.xlsx', {'sheet_name': None})
        self.assertEqual(log.status, LogStatus.FAILED)
        self.assertIn('sheet_name is required', log.note)
        self.assertFalse(
            IndicatorValue.objects.filter(indicator=self.indicator_2).exists()
        )

    def test_csv_is_for_excel_long_format_only(self):
        """Only the Excel Long importer reads CSV files."""
        self.assertTrue(IndicatorValueExcelLongFormat.supports_csv)
        self.assertFalse(IndicatorValueExcelWideFormat.supports_csv)
        self.assertFalse(RelatedTableExcelWideFormat.supports_csv)
        self.assertFalse(IndicatorValueSharepointExcelLongFormat.supports_csv)
