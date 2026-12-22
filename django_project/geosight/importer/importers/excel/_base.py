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

import csv
import io
from abc import ABC
from typing import List

from pyexcel_xls import get_data as xls_get
from pyexcel_xlsx import get_data as xlsx_get

from geosight.importer.attribute import ImporterAttribute
from geosight.importer.exception import ImporterError
from geosight.importer.utilities import clean_value


class BaseExcelFormatImporter(ABC):
    """Import data from excel format."""

    attributes = {}
    mapping = {}

    # Importers that also accept a .csv upload set this to True.
    supports_csv = False

    @staticmethod
    def attributes_definition(  # noqa: DOC103
            sheet_required=True, **kwargs
    ) -> List[ImporterAttribute]:
        """Return attributes of the importer.

        :param sheet_required:
            Whether sheet_name must be given when the importer is saved.
            Importers that accept CSV pass False, because a CSV file has no
            sheets; get_excel_rows still asks for it when the file is Excel.
        :type sheet_required: bool
        :param kwargs: Not used by this importer.
        :type kwargs: dict
        :return: The file, sheet and header row attributes.
        :rtype: List[ImporterAttribute]
        """
        from geosight.importer.attribute import ImporterAttributeInputType
        return [
            ImporterAttribute(
                name='file',
                input_type=ImporterAttributeInputType.FILE
            ),
            ImporterAttribute(
                name='sheet_name',
                input_type=ImporterAttributeInputType.TEXT,
                required=sheet_required
            ),
            ImporterAttribute(
                name='row_number_for_header',
                input_type=ImporterAttributeInputType.NUMBER
            )
        ]

    def file_content(self):  # noqa: DOC503
        """Return file content of excel.

        It can be from file or stream

        :return: The uploaded file, at its start.
        :rtype: File
        :raises ImporterError: If no file is uploaded.
        """
        try:
            _file = self.attributes['file']
            if _file:
                _file.seek(0)
            else:
                raise KeyError
        except KeyError:
            raise ImporterError('File does not exist')

        return _file

    def is_csv(self, content) -> bool:
        """Return True if the upload should be read as CSV.

        The file extension decides, so the form and the importer always
        agree on how a file is read.

        :param content: The uploaded file.
        :type content: File
        :return: Whether this importer accepts CSV and the file is a .csv.
        :rtype: bool
        """
        name = getattr(content, 'name', None) or ''
        return self.supports_csv and str(name).lower().endswith('.csv')

    def get_csv_rows(self, content) -> List:
        """Return the rows of a comma-separated CSV file.

        Every cell is returned as text: nothing is guessed about numbers
        or dates, so an H3 ID or a code with leading zeros stays as it is.

        :param content: The uploaded file.
        :type content: File
        :return: One list of cell values for each line of the file.
        :rtype: List
        :raises ImporterError: If the file is not UTF-8 or not valid CSV.
        """
        raw = content.read()
        if isinstance(raw, str):
            raw = raw.encode('utf-8')
        try:
            # utf-8-sig also removes the byte order mark that Excel writes
            # in front of the first header of a "CSV UTF-8" file.
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            raise ImporterError(
                'CSV file is not UTF-8. Save it as "CSV UTF-8" and try again.'
            )
        try:
            # newline='' lets the csv module handle line breaks itself,
            # including the ones inside quoted cells.
            return list(
                csv.reader(io.StringIO(text, newline=''), strict=True)
            )
        except csv.Error as e:
            raise ImporterError(f'CSV file can not be read: {e}.')

    def get_excel_rows(self, content) -> List:
        """Return the rows of the selected sheet of an Excel file.

        :param content: The uploaded file.
        :type content: File
        :return: One list of cell values for each row of the sheet.
        :rtype: List
        :raises ImporterError:
            If the file is not Excel or the sheet does not exist.
        """
        try:
            try:
                sheet = xlsx_get(content)
            except Exception:
                sheet = xls_get(content)
        except Exception:
            raise ImporterError('File is not excel.')

        sheet_name = self.attributes.get('sheet_name', None)
        if not sheet_name:
            raise ImporterError('sheet_name is required for an excel file.')

        if not sheet:
            return []
        try:
            return sheet[sheet_name]
        except KeyError:
            raise ImporterError(
                f'Sheet name : {sheet_name} does not exist.'
            )

    def get_records(self) -> List:
        """Get records form upload session.

        The rows come from a CSV file or from a sheet of an Excel file.
        The row at row_number_for_header gives the keys of each record.

        :return: One dictionary for each row after the header.
        :rtype: List
        :raises ImporterError:
            If the file can not be read or it has no header row.
        """
        content = self.file_content()
        is_csv = self.is_csv(content)
        if is_csv:
            records = self.get_csv_rows(content)
        else:
            records = self.get_excel_rows(content)

        # format data
        try:
            column_header = int(self.attributes['row_number_for_header'])
        except ValueError:
            raise ImporterError('row_number_for_header is not an integer')
        if column_header < 1:
            raise ImporterError('row_number_for_header should be 1 or more')
        if len(records) < column_header:
            raise ImporterError(
                f'The file has no header at row {column_header}.'
            )

        records = records[column_header - 1:]
        headers = records[0]

        # A file that is separated by semicolons or tabs is read as one
        # column. Stop here, or every row would be imported as an error.
        if is_csv and len(headers) == 1 and (
                ';' in headers[0] or '\t' in headers[0]
        ):
            raise ImporterError(
                'CSV file is not comma-separated. '
                'Save it with commas between the columns and try again.'
            )

        data = []
        for record in records[1:]:
            row = {}
            for idx, header in enumerate(headers):
                try:
                    row[header.strip()] = clean_value(record[idx])
                except IndexError:
                    if row.keys():
                        row[header.strip()] = None
                except ValueError:
                    pass
            for key, value in self.mapping.items():
                try:
                    row[value] = clean_value(row[key.strip()])
                except KeyError:
                    row[value] = None
            data.append(row)
        return data
