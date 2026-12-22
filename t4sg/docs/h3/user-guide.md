# Mapping H3 data in GeoSight

How to put H3 data on a GeoSight map: create an H3 layer, import the data, read the errors, and view the map.

## 1. Create an H3 layer

1. Go to the Django admin (`/en-us/django-admin/`).
2. Open H3 Grid › H3 reference layers › Add.
3. Fill in:
   - Name, for example `Somalia H3`.
   - Default resolution, Min resolution and Max resolution. These should cover the resolutions in your file (for example 5 to 7).
4. Click Save.

## 2. Import the data

Data comes in from a spreadsheet file or from a JSON API. Both use the same import form and the same H3 layer, date and column settings.

Each record needs an H3 ID and a value. It can also carry an indicator shortcode and a date. For example (`geosight/h3grid/tests/data/somalia_format_sample.csv`):

| H3ID | indicator | value | date |
|---|---|---|---|
| 8752c8454ffffff | SCHOOL_COUNT | 1 | 2020-01-01 |
| 8752c8454ffffff | STUDENT_COUNT | 137 | 2020-01-01 |

Before you import, make sure each indicator in the data exists (Admin › Indicators › Create). The shortcode must match the data, for example `SCHOOL_COUNT`.

### From a file (Excel or CSV)

The importer reads `.xlsx`, `.xls` and `.csv` files. A CSV file must be:

- Comma-separated. A file that uses semicolons or tabs is rejected.
- Saved as UTF-8. In Excel, choose Save As › CSV UTF-8 (Comma delimited).

CSV values are read as text exactly as written, so set the date format to match the file (for example `Date (YYYY-MM-DD)` for `2020-01-01`).

1. Go to Admin › Data Management › Import Data.
2. General: choose Indicator Value and Excel Long Format.
3. Reference Layer & Time:
   - Reference Layer: choose your H3 layer. H3 layers show "Spatial index: H3" under the name.
   - Admin Level and Type of Geo Code are hidden for H3 layers. The resolution comes from each H3 ID.
   - Date Time Setting: use Selected Date for one date, or Data-Driven Date with your date column (for example `date`, format `Date (YYYY-MM-DD)`).
4. Attributes:
   - Excel or CSV file: upload your file.
   - Sheet name: choose the sheet with the data. A CSV file has no sheets, so this is not shown for one.
   - Row number of the header: the row with the column names, normally 1.
   - H3 ID Column: picked automatically if the column is called H3ID, h3_id, h3_index or h3 (any case). Otherwise choose it.
   - Indicator: Selected Indicator for one indicator, or Data-Driven Indicator Column with your indicator column (for example `indicator`).
   - Value Column: your value column.
5. Click Submit. This opens the import log.
6. When the status is Success, click See the data, select all rows, and click Save.

### From an API

The API must return JSON with the records in a list under a key. For example (`h3-demo/somalia-api.json`, where the key is `data`):

```json
{
  "data": [
    { "H3ID": "857a1c73fffffff", "indicator": "STUDENT_COUNT", "value": 122110, "date": "2025-01-01" },
    { "H3ID": "857a1c77fffffff", "indicator": "STUDENT_COUNT", "value": 75793, "date": "2025-01-01" }
  ]
}
```

1. Go to Admin › Data Management › Import Data.
2. General: choose Indicator Value and API With Geography Long Format.
3. Reference Layer & Time: the same as for a file. Come back to a Data-Driven Date after step 4, because the date field can only be chosen once the fields are loaded.
4. Attributes:
   - API Url of the data: paste the URL.
   - Key for the list features: click the box. A window shows the API response. Click Key for the list features at the top of the window, click the highlighted `[` that opens your list, and click Apply. The box now holds the key (for example `data`) and the fields of the records are loaded.
   - H3 ID Column: picked automatically if the field is called H3ID, h3_id, h3_index or h3 (any case). Otherwise choose it.
   - Indicator: Selected Indicator for one indicator, or Data-Driven Indicator Column with your indicator field (for example `indicator`).
   - Value Column: your value field.
5. Click Submit. This opens the import log.
6. When the status is Success, click See the data, select all rows, and click Save.

Limits of the API import:

- The list must sit under a key. A response that is only a list (`[ ... ]`) cannot be imported.
- The URL must work without a login, from both your browser (which loads the preview) and the GeoSight server (which runs the import).
- The fields offered are read from the first record. A field that is empty, `0` or `false` in the first record is not offered.
- A field inside another object is offered with a dot, for example `properties.H3ID`. Choose it as the H3 ID Column yourself.

## 3. Read the errors

Records with a bad H3 ID are not saved. Every other record is.

- The import log lists each bad record with its row number, the value and the reason, for example:
  `Row 4, value "not-an-h3-id": Invalid H3 id`
- For a file, row numbers match the file when the header is in row 1 and there are no blank rows above the bad row.
- A CSV file that is not UTF-8, is not comma-separated, or has broken quotes fails as a whole with a message that says so. Nothing is saved.
- For an API, the first record in the list is Row 2, the second is Row 3, and so on. The last record of `h3-demo/somalia-api.json` is bad on purpose and is reported as `Row 903, value "85zzzzzzfffffff": Invalid H3 id`.
- In See the data, bad records have the status Error and the same reason.

Fix the bad records at the source and import again. Records that were already saved are updated, not duplicated.

## 4. View the map

1. Go to Admin › Project › Create.
2. General:
   - View: choose your H3 layer. The form shows its H3 settings, for example "Default resolution 7, range 5-7".
   - Name: for example `Somalia H3 Test`.
3. Indicators: click Add Indicator, select your indicator (for example School Count), and click Update Selection.
4. Indicator Layers: click Add Indicator Layer › Single Indicator Layer, select the indicator, and click Apply Selections.
5. Click Save, then open the project.

The hexagons are drawn from the H3 IDs. Use H3 resolution at the top of the map to switch between the resolutions in your data.
