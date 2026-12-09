/**
 * GeoSight is UNICEF's geospatial web-based business intelligence platform.
 *
 * Contact : geosight-no-reply@unicef.org
 *
 * .. note:: This program is free software; you can redistribute it and/or modify
 *     it under the terms of the GNU Affero General Public License as published by
 *     the Free Software Foundation; either version 3 of the License, or
 *     (at your option) any later version.
 *
 * __author__ = 'irwan@kartoza.com'
 * __date__ = '13/06/2023'
 * __copyright__ = ('Copyright 2023, Unicef')
 */

import { fetchingData } from "../../../../Requests";

import {
  DASHBOARD_ACTION_NAME,
  DASHBOARD_ACTION_TYPE_AUTO_ZOOM_TO_FILTER,
  DASHBOARD_ACTION_TYPE_FILTERS_ALLOW_MODIFY,
  DASHBOARD_ACTION_TYPE_FILTERS_BEING_HIDDEN,
  DASHBOARD_ACTION_TYPE_UPDATE,
  DASHBOARD_ACTION_TYPE_UPDATE_GEOFIELD,
  DASHBOARD_ACTION_TYPE_UPDATE_PROPS,
  DASHBOARD_ACTION_TYPE_UPDATE_SHARE,
  DASHBOARD_ACTION_TYPE_UPDATE_STRUCTURE,
} from "./index";
import { dictDeepCopy } from "../../../../utils/main";
import { dataFieldsDefault } from "../../../../utils/indicatorLayer";
import { updateColorPaletteData } from "../../../../utils/Style";
import { Variables } from "../../../../utils/Variables";
import { EmbedConfig } from "../../../../utils/embed";

const REQUEST_DASHBOARD = "REQUEST/" + DASHBOARD_ACTION_NAME;
const RECEIVE_DASHBOARD = "RECEIVE/" + DASHBOARD_ACTION_NAME;

/**
 * Request dashboard data.
 */
function request() {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: REQUEST_DASHBOARD,
  };
}

const groupDefault = {
  group: "",
  children: [],
};

const toolDefaults = (tools, name, visible) => {
  if (!tools.find((tool) => tool.name === name)) {
    tools.push({
      visible_by_default: visible,
      name: name,
      config: null,
    });
  }
};

/**
 * Receive response dashboard data.
 */
