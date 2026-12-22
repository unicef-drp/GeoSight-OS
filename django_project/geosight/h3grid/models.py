# coding=utf-8
"""
GeoSight is UNICEF's geospatial web-based business intelligence platform.

Contact : geosight-no-reply@unicef.org

.. note:: This program is free software; you can redistribute it and/or modify
    it under the terms of the GNU Affero General Public License as published by
    the Free Software Foundation; either version 3 of the License, or
    (at your option) any later version.

"""
__author__ = 'andrewleblanc187@gmail.com'
__date__ = '20/10/2026'
__copyright__ = ('Copyright 2023, Unicef')

from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from geosight.georepo.models.reference_layer import ReferenceLayerView
from geosight.h3grid.clipping import parse_aoi
from geosight.h3grid.validation import H3Error
from geosight.permission.models.manager import PermissionManager

User = get_user_model()


class H3ReferenceLayerManager(models.Manager):
    """Manager returning only H3 reference layers."""

    def get_queryset(self):
        """Return queryset just for H3 reference layers.

        :return: The reference layers that are H3 grids.
        :rtype: QuerySet
        """
        return super().get_queryset().filter(is_h3=True)


class H3ReferenceLayerPermissionManager(PermissionManager):
    """Permission Manager returning only H3 reference layers."""

    def get_queryset(self):
        """Return queryset just for H3 reference layers.

        :return: The reference layers that are H3 grids.
        :rtype: QuerySet
        """
        return super().get_queryset().filter(is_h3=True)

    def create(self, user: User, **kwargs):
        """Create function with user.

        :param user: The user that creates the layer.
        :type user: User
        :param **kwargs: The fields of the layer.
        :type **kwargs: dict
        :return: The created H3 reference layer.
        :rtype: H3ReferenceLayer
        """
        kwargs.setdefault('identifier', H3ReferenceLayer.get_uuid())
        return super().create(user=user, **kwargs)


class H3ReferenceLayer(ReferenceLayerView):
    """Reference Layer backed by an H3 grid."""

    objects = H3ReferenceLayerManager()
    permissions = H3ReferenceLayerPermissionManager()

    class Meta:  # noqa: D106
        proxy = True
        app_label = 'geosight_h3grid'

    def save(self, *args, **kwargs):
        """Force H3 flags on save.

        :param *args: Passed on to the model's save.
        :type *args: tuple
        :param **kwargs: Passed on to the model's save.
        :type **kwargs: dict
        """
        self.is_h3 = True
        self.in_georepo = False
        super().save(*args, **kwargs)

    @staticmethod
    def get_uuid():
        """Return a unique identifier for a new H3 layer.

        :return: A UUID that no reference layer uses yet.
        :rtype: str
        """
        uuid = str(uuid4())
        while ReferenceLayerView.objects.filter(identifier=uuid).exists():
            uuid = str(uuid4())
        return uuid


H3_RESOLUTION_VALIDATORS = [MinValueValidator(0), MaxValueValidator(15)]


class H3ReferenceLayerConfig(models.Model):
    """Resolution settings for an H3 reference layer."""

    reference_layer = models.OneToOneField(
        ReferenceLayerView,
        on_delete=models.CASCADE,
        related_name='h3_config'
    )
    default_resolution = models.PositiveSmallIntegerField(
        validators=H3_RESOLUTION_VALIDATORS
    )
    min_resolution = models.PositiveSmallIntegerField(
        validators=H3_RESOLUTION_VALIDATORS
    )
    max_resolution = models.PositiveSmallIntegerField(
        validators=H3_RESOLUTION_VALIDATORS
    )

    clip_geometry = models.TextField(
        null=True,
        blank=True
    )
    clip_countries = models.JSONField(
        default=list,
        blank=True,
        help_text='Country codes picked for the area. Empty for pasted areas.'
    )

    class Meta:  # noqa: D106
        app_label = 'geosight_h3grid'

    def clean(self):
        """Ensure min resolution <= default <= max resolution.

        :raises ValidationError: If the resolutions are not in that order.
        """
        super().clean()
        if not (
                self.min_resolution <=
                self.default_resolution <=
                self.max_resolution
        ):
            raise ValidationError(
                'Resolutions must satisfy min <= default <= max'
            )


class H3ProjectArea(models.Model):
    """Optional area of a project, used instead of its H3 layer's area.

    It doesn't change the project's reference layer.
    """

    project = models.OneToOneField(
        'geosight_data.Dashboard',
        on_delete=models.CASCADE,
        related_name='h3_area'
    )
    clip_geometry = models.TextField(
        null=True,
        blank=True
    )
    clip_countries = models.JSONField(
        default=list,
        blank=True,
        help_text='Country codes picked for the area. Empty for pasted areas.'
    )

    class Meta:  # noqa: D106
        app_label = 'geosight_h3grid'

    def clean(self):
        """Ensure the area is a readable Polygon/MultiPolygon.

        :raises ValidationError: If the area can not be read.
        """
        super().clean()
        if self.clip_geometry and self.clip_geometry.strip():
            try:
                parse_aoi(self.clip_geometry)
            except H3Error as error:
                raise ValidationError({'clip_geometry': str(error)})
