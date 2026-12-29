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

import re
from decimal import Decimal

from psycopg2 import sql

TOKENS = re.compile(
    r"""\s*(?:
        (?P<interval>
            now\(\)\s*[+-]\s*interval\s*
            '\d+\s(?:years|months|days|hours|minutes|seconds)'
        )
        |(?P<string>'(?:[^']|'')*')
        |(?P<quoted>"[^"]+"|`[^`]+`)
        |(?P<number>-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?!\w))
        |(?P<operator><>|!=|>=|<=|=|<|>)
        |(?P<symbol>[(),])
        |(?P<word>[^\W\d]\w*)
    )""",
    re.VERBOSE | re.IGNORECASE
)
INTERVAL = re.compile(r"now\(\)\s*([+-])\s*interval\s*'(.+)'", re.IGNORECASE)


class SqlFilterError(Exception):
    """Error when the filter is not supported."""


def field_identifier(name, fields):
    """Return the field as escaped SQL identifier.

    The field needs to be one of the known fields.

    :param name: Field name, it can be quoted.
    :type name: str
    :param fields: List of the known field names.
    :type fields: list[str]
    :return: The escaped identifier.
    :rtype: psycopg2.sql.Identifier
    :raises SqlFilterError: If the field is unknown.
    """
    name = name.strip()
    if len(name) > 2 and name[0] == name[-1] and name[0] in '"`':
        name = name[1:-1]
    if name in fields:
        return sql.Identifier(name)

    # Unquoted name on postgres is case-insensitive
    matches = [field for field in fields if field.lower() == name.lower()]
    if len(matches) == 1:
        return sql.Identifier(matches[0])
    raise SqlFilterError(f'Field {name} does not exist.')