function receive(data, error = null) {
  if (data) {
    if (!data.filtersAllowModify) {
      data.filtersAllowModify = data.filters_allow_modify;
      delete data.filters_allow_modify;
    }
    if (!data.filtersBeingHidden) {
      data.filtersBeingHidden = data.filters_being_hidden;
      delete data.filters_being_hidden;
    }

    if (!data.referenceLayer) {
      data.referenceLayer = data.reference_layer;
      delete data.reference_layer;
    }

    if (!data.geoField) {
      data.geoField = data.geo_field;
      delete data.geo_field;
    }

    if (!data.indicatorLayers) {
      data.indicatorLayers = data.indicator_layers;
      const embedConfig = EmbedConfig();
      data.indicatorLayers.map((layer) => {
        if (layer.name === null) {
          layer.name = "";
        }
        if (layer.description === null) {
          layer.description = "";
        }
        if (!layer.data_fields) {
          layer.data_fields = dataFieldsDefault();
        }
        if (embedConfig.id) {
          layer.visible_by_default =
            embedConfig.bookmark.selected_indicator_layers.includes(layer.id);
        }
      });
      delete data.indicator_layers;
    }
    data.indicatorLayersStructure = dictDeepCopy(groupDefault);
    if (data.indicator_layers_structure) {
      data.indicatorLayersStructure = data.indicator_layers_structure;
    }
    delete data.indicator_layers_structure;

    if (!data.contextLayers) {
      data.contextLayers = data.context_layers.map((layer) => {
        if (layer.name === null) {
          layer.name = "";
        }
        if (layer.description === null) {
          layer.description = "";
        }
        if (layer.layer_name && layer.override_layer_name === undefined) {
          layer.override_layer_name = true;
        }
        if (
          layer.layer_description &&
          layer.override_layer_description === undefined
        ) {
          layer.override_layer_description = true;
        }
        return layer;
      });
      delete data.context_layers;
    }
    data.contextLayersStructure = dictDeepCopy(groupDefault);
    if (data.context_layers_structure) {
      data.contextLayersStructure = data.context_layers_structure;
    }
    delete data.context_layers_structure;

    if (!data.basemapsLayers) {
      data.basemapsLayers = data.basemaps_layers;
      delete data.basemaps_layers;
    }
    data.basemapsLayersStructure = dictDeepCopy(groupDefault);
    if (data.basemaps_layers_structure) {
      data.basemapsLayersStructure = data.basemaps_layers_structure;
    }
    delete data.basemaps_layers_structure;

    data.widgetsStructure = dictDeepCopy(groupDefault);
    if (data.widgets_structure) {
      data.widgetsStructure = data.widgets_structure;
    }
    delete data.widgets_structure;
    if (!data.stories) {
      data.stories = [];
    }
    data.storiesStructure = dictDeepCopy(groupDefault);
    if (data.stories_structure) {
      data.storiesStructure = data.stories_structure;
    }
    delete data.stories_structure;
    if (!data.relatedTables) {
      data.relatedTables = data.related_tables;
      delete data.related_tables;
    }
    if (!data.levelConfig) {
      data.levelConfig = data.level_config;
      delete data.level_config;
    }

    if ([null, undefined].includes(data.show_map_toolbar)) {
      data.show_map_toolbar = true;
    }

    // ------------------------------
    // This is for the patch from old key name
    // Check if it contains "SDMX layer", exclude SDMX layer creation
    // If not contains "SDMX layer", rename "SDMX layer creation" to it
    const OLD_SDMX_KEY = "SDMX layer creation";
    const NEW_SDMX_KEY = Variables.DASHBOARD.TOOL.SDMX_LAYER_CREATION;
    const newSdmxTool = data.tools.find((tool) => tool.name === NEW_SDMX_KEY);
    const oldSdmxTool = data.tools.find((tool) => tool.name === OLD_SDMX_KEY);
    if (!newSdmxTool && oldSdmxTool) {
      oldSdmxTool.name = NEW_SDMX_KEY;
    }
    // Delete SDMX layer creation
    data.tools = data.tools.filter((tool) => tool.name !== OLD_SDMX_KEY);
    // ------------------------------

    // DASHBOARD TOOLS
    // Adding default tools
    [
      [Variables.DASHBOARD.TOOL.VIEW_3D, true],
      [Variables.DASHBOARD.TOOL.COMPARE_LAYERS, true],
      [Variables.DASHBOARD.TOOL.MEASUREMENT, true],
      [Variables.DASHBOARD.TOOL.ZONAL_ANALYSIS, false],
      [Variables.DASHBOARD.TOOL.LEFT_PANEL_TOGGLE, true],
      [Variables.DASHBOARD.TOOL.WIDGET_PANEL_TOGGLE, true],
      [Variables.DASHBOARD.TOOL.MAP_LABEL_TOGGLE, true],
      [Variables.DASHBOARD.TOOL.LEVEL_SELECTOR, true],
      [Variables.DASHBOARD.TOOL.ENTITY_SEARCH_BOX, true],
      [Variables.DASHBOARD.TOOL.EMBED_TOOL, true],
      [Variables.DASHBOARD.TOOL.DATA_DOWNLOAD, true],
      [Variables.DASHBOARD.TOOL.SPATIAL_BOOKMARK, true],
      [Variables.DASHBOARD.TOOL.BACK_TO_HOME, true],
      [Variables.DASHBOARD.TOOL.COMPOSITE_INDEX_LAYER, false],
      [Variables.DASHBOARD.TOOL.SDMX_LAYER_CREATION, false],
      [Variables.DASHBOARD.TOOL.SIDE_BY_SIDE_VIEW, false],
    ].map((tool) => {
      toolDefaults(data.tools, tool[0], tool[1]);
    });
    data.tools.map((tool, idx) => {
      tool.id = idx + 1;
    });
    data.tools.sort((a, b) => a.name.localeCompare(b.name));

    // Default transparency_config
    if (!data.transparency_config) {
      data.transparency_config = {
        indicatorLayer: 100,
        contextLayer: 100,
      };
    }

    // Fixing widget naming convention
    data.widgets.map((widget) => {
      widget.config;
      if ("indicatorsList" in widget.config) {
        widget.config.indicators = widget.config.indicatorsList;
        delete widget.config.indicatorsList;
      }
      if ("geographicalUnitList" in widget.config) {
        widget.config.geographicalUnit = widget.config.geographicalUnitList;
        delete widget.config.geographicalUnitList;
      }
    });

    // Min and Max zoom
    if (!data.minZoom) {
      data.minZoom = data.min_zoom;
      delete data.min_zoom;
    }
    if (!data.maxZoom) {
      data.maxZoom = data.max_zoom;
      delete data.max_zoom;
    }
  }

  return {
    name: DASHBOARD_ACTION_NAME,
    type: RECEIVE_DASHBOARD,
    data,
    error,
    receivedAt: Date.now(),
  };
}

