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

import React, { Fragment, useEffect, useRef, useState } from 'react';
import Papa from "papaparse";
import Grid from '@mui/material/Grid';
import CircularProgress from "@mui/material/CircularProgress";
import { SelectWithList } from "../../../../components/Input/SelectWithList";
import { arrayToOptions } from "../../../../utils/main";

/** Rows read after the header of a CSV file, for the column examples. **/
const CSV_EXAMPLE_ROWS = 20

/**
 * Return true if the file is a CSV file.
 * The file extension decides, the same way the importer decides it.
 * @param {File} file The selected file.
 */
export const isCsvFile = (file) => {
  return !!file?.name?.toLowerCase().endsWith('.csv')
}

/**
 * Excel input specified
 * @param {dict} inputSheet Selected sheet name .
 * @param {Function} setInputSheet Set new selected sheet.
 * @param {int} inputHeaderNumber Header number to be checked.
 * @param {Function} inputHeaderRowNumber Set header number.
 * @param {Function} setAttributes Set header number.
 * @param {Function} setFileChanged Set file changed.
 * @param {boolean} allowCsv Also accept a .csv file.
 */
export default function ExcelInput(
  {
    inputSheet, setInputSheet,
    inputHeaderRowNumber, setInputHeaderRowNumber,
    setAttributes,
    setFileChanged,
    allowCsv = false
  }
) {
  const [reading, setReading] = useState(false);
  const [error, setError] = useState(null);
  const [state, setState] = useState({
    sheets: [],
    workbook: null,
    csvFile: null
  });
  const { sheets, workbook, csvFile } = state

  // The file that is selected now, to ignore a slower read of an older one.
  const selectedFile = useRef(null);

  /** Update row attributes **/
  const updateAttributes = () => {
    if (workbook) {
      const array = XLSX.utils.sheet_to_json(workbook.Sheets[inputSheet], {
        header: 1,
        defval: '',
        blankrows: true,
        raw: false
      });

      // Change the options
      setAttributes(arrayToOptions(array.slice(inputHeaderRowNumber - 1)))
    }
  }

  // Save reference layer and level when changed
  useEffect(
    () => {
      updateAttributes()
    }, [workbook, inputSheet, inputHeaderRowNumber]
  )

  // Read the columns of a CSV file.
  // Only the header and a few rows after it are read, so a big file
  // does not have to be parsed in the browser.
  useEffect(
    () => {
      if (!csvFile) {
        return
      }
      let ignore = false
      const headerRowNumber = Math.max(parseInt(inputHeaderRowNumber) || 1, 1)
      const failed = (message) => {
        if (!ignore) {
          setAttributes([])
          setError(message)
          setReading(false)
        }
      }
      setReading(true)
      setError(null)
      Papa.parse(csvFile, {
        // The importer reads comma-separated files, so do not guess here.
        delimiter: ',',
        // Blank lines count as rows, the same way the importer counts them.
        skipEmptyLines: false,
        preview: headerRowNumber + CSV_EXAMPLE_ROWS,
        complete: (results) => {
          if (ignore) {
            return
          }
          // Papa Parse adds an empty row for the line break at the end of
          // the file. The importer does not, so drop it.
          const parsed = results.data
          const last = parsed[parsed.length - 1]
          if (last && last.length === 1 && last[0] === '') {
            parsed.pop()
          }
          const rows = parsed.slice(headerRowNumber - 1)
          if (!rows.length) {
            failed(`The file has no header at row ${headerRowNumber}.`)
            return
          }
          const header = rows[0]
          if (header.length === 1 && /[;\t]/.test(header[0])) {
            failed('The file is not comma-separated.')
            return
          }
          setAttributes(arrayToOptions(rows))
          // Papa Parse still returns rows for a file with broken quotes.
          // Say so here, because the importer will reject that file.
          const problem = results.errors[0]
          if (problem) {
            setError(
              `The file may not be valid CSV: ${problem.message}` +
              (Number.isInteger(problem.row) ? ` (row ${problem.row + 1}).` : '.')
            )
          }
          setReading(false)
        },
        error: () => {
          failed('The file can not be read.')
        }
      })
      // A newer file or header row makes this result outdated.
      return () => {
        ignore = true
      }
    }, [csvFile, inputHeaderRowNumber]
  )


  // When file changed
  const fileChanged = (evt) => {
    // Read excel
    setReading(true)
    setTimeout(function () {
      const file = evt.target.files[0];
      selectedFile.current = file
      setFileChanged(file)
      setError(null)
      if (!file) {
        setState({
          sheets: [],
          workbook: null,
          csvFile: null
        })
        setInputSheet(null)
        setAttributes([])
        setReading(false)
      } else if (allowCsv && isCsvFile(file)) {
        // A CSV file has no sheets. Its columns are read by the effect.
        // Until then there are no columns, so the form is not ready.
        setAttributes([])
        setState({
          sheets: [],
          workbook: null,
          csvFile: file
        })
        setInputSheet('')
      } else {
        const fr = new FileReader();
        fr.onload = function () {
          // Another file was selected while this one was being read.
          if (selectedFile.current !== file) {
            return
          }
          const workbook = XLSX.read(fr.result, {
            type: 'binary'
          });

          const sheetsOptions = []
          workbook.Workbook.Sheets.map(sheet => {
            if (sheet.Hidden === 0) {
              sheetsOptions.push(sheet.name)
            }
          })

          // Set all states
          setState({
            sheets: sheetsOptions,
            workbook: workbook,
            csvFile: null
          })
          setInputSheet(sheetsOptions[0])
          setReading(false)
        }
        fr.readAsBinaryString(file)
      }
    }, 200)
  }

  return (
    <Grid container spacing={2}>
      <Grid item xs={6}>
        <div className="BasicFormSection">
          <label className="form-label required" htmlFor="group">
            {allowCsv ? 'Excel or CSV file' : 'Excel file'}
            {
              reading ?
                <Fragment>&nbsp;<CircularProgress size={10}/></Fragment> : null
            }
          </label>
          <input
            type="file" accept={allowCsv ? '.xlsx,.xls,.csv' : '.xlsx,.xls'}
            onChange={fileChanged}/>
          {
            error ? <div className='error'>{error}</div> : null
          }
        </div>
      </Grid>
      {
        csvFile ? null :
          <Grid item xs={3}>
            <div className="BasicFormSection">
              <label className="form-label required" htmlFor="group">
                Sheet name
              </label>
              <SelectWithList
                list={sheets}
                value={inputSheet}
                onChange={evt => setInputSheet(evt.value)}/>
            </div>
          </Grid>
      }
      <Grid item xs={3}>
        <div className="BasicFormSection">
          <label className="form-label required" htmlFor="group">
            Row number of the header
          </label>
          <input
            type='number'
            min={1}
            value={inputHeaderRowNumber}
            onChange={evt => setInputHeaderRowNumber(parseInt(evt.target.value))}/>
        </div>
      </Grid>
    </Grid>
  )
}