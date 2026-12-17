"""GeoRepo country lookups for H3 areas."""

import json
import logging
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests
from django.contrib.gis.geos import MultiPolygon
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from geosight.georepo.request.request import (
    GeorepoRequest,
    GeorepoRequestError,
    GeorepoUrlDoesNotExist,
)
from geosight.h3grid.clipping import parse_aoi
from geosight.h3grid.validation import H3Error

logger = logging.getLogger(__name__)


class CountryCodeNotFound(LookupError):
    """Raised when a requested code is not present in the global view."""


def _normalized_name(value):
    """Normalize a GeoRepo dataset name for matching."""
    return ''.join(
        character for character in value.lower() if character.isalnum()
    )


def _dataset_rank(dataset):
    """Return the preference rank for a supported global boundary dataset."""
    name = _normalized_name(str(dataset.get('name') or ''))
    data_type = _normalized_name(str(dataset.get('type') or ''))
    exact_names = {
        'globaladminboundaries',
        'globaladminboundary',
        'globaladministrativeboundaries',
        'globaladministrativeboundary',
    }
    if name in exact_names:
        return 0
    if name == 'world' and 'adminboundar' in data_type:
        return 1
    if 'global' in name and 'admin' in name and 'boundar' in name:
        return 2
    return None


def _latest_view_uuid(client, dataset_id):
    """Find the latest-tagged view for the specified dataset."""
    views = client.get_reference_layer_views(dataset_id)
    if not isinstance(views, list):
        raise GeorepoRequestError(
            'GeoRepo returned an invalid view list for the '
            'Global Admin Boundaries dataset.'
        )
    latest_views = [
        view for view in views if isinstance(view, dict)
        and 'latest' in _tags(view.get('tags'))
    ]
    latest_views.sort(
        key=lambda view: (
            str(view.get('name') or '').lower(),
            str(view.get('uuid') or '')
        )
    )
    return next(
        (
            str(view['uuid']) for view in latest_views
            if view.get('uuid')
        ),
        None
    )


