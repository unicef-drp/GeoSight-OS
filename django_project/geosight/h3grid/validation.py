"""Validate H3 cell id inputs."""

import h3


class H3Error(h3.H3ValueError):
    """h3 package uses H3ValueError instead of H3Error."""


def normalize_cell(value) -> str:
    """Return the cleaned version of an H3 cell id.

    Strings only, strip spaces, lowercase.

    :param value: The H3 cell id to clean.
    :type value: str
    :return: The cell id without spaces, in lowercase.
    :rtype: str
    :raises H3Error: If the value is not a string, is empty or is not
        a valid H3 cell id.
    """
    if not isinstance(value, str):
        raise H3Error('H3 id not a string')

    cell = value.strip().lower()
    if not cell:
        raise H3Error('input is empty')
    if not h3.is_valid_cell(cell):
        raise H3Error('Invalid H3 id')
    return cell


def validate_column(values):
    """Validate the data rows of a column, counting every bad row.

    :param values: The values of the column, without the header.
    :type values: list
    :return: The valid cell ids, and one error for each bad row with its
        row number, value and message.
    :rtype: tuple
    """
    valid_ids = []
    errors = []
    for row, value in enumerate(values, start=2):
        """header does not count"""
        try:
            valid_ids.append(normalize_cell(value))
        except H3Error as error:
            errors.append({
                'row': row,
                'value': value,
                'message': str(error),
            })
    return valid_ids, errors


def resolutions_present(cells) -> list[int]:
    """Return the sorted distinct resolutions of cells.

    :param cells: H3 cell ids.
    :type cells: list
    :return: The resolutions that the cells have, sorted.
    :rtype: list[int]
    """
    return sorted({h3.get_resolution(normalize_cell(cell)) for cell in cells})
