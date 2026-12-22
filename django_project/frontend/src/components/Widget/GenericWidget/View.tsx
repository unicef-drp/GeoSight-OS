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
 * __date__ = '20/08/2025'
 * __copyright__ = ('Copyright 2023, Unicef')
 */

import React, { useState } from "react";
import { useSelector } from "react-redux";

// Widgets
import SummaryWidget from "./ViewSummary";
import H3SummaryWidget from "./H3Summary";
import { isH3ReferenceLayer } from "../../../utils/referenceLayer";
import {
  SeriesType,
  SeriesTypeNone,
  SortTypes,
  WidgetType,
} from "../Definition";
import { Widget } from "../../../types/Widget";
import SummaryGroup from "./ViewSummaryGroup";

/**Base widget that handler widget rendering. */

export interface Props {
  data: Widget;
}

export default function GenericWidgetView({ data }: Props) {
  const { type, config } = data;
  const { seriesType, sort } = config;
  const [indicatorData, setIndicatorData] = useState(null);
  const referenceLayer = useSelector(
    // @ts-ignore
    (state) => state.dashboard.data?.referenceLayer,
  );

  /** Render widget by type **/
  function renderWidgetByType() {
    // If error, raise error
    if (indicatorData?.error) {
      throw new Error(indicatorData?.error);
    }
    if (type !== WidgetType.GENERIC_SUMMARY_WIDGET) {
      throw new Error("Generic widget can only be used with summary widget.");
    }
    // render widget by the type
    switch (seriesType) {
      case SeriesTypeNone:
        if (isH3ReferenceLayer(referenceLayer)) {
          return <H3SummaryWidget widget={data} />;
        }
        return <SummaryWidget widget={data} />;
      case SeriesType.INDICATORS: {
        const groupBy = "indicator_id";
        let sortBy = SortTypes.VALUE;
        const fields = [];
        switch (sort.field) {
          case SortTypes.NAME:
            sortBy = "indicator_name";
            fields.push("indicator_name");
            break;
          case SortTypes.CODE:
            sortBy = "indicator_shortcode";
            fields.push("indicator_shortcode");
            break;
          default:
            fields.push("indicator_name");
        }
        fields.push("value");
        return (
          <SummaryGroup
            widget={data}
            groupBy={groupBy}
            sortBy={sortBy}
            fields={fields}
          />
        );
      }
      case SeriesType.GEOGRAPHICAL_UNITS: {
        let groupBy = "entity_name";
        let sortBy = SortTypes.VALUE;
        const fields = [];
        switch (sort.field) {
          case SortTypes.NAME:
            groupBy = "entity_name";
            sortBy = "entity_name";
            fields.push("entity_name");
            break;
          case SortTypes.CODE:
            groupBy = "geom_id";
            sortBy = "geometry_code";
            fields.push("geometry_code");
            break;
          default:
            fields.push("entity_name");
        }
        fields.push("value");
        return (
          <SummaryGroup
            widget={data}
            groupBy={groupBy}
            sortBy={sortBy}
            fields={fields}
            // On by default; the editor preview never changes the map.
            linkAreas={
              data.config?.linkAreas !== false && String(data.id) !== "preview"
            }
          />
        );
      }

      default:
        throw new Error("Widget type does not recognized.");
    }
  }

  // Render widget based on the type and raise error
  const renderWidget = () => {
    try {
      return renderWidgetByType();
    } catch (error) {
      error = ("" + error).replaceAll("Error: ", "");
      return <div className="error">{"" + error}</div>;
    }
  };

  return <>{renderWidget()}</>;
}