def _with_query(url, **params):
    """Return a URL with the given query parameters replaced or appended."""
    parsed = urlsplit(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    for key, value in params.items():
        if value is None:
            query.pop(key, None)
        else:
            query[key] = value
    return urlunsplit((
        parsed.scheme, parsed.netloc, parsed.path,
        urlencode(query), parsed.fragment
    ))


def _global_admin_dataset(client):
    """Find the Global Admin Boundaries dataset in GeoRepo."""
    datasets = client.get_reference_layer_list()
    if not isinstance(datasets, list):
        raise GeorepoRequestError(
            'GeoRepo returned an invalid dataset list.'
        )
    candidates = []
    for dataset in datasets:
        if not isinstance(dataset, dict):
            continue
        rank = _dataset_rank(dataset)
        if rank is None:
            continue
        identifier = dataset.get('identifier') or dataset.get('uuid')
        if identifier:
            candidates.append((rank, str(identifier)))

    for _, identifier in sorted(set(candidates)):
        view_uuid = _latest_view_uuid(client, identifier)
        if view_uuid:
            return view_uuid

    raise GeorepoRequestError(
        'The Global Admin Boundaries dataset or its latest view '
        'could not be found in GeoRepo.'
    )


def _tags(value):
    """Normalize GeoRepo view tags from list or string responses."""
    if isinstance(value, (list, tuple)):
        return [str(tag).strip().lower() for tag in value]
    return str(value or '').replace(',', ' ').lower().split()


def _country_entities(client, view_uuid):
    """Return country metadata without their geometries."""
    detail = client.View.get_detail(view_uuid)
    if not isinstance(detail, dict):
        raise GeorepoRequestError(
            'GeoRepo returned invalid metadata for its latest '
            'Global Admin Boundaries view.'
        )
    levels = detail.get('dataset_levels')
    if not isinstance(levels, list):
        raise GeorepoRequestError(
            'The latest Global Admin Boundaries view has no country level.'
        )
    country_level = next(
        (
            level for level in levels if isinstance(level, dict)
            if str(level.get('level')) == '0'
        ),
        None
    )
    if not country_level or not country_level.get('url'):
        raise GeorepoRequestError(
            'The latest Global Admin Boundaries view has no country level.'
        )
    url = _with_query(
        country_level['url'], page=None, page_size=None,
        geom='no_geom', format='json'
    )
    entities = client._request_paginated(url)
    if not isinstance(entities, list) or any(
        not isinstance(entity, dict) for entity in entities
    ):
        raise GeorepoRequestError(
            'GeoRepo returned an invalid country list.'
        )
    return entities


def _country_code(entity):
    """Return the public country code exposed to the picker."""
    external_codes = entity.get('ext_codes') or {}
    if not isinstance(external_codes, dict):
        external_codes = {}
    for key in ('PCode', 'ISO3CD', 'ISO3', 'default'):
        code = external_codes.get(key)
        if isinstance(code, str) and code.strip():
            return code.strip()
    ucode = entity.get('ucode')
    return ucode.strip() if isinstance(ucode, str) and ucode.strip() else None


def list_countries():
    """Return country names and country codes from the latest global view."""
    try:
        client = GeorepoRequest()
        view_uuid = _global_admin_dataset(client)
        entities = _country_entities(client, view_uuid)
    except (GeorepoRequestError, GeorepoUrlDoesNotExist):
        raise
    except requests.RequestException as error:
        raise GeorepoRequestError(
            f'Could not reach GeoRepo while loading countries: {error}'
        )
    except (KeyError, TypeError, ValueError) as error:
        raise GeorepoRequestError(
            f'GeoRepo returned an invalid country list: {error}'
        )

    countries = []
    for entity in entities:
        name = entity.get('name')
        code = _country_code(entity)
        if isinstance(name, str) and name.strip() and code:
            countries.append({'name': name.strip(), 'code': code})
    countries.sort(
        key=lambda country: (
            country['name'].casefold(), country['code']
        )
    )
    return countries


def _geometry_from_response(response_data):
    """Extract and validate polygon geometries from GeoRepo data."""
    geometries = []

    _collect_geometries(response_data, geometries)

    if not geometries:
        raise GeorepoRequestError(
            'GeoRepo did not return a country outline. Please try again.'
        )

    combined = geometries[0]
    for geometry in geometries[1:]:
        combined = combined.union(geometry)
    if combined.geom_type == 'Polygon':
        combined = MultiPolygon([combined], srid=4326)
    elif combined.geom_type != 'MultiPolygon':
        polygons = [
            component for component in combined
            if component.geom_type == 'Polygon'
        ]
        if not polygons:
            raise GeorepoRequestError(
                'GeoRepo returned country outlines that could not be combined.'
            )
        combined = MultiPolygon(polygons, srid=4326)
    combined.srid = 4326
    return json.loads(combined.geojson)


def _collect_geometries(data, geometries):
    """Recursively extract GeoJSON polygon geometries from API responses."""
    if isinstance(data, list):
        for item in data:
            _collect_geometries(item, geometries)
        return
    if not isinstance(data, dict):
        return
    if data.get('type') == 'FeatureCollection':
        _collect_geometries(data.get('features', []), geometries)
        return
    geometry = data.get('geometry') or data.get('geom')
    if geometry is not None:
        if not isinstance(geometry, str):
            geometry = json.dumps(geometry)
        geometries.append(parse_aoi(geometry))
        return
    if data.get('type') in ('Polygon', 'MultiPolygon'):
        geometries.append(parse_aoi(json.dumps(data)))
        return
    for key in ('results', 'features', 'data'):
        nested = data.get(key)
        if isinstance(nested, (dict, list)):
            _collect_geometries(nested, geometries)


def _fetch_country_outlines(client, view_uuid, codes):
    """Fetch simplified outlines for already-validated country codes."""
    entities = _country_entities(client, view_uuid)
    entity_by_code = {
        _country_code(entity): entity
        for entity in entities if _country_code(entity)
    }
    missing_codes = [
        code for code in codes if code not in entity_by_code
    ]
    if missing_codes:
        raise CountryCodeNotFound(
            f'Country code(s) not found in GeoRepo: '
            f'{", ".join(missing_codes)}.'
        )

    responses = []
    for code in codes:
        ucode = entity_by_code[code].get('ucode')
        if not isinstance(ucode, str) or not ucode:
            raise GeorepoRequestError(
                'GeoRepo did not provide an identifier for '
                f'country {code}.'
            )
        url = client.urls.view_entity_finder(view_uuid, 'ucode', ucode)
        url = _with_query(url, geom='simplified', format='json')
        response = client.get(url)
        if response.status_code != 200:
            raise GeorepoRequestError(
                f'Could not fetch the outline for {code} from GeoRepo '
                f'({response.status_code}).'
            )
        try:
            responses.append(response.json())
        except (ValueError, json.JSONDecodeError) as error:
            raise GeorepoRequestError(
                f'GeoRepo returned an invalid outline for {code}: {error}'
            )
    return _geometry_from_response(responses)


def get_combined_country_outline(codes):
    """Fetch selected outlines and return their combined MultiPolygon."""
    if not isinstance(codes, (list, tuple)) or not codes:
        raise ValueError('Choose at least one country.')
    if any(not isinstance(code, str) or not code.strip() for code in codes):
        raise ValueError('Country codes must be non-empty strings.')
    normalized_codes = list(dict.fromkeys(code.strip() for code in codes))

    try:
        client = GeorepoRequest()
        view_uuid = _global_admin_dataset(client)
        return _fetch_country_outlines(client, view_uuid, normalized_codes)
    except CountryCodeNotFound:
        raise
    except GeorepoRequestError:
        raise
    except GeorepoUrlDoesNotExist:
        raise
    except requests.RequestException as error:
        raise GeorepoRequestError(
            f'Could not reach GeoRepo while loading country outlines: {error}'
        )
    except H3Error as error:
        raise GeorepoRequestError(
            f'GeoRepo returned an invalid country outline: {error}'
        )
    except (KeyError, TypeError, ValueError) as error:
        raise GeorepoRequestError(
            f'GeoRepo returned invalid country outline data: {error}'
        )


def _error_response(error):
    """Convert GeoRepo failures into clear HTTP errors for the picker."""
    if isinstance(error, CountryCodeNotFound):
        return Response({'detail': str(error)}, status=404)
    if isinstance(error, (GeorepoRequestError, GeorepoUrlDoesNotExist)):
        logger.warning('H3 GeoRepo request failed: %s', error)
        return Response({'detail': str(error)}, status=502)
    raise error


class H3CountryListAPI(APIView):
    """List countries from GeoRepo's latest Global Admin Boundaries view."""

    def get(self, request):
        """Return ``[{name, code}, ...]`` for the reusable area picker."""
        if not request.user.is_authenticated:
            raise PermissionDenied()
        try:
            return Response(list_countries())
        except (
            CountryCodeNotFound, GeorepoRequestError,
            GeorepoUrlDoesNotExist
        ) as error:
            return _error_response(error)
        except requests.RequestException as error:
            return _error_response(GeorepoRequestError(str(error)))


class H3CountryOutlineAPI(APIView):
    """Return a combined GeoJSON MultiPolygon for selected country codes."""

    def post(self, request):
        """Fetch selected country outlines from GeoRepo."""
        if not request.user.is_authenticated:
            raise PermissionDenied()
        codes = request.data.get('codes') if isinstance(
            request.data, dict
        ) else None
        if not isinstance(codes, list) or not codes:
            return Response(
                {'codes': ['Choose at least one country code.']},
                status=400
            )
        try:
            return Response(get_combined_country_outline(codes))
        except (TypeError, ValueError) as error:
            return Response({'codes': [str(error)]}, status=400)
        except (
            CountryCodeNotFound, GeorepoRequestError,
            GeorepoUrlDoesNotExist
        ) as error:
            return _error_response(error)
        except requests.RequestException as error:
            return _error_response(GeorepoRequestError(str(error)))
