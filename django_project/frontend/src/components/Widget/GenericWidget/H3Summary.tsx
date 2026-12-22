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
 * __copyright__ = ('Copyright 2023, Unicef')
 */

/* ==========================================================================
   SUMMARY WIDGET FOR H3 PROJECTS
   Counts only the primary map resolution and date, inside the project area.
   ========================================================================== */

import React, { useEffect, useState } from "react";
import { useSelector } from "react-redux";
import CircularProgress from "@mui/material/CircularProgress";
import { Widget } from "../../../types/Widget";
import { formatNumber } from "../../../utils/Utilities";
import Request from "../../../utils/Request";
import { apiUrl } from "../../../utils/urls";
import { SeriesDataType, SeriesTypeNone } from "../Definition";

export const H3_NOT_AVAILABLE = "Not available for H3 layers yet";
const H3_DEFAULT_RESOLUTION = 7;
const H3_AGGREGATIONS = ["SUM", "MIN", "MAX", "AVG", "COUNT"];

export interface H3ValueRow {
  value: unknown;
}

export interface DataProps {
  fetching: boolean;
  value: number | null;
  error: string | null;
}

export interface Props {
  widget: Widget;
}

/** Return the number of a cell value, or null when the cell has no data. */
function toNumber(value: unknown): number | null {
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : null;
  }
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

/**
 * Aggregate H3 cell values. No-data cells are skipped, real zeros are kept.
 * COUNT is the number of cells with a value; other methods return null when
 * no cell has a value.
 */
export function aggregateH3Values(
  method: string,
  rows: H3ValueRow[],
): number | null {
  const operation = method.toUpperCase();
  if (!H3_AGGREGATIONS.includes(operation)) {
    throw new Error(`Unsupported aggregation for H3 layers: ${method}`);
  }
  let count = 0;
  let total = 0;
  let min = Infinity;
  let max = -Infinity;
  for (const row of rows) {
    const number = toNumber(row.value);
    if (number === null) {
      continue;
    }
    count += 1;
    total += number;
    min = Math.min(min, number);
    max = Math.max(max, number);
  }
  if (operation === "COUNT") {
    return count;
  }
  if (count === 0) {
    return null;
  }
  switch (operation) {
    case "SUM":
      return total;
    case "MIN":
      return min;
    case "MAX":
      return max;
    default:
      return total / count;
  }
}

/** Return the widget's aggregation, from its operation or aggregation. */
function getMethod(widget: Widget): string {
  const { operation, aggregation } = widget.config;
  return (operation ? operation : aggregation?.method ?? "").toUpperCase();
}

/** Return the reason this widget cannot show H3 values, or null. */
function getUnsupportedReason(widget: Widget, filteredGeometries: any) {
  const { config } = widget;
  if (config.seriesType !== SeriesTypeNone) {
    return H3_NOT_AVAILABLE;
  }
  if (config.indicatorsType !== SeriesDataType.PREDEFINED) {
    return H3_NOT_AVAILABLE;
  }
  if ((config.indicators?.length ?? 0) !== 1) {
    return H3_NOT_AVAILABLE;
  }
  if (config.geographicalUnit?.length) {
    return H3_NOT_AVAILABLE;
  }
  if (filteredGeometries?.length) {
    return H3_NOT_AVAILABLE;
  }
  return null;
}

export default function H3Summary({ widget }: Props) {
  const { config } = widget;
  const method = getMethod(widget);
  const projectId: number | null =
    useSelector((state: any) => state.dashboard.data?.id) ?? null;
  const referenceLayer = useSelector(
    (state: any) => state.dashboard.data?.referenceLayer,
  );
  const h3Resolution = useSelector((state: any) => state.h3Resolution);
  const globalMax = useSelector((state: any) => state.selectedGlobalTime?.max);
  const filteredGeometries = useSelector(
    (state: any) => state.filteredGeometries,
  );
  const [value, setValue] = useState<DataProps>({
    fetching: true,
    value: null,
    error: null,
  });

  const referenceLayerId: string | undefined = referenceLayer?.identifier;
  const indicatorId = config.indicators?.[0]?.id;
  const unsupportedReason = getUnsupportedReason(widget, filteredGeometries);

  // Use the map's resolution once it matches this project and layer
  const mapResolution =
    h3Resolution &&
    h3Resolution.projectId === projectId &&
    h3Resolution.referenceLayerId === referenceLayerId
      ? h3Resolution.resolution
      : null;
  const resolution =
    mapResolution ??
    referenceLayer?.h3_config?.default_resolution ??
    H3_DEFAULT_RESOLUTION;
  const date = globalMax ? String(globalMax).split("T")[0] : null;

  let url: string | null = null;
  if (!unsupportedReason && indicatorId !== undefined && referenceLayerId) {
    const params = new URLSearchParams({
      resolution: String(resolution),
      reference_layer: referenceLayerId,
    });
    if (projectId) {
      params.set("project", String(projectId));
    }
    if (date) {
      params.set("date", date);
    }
    url = `${apiUrl()}indicators/${indicatorId}/h3/values/?${params.toString()}`;
  }

  useEffect(() => {
    if (unsupportedReason) {
      setValue({ fetching: false, value: null, error: unsupportedReason });
      return;
    }
    if (indicatorId === undefined) {
      setValue({
        fetching: false,
        value: null,
        error: "No indicators found.",
      });
      return;
    }
    if (!url) {
      return;
    }
    let active = true;
    setValue({ fetching: true, value: null, error: null });
    Request.get(url)
      .then((response: { data: H3ValueRow[] }) => {
        if (!active) {
          return;
        }
        setValue({
          fetching: false,
          value: aggregateH3Values(method, response.data),
          error: null,
        });
      })
      .catch((err: unknown) => {
        if (active) {
          setValue({ fetching: false, value: null, error: String(err) });
        }
      });
    return () => {
      active = false;
    };
  }, [url, unsupportedReason, method]);

  const { unit, aggregation } = config;
  if (value.fetching) {
    return (
      <div className="widget__sw">
        <div className="dashboard__right_side__loading">
          <CircularProgress />
        </div>
      </div>
    );
  }
  if (value.error) {
    return <div className="error">{value.error}</div>;
  }
  if (value.value === null) {
    return (
      <div className="widget__sw">
        <span>No data</span>
      </div>
    );
  }
  return (
    <div className="widget__sw">
      <span>
        {formatNumber(
          value.value,
          aggregation?.useDecimalPlace ? aggregation?.decimalPlace : 0,
          aggregation?.useAutoUnits,
        )}{" "}
        {unit}
      </span>
    </div>
  );
}