class SqlFilter:
    """Rebuild a filter that is written by user to be a safe SQL.

    Nothing of the text is copied to the query. Fields need to be the known
    ones, operators are from a fixed list and values are escaped.
    """

    def __init__(self, text, fields):  # noqa: DOC101,DOC103
        """Initialize the filter.

        :param text: The filter, e.g. ``population > 3 AND name = 'A'``.
        :type text: str
        :param fields: List of the known field names.
        :type fields: list[str]
        """
        self.fields = fields
        self.tokens = self._tokenize(text)
        self.position = 0

    @staticmethod
    def _tokenize(text):
        """Split the filter to tokens.

        :param text: The filter.
        :type text: str
        :return: List of token type and token text.
        :rtype: list[tuple[str, str]]
        :raises SqlFilterError: If there is unsupported text.
        """
        text = text.strip()
        tokens = []
        position = 0
        while position < len(text):
            match = TOKENS.match(text, position)
            if not match:
                raise SqlFilterError(
                    f'Filter is not supported near: {text[position:][:20]}'
                )
            tokens.append((match.lastgroup, match.group(match.lastgroup)))
            position = match.end()
        return tokens

    def _next(self):
        """Return the current token and move to the next one.

        :return: Token type and token text.
        :rtype: tuple[str, str]
        :raises SqlFilterError: If there is no more token.
        """
        if self.position >= len(self.tokens):
            raise SqlFilterError('Filter is not complete.')
        token = self.tokens[self.position]
        self.position += 1
        return token

    def _accept(self, *texts):  # noqa: DOC103
        """Move to the next token if the current one is one of the texts.

        :param texts: Keywords or symbols, in uppercase.
        :type texts: str
        :return: The matched text, None if it does not match.
        :rtype: str or None
        """
        if self.position < len(self.tokens):
            token_type, text = self.tokens[self.position]
            if token_type in ['word', 'symbol'] and text.upper() in texts:
                self.position += 1
                return text.upper()
        return None

    def _expect(self, *texts):  # noqa: DOC103
        """Move to the next token, it needs to be one of the texts.

        :param texts: Keywords or symbols, in uppercase.
        :type texts: str
        :raises SqlFilterError: If it does not match.
        """
        if not self._accept(*texts):
            raise SqlFilterError(f'Filter needs {" or ".join(texts)}.')

    def build(self):
        """Return the safe SQL of the filter.

        :return: The safe SQL.
        :rtype: psycopg2.sql.Composable
        :raises SqlFilterError: If the filter is not supported.
        """
        try:
            query = self._or()
        except RecursionError:
            raise SqlFilterError('Filter is too complex.')
        if self.position < len(self.tokens):
            text = self.tokens[self.position][1]
            raise SqlFilterError(f'Filter is not supported near: {text}')
        return query

    def _or(self):
        """Read expressions that are joined by OR.

        :return: The safe SQL.
        :rtype: psycopg2.sql.Composable
        """
        queries = [self._and()]
        while self._accept('OR'):
            queries.append(self._and())
        return sql.SQL(' OR ').join(queries)

    def _and(self):
        """Read expressions that are joined by AND.

        :return: The safe SQL.
        :rtype: psycopg2.sql.Composable
        """
        queries = [self._expression()]
        while self._accept('AND'):
            queries.append(self._expression())
        return sql.SQL(' AND ').join(queries)

    def _expression(self):
        """Read a group or a comparison.

        :return: The safe SQL.
        :rtype: psycopg2.sql.Composable
        """
        if self._accept('NOT'):
            return sql.SQL('NOT {}').format(self._expression())
        if self._accept('('):
            query = self._or()
            self._expect(')')
            return sql.SQL('({})').format(query)
        return self._comparison()

    def _comparison(self):
        """Read a comparison of a field.

        :return: The safe SQL.
        :rtype: psycopg2.sql.Composable
        :raises SqlFilterError: If the comparison is not supported.
        """
        token_type, text = self._next()
        if token_type not in ['word', 'quoted']:
            raise SqlFilterError(f'Filter needs a field, not {text}.')
        field = field_identifier(text, self.fields)

        if self._accept('IS'):
            is_not = self._accept('NOT')
            self._expect('NULL')
            return sql.SQL(
                '{} IS NOT NULL' if is_not else '{} IS NULL'
            ).format(field)

        prefix = sql.SQL('NOT ' if self._accept('NOT') else '')
        if self._accept('IN'):
            self._expect('(')
            values = [self._value()]
            while self._accept(','):
                values.append(self._value())
            self._expect(')')
            return sql.SQL('{} {}IN ({})').format(
                field, prefix, sql.SQL(', ').join(values)
            )
        if self._accept('LIKE'):
            return sql.SQL('{} {}LIKE {}').format(
                field, prefix, self._value()
            )
        if self._accept('ILIKE'):
            return sql.SQL('{} {}ILIKE {}').format(
                field, prefix, self._value()
            )
        if self._accept('BETWEEN'):
            start = self._value()
            self._expect('AND')
            return sql.SQL('{} {}BETWEEN {} AND {}').format(
                field, prefix, start, self._value()
            )

        # The operator is from the fixed list on TOKENS
        token_type, operator = self._next()
        if token_type != 'operator' or prefix.string:
            raise SqlFilterError(f'Operator {operator} is not supported.')
        return sql.SQL('{} {} {}').format(
            field, sql.SQL(operator), self._value()
        )

    def _value(self):
        """Read a value.

        :return: The escaped value, or a field.
        :rtype: psycopg2.sql.Composable
        :raises SqlFilterError: If the value is not supported.
        """
        token_type, text = self._next()
        if token_type == 'string':
            return sql.Literal(text[1:-1].replace("''", "'"))
        if token_type == 'number':
            return sql.Literal(Decimal(text))
        if token_type == 'interval':
            sign, interval = INTERVAL.match(text).groups()
            return sql.SQL(
                'now() + {}::interval' if sign == '+'
                else 'now() - {}::interval'
            ).format(sql.Literal(interval))
        if token_type == 'word' and text.upper() in ['TRUE', 'FALSE']:
            return sql.Literal(text.upper() == 'TRUE')
        if token_type in ['word', 'quoted']:
            try:
                return field_identifier(text, self.fields)
            except SqlFilterError:
                # The filter form uses " for text that contains '
                if token_type == 'quoted':
                    return sql.Literal(text[1:-1])
                raise
        raise SqlFilterError(f'Value {text} is not supported.')
