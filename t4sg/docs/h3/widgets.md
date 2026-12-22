# H3 widgets

## Baseline and data flow

The requested Somalia project is not present in the local database inspected
on 2026-11-29, so a `SCHOOL_COUNT` widget could not be added or observed there.
The only project is `Demo GeoSight Project` (id 53). The local `SCHOOL_COUNT`
indicator (id 372) has H3 data dated 2026-11-06 only: its unfiltered sums at
resolutions 5, 6 and 7 are each 1,248,159. That matches the supplied 2025
student total, not the supplied school total; check the import and indicator
mapping before using it as a baseline. No 2020 or 2025 rows were available for
the requested comparison.

The existing non-H3 generic summary goes through `GenericWidget/ViewSummary`
and `RequestParameter`, then posts its indicator, date, admin level and
geometry filters to `/api/v1/indicators/data/statistic/`. The backend performs
the aggregation. The H3 summary instead independently requests
`/api/v1/indicators/<id>/h3/values/` with the project, reference layer,
primary map resolution and on-screen end date, then aggregates the returned
cell values in the browser. It never uses the map viewport or map-loaded
hexagons. A dated request returns the most recent value at or before that date
for each cell; with no date the endpoint uses the latest date at the requested
resolution. The project clip takes precedence over the layer clip. Cells are
included when their center is covered by the active clip.

## Supported and limitations

- Single-indicator generic summaries (Series: None): sum, min, max, average
  and count of numeric cell values. Missing values are excluded, not treated
  as zero; a real zero is included. Count is the number of cells with a value
  and shows 0 when there are none. Other methods show "No data" for an empty
  set.
- The widget uses the primary map's selected resolution and global end date,
  regardless of a widget's own date configuration. Before the map publishes a
  resolution, the layer default is used (or 7 if absent).
- The configured project area, or otherwise the H3 reference-layer area, is
  applied by the API on every request. Reopen or refresh the project after
  changing its saved area; there is no live project-area change signal here.
- Legacy summary widgets, summary groups, time series charts,
  multiple-indicator summaries, predefined geographic units and active
  interactive geometry filters show `Not available for H3 layers yet`. Those filters cannot safely be interpreted as H3 cells.
- The existing map has a manual resolution selector, not Auto-by-zoom. The
  shared resolution state here follows the primary map only; comparison maps
  may use different resolutions. Part A must integrate its Auto state with the
  widget before the zoom demo can be completed.
- The current API downloads all matching values and clips them on the server.
  Large areas may be slow. If measured performance is inadequate, add a
  backend summary endpoint as a follow-up; do not aggregate only visible cells.

To configure a supported widget, choose a Summary Widget, set Series to None,
select one indicator and an aggregation, and leave geographic units unselected.
With Jan's correct whole-Somalia data loaded, check at every available
resolution that `SCHOOL_COUNT` sums to 2,696 in 2020 and 3,250 in 2025, and
`STUDENT_COUNT` to 876,167 and 1,248,159 respectively. Also check a smaller
configured project area and change the date and resolution.

## Counts and rates

Summing cell-level counts is appropriate only when the cells partition the
counted observations and the import does not duplicate them. Count in the
widget means the number of cells with a numeric value, not the sum of schools.
Rates or percentages should generally not be summed; even an unweighted
average of cell rates may be misleading. A population-weighted rate requires
the corresponding numerator and denominator, summed separately over the same
area, date and resolution, then divided. The current widget does not infer
indicator semantics or compute weighted rates, so configure its aggregation
appropriately and label it clearly.

## Focused tests

From the frontend directory, run `node --test tests/h3-summary.test.cjs`.
The API regression is
`python manage.py test geosight.h3grid.tests.test_areas.H3AreaApiTest.test_widget_values_follow_resolution_date_and_project_area --keepdb`.
It uses synthetic values to cover two resolutions, as-of dates and a changed
project clip; it does not prove Jan's reference totals.