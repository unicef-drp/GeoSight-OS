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
__date__ = '05/03/2025'
__copyright__ = ('Copyright 2025, Unicef')

from rest_framework.exceptions import PermissionDenied, ValidationError
from django.db.models import (
    F, OuterRef, Subquery, Sum, Min, Max, Avg, Count
)
from django.db.models.functions import (
    Coalesce, ExtractDay, ExtractMonth, ExtractYear, TruncDay, TruncMonth,
    TruncYear
)
from django.http import HttpResponseBadRequest
from drf_yasg.utils import swagger_auto_schema
from rest_framework.decorators import action
from rest_framework.response import Response

from geosight.data.models import Indicator

# ``frequency`` of the statistic action: the date truncated to a period.
STATISTIC_FREQUENCIES = {
    'daily': TruncDay,
    'monthly': TruncMonth,
    'yearly': TruncYear,
}


class IndicatorValueApiUtilities:
    """Indicator value api utilities."""

    # Fields that can be used in ``group_by`` of the statistic action.
    statistic_group_by_fields = {
        'indicator_id', 'indicator_shortcode', 'indicator_name',
        'geom_id', 'date', 'value_str',
        'entity_id', 'entity_name', 'admin_level', 'concept_uuid',
        'country_id', 'country_name', 'country_geom_id',
        'country_concept_uuid',
    }

    def _validate_group_by(self, group_fields, extra_fields=None):
        """
        Validate fields of ``group_by`` against the allowed fields.

        :param group_fields: Fields requested in ``group_by``.
        :type group_fields: list[str]
        :param extra_fields:
            Fields annotated for this request only (e.g. ``period``).
        :type extra_fields: set[str]
        :raises ValidationError: If any field is not allowed.
        """
        allowed_fields = self.statistic_group_by_fields | (
            extra_fields or set()
        )
        invalid_fields = [
            field for field in group_fields
            if field not in allowed_fields
        ]
        if invalid_fields:
            raise ValidationError(
                f'Invalid group_by fields: {", ".join(invalid_fields)}. '
                f'Allowed: '
                f'{", ".join(sorted(allowed_fields))}'
            )

    def check_indicators_permissions(self):
        """Return indicators by parameters.

        :raises PermissionDenied:
            If the user does not have permission to access any of the requested
            indicators.

        :return: A queryset of ``IndicatorValue`` objects filtered by user
                 permissions and optional request parameters.
        :rtype: django.db.models.QuerySet
        """
        indicators_id = []
        indicators_id__in = self.request.GET.get('indicator_id__in', None)
        if indicators_id__in:
            indicators_id = indicators_id__in.split(',')
        indicator_id = self.request.GET.get('indicator_id', None)
        if indicator_id:
            try:
                indicators_id.append(int(indicator_id))
            except ValueError:
                pass
        if indicators_id:
            indicators = Indicator.permissions.read_data(
                self.request.user
            ).filter(
                id__in=indicators_id
            )
        else:
            indicators = Indicator.permissions.read_data(self.request.user)
        if not indicators:
            raise PermissionDenied(
                "You do not have permission "
                "to access any of the requested indicators."
            )
        return indicators

    def _set_request(self):  # noqa DOC110, DOC103
        """
        Set request query parameters from POST data.

        Copies data from the POST body (`self.request.data`) into
        the GET query parameters (`self.request.GET`), allowing
        uniform access to parameters regardless of HTTP method.

        :return: None
        """
        self.request.GET = self.request.GET.copy()
        data = self.request.data.copy()
        for key, value in data.items():
            self.request.GET[key] = value

    def get_queryset(self):
        """
        Return the base queryset for this view.

        This method must be overridden in subclasses to provide the set of
        objects that the view will operate on. By default, it raises
        :class:`NotImplementedError` to enforce explicit definition.

        :raises NotImplementedError:
            If the method is not overridden in a subclass.
        """
        raise NotImplementedError()

    @swagger_auto_schema(auto_schema=None)
    @action(detail=False, methods=['get'])
    def ids(self, request):
        """
        Retrieve the list of record IDs.

        This endpoint returns the primary key (``id``) values of all objects
        in the queryset.

        :param request: The HTTP request object.
        :type request: rest_framework.request.Request

        :return: A list of integer IDs.
        :rtype: rest_framework.response.Response

        :status 200: Successfully returns the list of IDs.
        """
        return Response(
            self.get_queryset().values_list('id', flat=True)
        )

    @swagger_auto_schema(auto_schema=None)
    @action(detail=False, methods=['get'])
    def values_string(self, request):
        """
        Retrieve the distinct list of string values.

        This endpoint returns a sorted list of unique ``value_str`` entries
        from the queryset where ``value_str`` is not null.

        :param request: The HTTP request object.
        :type request: rest_framework.request.Request

        :return: A list of distinct string values.
        :rtype: rest_framework.response.Response

        :status 200: Successfully returns the list of string values.
        """
        return Response(
            self.get_queryset().filter(value_str__isnull=False).values_list(
                'value_str', flat=True
            ).distinct().order_by('value_str')
        )

    @swagger_auto_schema(auto_schema=None)
    @action(detail=False, methods=['get'])
    def values(self, request):
        """
        Retrieve raw values of data with optional frequency-based grouping.

        By default, the response includes the fields:
        ``date``, ``value``, ``value_str``, ``entity_id``,
        and ``indicator_id``.
        The result set can be customized by passing the ``fields``
        query parameter,
        and can be grouped by ``daily``, ``monthly``, or ``yearly`` frequency.

        :param request: The HTTP request object.
        :type request: rest_framework.request.Request

        :query string fields:
            Comma-separated list of fields to include in the response.
            Defaults to ``date,value,value_str,entity_id,indicator_id``.
        :query string frequency:
            Optional frequency granularity for grouping.
            Valid values are ``daily``, ``monthly``, or ``yearly``.
        :query string sort:
            Comma-separated list of fields to sort by.
            Defaults to ``-date`` if not provided.

        :return:
            A list of dictionaries containing the requested fields, optionally
            grouped and aggregated by frequency.
        :rtype: rest_framework.response.Response

        :status 200: Successfully returns the data values.
        :status 400: If an invalid ``frequency`` is provided.
        """
        query = self.get_queryset()

        allowed_fields = {
            'id', 'date', 'value', 'value_str', 'entity_id', 'indicator_id',
            'geom_id'
        }

        fields = request.GET.get(
            'fields',
            'date, value, value_str, entity_id, indicator_id'
        ).replace(' ', '').split(',')
        invalid_fields = [f for f in fields if f not in allowed_fields]
        if invalid_fields:
            return HttpResponseBadRequest(
                f'Invalid fields: {", ".join(invalid_fields)}. '
                f'Allowed: {", ".join(sorted(allowed_fields))}'
            )

        # If it has frequency
        frequency = request.GET.get('frequency', None)
        if frequency:
            distinct = ['geom_id', 'entity_id', 'indicator_id']
            if frequency.lower() == 'daily':
                distinct.append('year')
                distinct.append('month')
                distinct.append('day')
                query = query.annotate(
                    day=ExtractDay('date'),
                    month=ExtractMonth('date'),
                    year=ExtractYear('date')
                )
            elif frequency.lower() == 'monthly':
                distinct.append('year')
                distinct.append('month')
                query = query.annotate(
                    month=ExtractMonth('date'),
                    year=ExtractYear('date')
                )
            elif frequency.lower() == 'yearly':
                distinct.append('year')
                query = query.annotate(
                    year=ExtractYear('date')
                )
            else:
                return HttpResponseBadRequest(
                    f'frequency {frequency} is not recognized. '
                    f'frequency: daily, monthly, yearly'
                )

            # Request
            order_by = ['-' + field for field in distinct]
            order_by.append('-date')
            query = query.order_by(
                *[field for field in order_by]
            ).distinct(*distinct).values(*distinct + fields)
        else:
            sort = ['-date']
            if request.GET.get('sort'):
                sort = request.GET.get('sort').split(',')
                invalid_sort = [
                    s for s in sort if s.lstrip('-') not in allowed_fields
                ]
                if invalid_sort:
                    return HttpResponseBadRequest(
                        f'Invalid sort fields: {", ".join(invalid_sort)}. '
                        f'Allowed: {", ".join(sorted(allowed_fields))}'
                    )
            query = query.order_by(*sort).values(*fields)
        return Response(query)

    @swagger_auto_schema(auto_schema=None)
    @action(detail=False, methods=['get'])
    def statistic(self, request):
        """
        Retrieve statistical aggregations of the data.

        This endpoint computes one or more aggregate values
        (``min``, ``max``, ``avg``)
        over the queryset returned by :meth:`get_queryset`.

        :param request: The HTTP request object.
        :type request: rest_framework.request.Request

        :query string keys:
            Comma-separated list of aggregation functions to apply.
            Valid values are ``min``, ``max``, and ``avg``.
            Defaults to ``min,max,avg``.
        :query string latest_value:
            If set, use only the latest value of each geometry.
        :query string latest_value_by:
            ``concept_uuid``: with ``latest_value``, use only the latest
            value of each place, across the versions of its boundary
            (ucodes sharing the concept uuid). On the same date, the
            newer version wins.
        :query string group_by:
            Optional comma-separated list of fields to group by.
        :query string frequency:
            Optional ``daily``, ``monthly`` or ``yearly``. Adds a ``period``
            field (the date truncated to that frequency) that can be used in
            ``group_by``.

        :return: A JSON response containing the requested statistics.
        :rtype: rest_framework.response.Response

        :status 200: Successfully returns the requested aggregations.
        :status 400: If ``keys`` is missing, empty, or contains invalid values,
            or if ``latest_value_by`` is not ``concept_uuid``, or if
            ``group_by`` or ``frequency`` is invalid.
        """
        default_methods = ['min', 'max', 'avg']
        keys = request.GET.get(
            'aggregate_methods', ','.join(default_methods)
        ).replace(' ', '').split(',')

        methods = ['sum', 'count', 'min', 'max', 'avg', 'count_unique']
        if not keys:
            return HttpResponseBadRequest(
                f'keys is required. keys:{methods}'
            )

        query = self.get_queryset()

        latest_value_by = request.GET.get('latest_value_by', None)
        if latest_value_by and latest_value_by != 'concept_uuid':
            return HttpResponseBadRequest(
                f'latest_value_by {latest_value_by} is not recognized. '
                f'latest_value_by: concept_uuid'
            )

        # Use latest value if latest_value is true
        latest_value = request.GET.get('latest_value', False)
        if latest_value and latest_value_by:
            # One latest value per place: the versions of a boundary
            # share the concept uuid. Same date: the newer version wins.
            query = query.annotate(
                place=Coalesce('concept_uuid', 'geom_id')
            )
            latest_pk = query.filter(
                place=OuterRef('place'),
                indicator_id=OuterRef('indicator_id')
            ).order_by(
                '-date', F('entity_start_date').desc(nulls_last=True), '-id'
            ).values('pk')[:1]
            query = query.filter(pk=Subquery(latest_pk))
        elif latest_value:
            latest_pk = query.filter(
                geom_id=OuterRef('geom_id'),
                indicator_id=OuterRef('indicator_id')
            ).order_by('-date').values('pk')[:1]
            query = query.filter(pk=Subquery(latest_pk))

        aggregation_dict = {}
        for key in keys:
            key = key.lower()
            if key not in methods:
                return HttpResponseBadRequest(
                    f'{key} is not recognized. keys:{methods}'
                )

            # Update query
            if key == 'sum':
                aggregation_dict['sum'] = Sum('value')
            if key == 'count':
                aggregation_dict['count'] = Count('value')
            elif key == 'min':
                aggregation_dict['min'] = Min('value')
            elif key == 'max':
                aggregation_dict['max'] = Max('value')
            elif key == 'avg':
                aggregation_dict['avg'] = Avg('value')
            elif key == 'count_unique':
                aggregation_dict['count_unique'] = Count(
                    'value', distinct=True
                )

        if not aggregation_dict.keys():
            return HttpResponseBadRequest('No aggregation found')

        # Optional period grouping
        extra_fields = set()
        frequency = request.GET.get('frequency', None)
        if frequency:
            trunc = STATISTIC_FREQUENCIES.get(frequency.lower())
            if not trunc:
                return HttpResponseBadRequest(
                    f'frequency {frequency} is not recognized. '
                    f'frequency: {", ".join(STATISTIC_FREQUENCIES)}'
                )
            query = query.annotate(period=trunc('date'))
            extra_fields.add('period')

        group_by = request.GET.get('group_by', None)
        if group_by:
            group_fields = group_by.replace(' ', '').split(',')
            self._validate_group_by(group_fields, extra_fields)
            query = query.order_by().values(
                *group_fields
            ).annotate(**aggregation_dict)
            return Response(list(query))

        return Response(query.aggregate(**aggregation_dict))
