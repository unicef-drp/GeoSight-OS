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

import json
import logging

from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from geosight.data.models.indicator import Indicator
from geosight.data.serializer.indicator import (
    IndicatorAdminListSerializer,
    IndicatorSerializer, IndicatorBasicListSerializer
)
from geosight.georepo.models.reference_layer import ReferenceLayerView
from geosight.permission.access import (
    read_permission_resource, delete_permission_resource
)

logger = logging.getLogger(__name__)


class IndicatorListAPI(APIView):
    """API for list of indicator."""

    def get(self, request):  # noqa: DOC101, DOC103, DOC201
        """Return Indicatorslist."""
        return Response(
            IndicatorSerializer(
                Indicator.permissions.list(request.user).filter(
                    group__isnull=False).order_by('group__name', 'name'),
                many=True, context={'user': request.user},
                fields=request.GET.get('fields', []),
                exclude=['last_update']
            ).data
        )


class IndicatorAdminListAPI(APIView):
    """Return list of indicator in admin data."""

    def get(self, request):  # noqa: DOC101, DOC103, DOC201
        """Return Indicatorslist."""
        return Response(
            IndicatorAdminListSerializer(
                Indicator.permissions.list(request.user).filter(
                    group__isnull=False).order_by('group__name', 'name'),
                many=True, context={'user': request.user}
            ).data
        )

    def post(self, request):  # noqa: DOC101, DOC103, DOC201
        """Return Indicatorslist."""
        ids = request.data['ids']
        return Response(
            IndicatorAdminListSerializer(
                Indicator.permissions.list(request.user).filter(
                    group__isnull=False,
                    id__in=ids
                ).order_by('group__name', 'name'),
                many=True, context={'user': request.user}
            ).data
        )

    def delete(self, request):  # noqa: DOC101, DOC103, DOC201
        """Delete objects."""
        ids = json.loads(request.data['ids'])
        for obj in Indicator.permissions.delete(request.user).filter(
                id__in=ids):
            obj.delete()
        return Response('Deleted')


class IndicatorBasicListAPI(APIView):
    """Return list of indicator in basic data."""

    def get(self, request):  # noqa: DOC101, DOC103, DOC201
        """Return Indicatorslist."""
        return Response(
            IndicatorBasicListSerializer(
                Indicator.permissions.list(request.user).filter(
                    group__isnull=False).order_by('group__name', 'name'),
                many=True, context={'user': request.user}
            ).data
        )


class IndicatorDetailAPI(APIView):
    """API for detail of indicator."""

    permission_classes = (IsAuthenticated,)

    def get(self, request, pk):  # noqa: DOC101, DOC103, DOC201
        """Delete an indicator."""
        indicator = get_object_or_404(Indicator, pk=pk)
        read_permission_resource(indicator, request.user)
        return Response(
            IndicatorSerializer(
                indicator,
                context={'user': request.user}
            ).data
        )

    def delete(self, request, pk):  # noqa: DOC101, DOC103, DOC201
        """Delete an indicator."""
        indicator = get_object_or_404(Indicator, pk=pk)
        delete_permission_resource(indicator, request.user)
        indicator.delete()
        return Response('Deleted')


class IndicatorMetadataAPI(APIView):
    """API for Values of indicator."""

    def get(self, request, pk, **kwargs):  # noqa: DOC101, DOC103, DOC201
        """Return Values."""
        indicator = get_object_or_404(Indicator, pk=pk)
        reference_layer = get_object_or_404(
            ReferenceLayerView,
            identifier=self.request.GET.get('reference_layer_uuid', '')
        )
        return Response(
            indicator.metadata(
                reference_layer, self.request.GET.get('is_using_uuid', False)
            )
        )


class SearchSimilarityIndicatorAPI(APIView):
    """API for checking list of similarity."""

    permission_classes = (IsAuthenticated,)

    def post(self, request, **kwargs):  # noqa: DOC101, DOC103, DOC201
        """Return Values."""
        data = request.data
        try:
            return Response(
                Indicator.search(
                    name=data.get('name', ''),
                    description=data.get('description', '')
                )
            )
        except Exception:
            logger.exception('Indicator similarity search failed')
            return HttpResponseBadRequest('Failed to search indicators.')
