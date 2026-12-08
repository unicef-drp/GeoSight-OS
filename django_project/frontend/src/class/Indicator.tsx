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
 * __date__ = '05/03/2025'
 * __copyright__ = ('Copyright 2023, Unicef')
 */

import { Indicator as IndicatorType } from "../types/Indicator";
import {
  DjangoRequestPagination,
  DjangoRequests,
  getWithSplitKey,
} from "../Requests";
import { dictDeepCopy } from "../utils/main";
import { apiUrl } from "../utils/urls";
import { IndicatorData } from "./IndicatorData";

/** Fields needed to choose between boundary versions of a place. */
const VERSION_FIELDS = ["entity_start_date", "id"];

/** Time of a date string, or -Infinity when it is empty. */
const timeOf = (value: string | null | undefined): number => {
  const time = value ? Date.parse(value) : NaN;
  return isNaN(time) ? -Infinity : time;
};

/** True when row a is newer than row b: date, then version, then id. */
const isNewer = (a: any, b: any): boolean => {
  const byDate = timeOf(a.date) - timeOf(b.date);
  if (byDate) {
    return byDate > 0;
  }
  const byVersion = timeOf(a.entity_start_date) - timeOf(b.entity_start_date);
  if (byVersion) {
    return byVersion > 0;
  }
  return (a.id ?? 0) > (b.id ?? 0);
};

/**
 * Keep one row per place (concept uuid): the newest one.
 * The rows keep their order, so places with only one version return exactly
 * the same rows as before.
 */
export const latestPerConceptUUID = (rows: any[], fields: string[]): any[] => {
  const placeOf = (row: any) => row.concept_uuid ?? row.geometry_code;
  const latest: any = {};
  rows.forEach((row) => {
    const place = placeOf(row);
    if (!latest[place] || isNewer(row, latest[place])) {
      latest[place] = row;
    }
  });
  const extraFields = VERSION_FIELDS.filter((field) => !fields.includes(field));
  return rows
    .filter((row) => latest[placeOf(row)] === row)
    .map((row) => {
      extraFields.forEach((field) => delete row[field]);
      return row;
    });
};

export class Indicator extends IndicatorData {
  id: number;
  indicator: IndicatorType;
  metadataKey: string;
  url: string;

  constructor(indicator: IndicatorType) {
    super();
    this.indicator = indicator;
    this.id = indicator.id;
    this.metadataKey = "indicator-" + indicator.id;
    this.url = `${apiUrl()}indicators/${indicator.id}/data/`;
  }

  /**
   * Return latest values of data.
   * With byConceptUUID, return one latest value per place: the versions of
   * a boundary (ucodes) share the concept uuid. On the same date, the newer
   * version wins.
   **/
  async valueLatest(
    params: any,
    onProgress: (progress: any) => void | null,
    fields: string[] = [
      "geometry_code",
      "value",
      "concept_uuid",
      "admin_level",
      "date",
      "time",
    ],
    byConceptUUID: boolean = false,
  ) {
    params = dictDeepCopy(params);
    params["fields"] = byConceptUUID
      ? fields.concat(
          ["concept_uuid"]
            .concat(VERSION_FIELDS)
            .filter((field) => !fields.includes(field)),
        )
      : fields;
    params["distinct"] = "geom_id";
    params["sort"] = "geom_id,-date";

    let data: any = {};
    let rows: any[];
    if (params["country_geom_id__in"]) {
      rows = await getWithSplitKey(
        this.url,
        data,
        params,
        "country_geom_id__in",
        onProgress,
      );
    } else if (params["country_concept_uuid__in"]) {
      rows = await getWithSplitKey(
        this.url,
        data,
        params,
        "country_concept_uuid__in",
        onProgress,
      );
    } else {
      [params, data] = this.getParamAndData(params);
      rows = await DjangoRequestPagination.post(
        this.url,
        data,
        {},
        params,
        onProgress,
        true,
      );
    }
    return byConceptUUID ? latestPerConceptUUID(rows, fields) : rows;
  }
}