/**
 * Fetching dashboard data.
 */
export function fetch(dispatch, dashboardUrlAPI = urls.dashboardData) {
  fetchingData(dashboardUrlAPI, {}, {}, async function (response, error) {
    await updateColorPaletteData()
      .then((palettes) => {
        dispatch(receive(response, null));
      })
      .catch((error) => {
        dispatch(receive(response, error));
      });
  });
  return request();
}

/**
 * Update dashboard data.
 * @param {object} payload Dashboard data.
 */
export function update(payload) {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: DASHBOARD_ACTION_TYPE_UPDATE,
    payload: payload,
  };
}

/**
 * Update dashboard data by new json.
 * @param {object} payload New data.
 */
export function updateProps(payload) {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: DASHBOARD_ACTION_TYPE_UPDATE_PROPS,
    payload: payload,
  };
}

/**
 * Update dashboard permission.
 * @param {object} payload Dashboard permission.
 */
export function updatePermission(payload) {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: DASHBOARD_ACTION_TYPE_UPDATE_SHARE,
    payload: payload,
  };
}

/**
 * Update filters allow modify.
 */
export function updateFiltersAllowModify() {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: DASHBOARD_ACTION_TYPE_FILTERS_ALLOW_MODIFY,
  };
}

/**
 * Update filters allow modify.
 */
export function updateFiltersBeingHidden() {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: DASHBOARD_ACTION_TYPE_FILTERS_BEING_HIDDEN,
  };
}

/**
 * Change geofield
 */
export function changeGeoField(geoField) {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: DASHBOARD_ACTION_TYPE_UPDATE_GEOFIELD,
    payload: {
      geoField: geoField,
    },
  };
}

/**
 * Change updateStructure
 */
export function updateStructure(key, structure) {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: DASHBOARD_ACTION_TYPE_UPDATE_STRUCTURE,
    payload: {
      key: key,
      structure: structure,
    },
  };
}

/**
 * Update auto zoom to filter.
 */
export function updateAutoZoomToFilter() {
  return {
    name: DASHBOARD_ACTION_NAME,
    type: DASHBOARD_ACTION_TYPE_AUTO_ZOOM_TO_FILTER,
  };
}

export default {
  fetch,
  update,
  updateProps,
  updateFiltersAllowModify,
  updateFiltersBeingHidden,
  updatePermission,
  changeGeoField,
  updateStructure,
  updateAutoZoomToFilter,
};
