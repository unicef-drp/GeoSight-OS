import { expect, Page, test } from '@playwright/test';

/**
 * Data in map popups is shown as text.
 *
 * Indicator value attributes, related table rows and context layer
 * properties can hold any text, including HTML. The popups must show it
 * as text and never add it to the page as HTML.
 *
 * The data is replaced in the API responses, so nothing is written to the
 * database.
 */

const PROJECT = 'demo-geosight-project';
const DATA_URL = `**/api/dashboard/${PROJECT}/data`;
const INDICATOR_LAYER_ID = 305;     // Sample Indicator A
const RELATED_TABLE_LAYER_ID = 307; // Dynamic Layer based on a list of interventions
const RELATED_TABLE_ID = 30;
const GEOJSON_URL = '/popup-text-values-test.geojson';

const HTML_TEXT = '<img src="x" onerror="window.__popupInjected=true"><b class="popup-injected">text</b>';
const HTML_KEY = '<b class="popup-injected">key</b>';

/** Change the dashboard data before the dashboard reads it. */
async function changeDashboard(page: Page, change: (json: any) => void) {
  await page.route(DATA_URL, async route => {
    const response = await route.fetch();
    const json = await response.json();
    change(json);
    await route.fulfill({ response, json });
  });
}

/** The popup shows the HTML as text and has no element made from it. */
async function expectShownAsText(page: Page, text: string) {
  // Chart markers are popups too: take the popup opened by the click.
  const popup = page.locator('.maplibregl-popup.ContextPopup');
  await expect(popup).toContainText(text);
  await expect(popup.locator('.popup-injected')).toHaveCount(0);
  await expect(popup.locator('img')).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__popupInjected)).toBeUndefined();
}

test.describe('Popup shows data as text', () => {

  test('Indicator value attributes', async ({ page }) => {
    await changeDashboard(page, json => {
      const layer = json.indicator_layers.find(layer => layer.id === INDICATOR_LAYER_ID);
      layer.popup_type = 'Simplified';
      layer.data_fields = [
        {
          name: 'context.current.indicator.value', alias: 'Value',
          type: 'string', order: 0, visible: true
        },
        {
          name: 'context.current.indicator.attributes', alias: '',
          type: 'string', order: 1, visible: true
        }
      ];
    });
    await page.route(`**/api/dashboard/${PROJECT}/entity/*/drilldown*`, async route => {
      const response = await route.fetch();
      const json = await response.json();
      Object.values(json.indicators ?? {}).forEach((values: any) => {
        values.forEach(value => {
          value.attributes = { [HTML_KEY]: HTML_TEXT };
        });
      });
      await route.fulfill({ response, json });
    });

    await page.goto(`/project/${PROJECT}`);
    await page.getByRole('button', { name: 'Close' }).click();
    await expect(page.getByLabel('Sample Indicator A')).toBeChecked();
    await page.getByRole('region', { name: 'Map' }).click({ position: { x: 295, y: 359 } });

    await expectShownAsText(page, HTML_TEXT);
    // The attribute name is shown as text too (first letter capitalised).
    await expect(page.locator('.maplibregl-popup.ContextPopup')).toContainText(HTML_KEY);
  });

  test('Related records', async ({ page }) => {
    await changeDashboard(page, json => {
      const layer = json.indicator_layers.find(layer => layer.id === RELATED_TABLE_LAYER_ID);
      layer.raw_data_popup_enable = true;
      layer.raw_data_popup_config = [
        { name: 'Name', alias: 'Name', type: 'string', order: 0, visible: true },
        { name: 'Partner', alias: 'Partner', type: 'string', order: 1, visible: true }
      ];
    });
    await page.route(`**/api/v1/related-tables/${RELATED_TABLE_ID}/geo-data/?*`, async route => {
      const response = await route.fetch();
      const json = await response.json();
      json.results?.forEach(row => {
        row.Name = HTML_TEXT;
      });
      await route.fulfill({ response, json });
    });

    await page.goto(`/project/${PROJECT}`);
    await page.getByRole('button', { name: 'Close' }).click();
    await page.getByText('Dynamic Layer based on a list').click();
    await expect(page.getByLabel('Dynamic Layer based on a list of interventions')).toBeChecked();
    await page.getByRole('region', { name: 'Map' }).click({ position: { x: 303, y: 425 } });
    await page.getByText('Related Records').click();

    await expectShownAsText(page, HTML_TEXT);
  });

  test('Context layer properties', async ({ page }) => {
    await changeDashboard(page, json => {
      json.indicator_layers.forEach(layer => {
        layer.visible_by_default = false;
      });
      const layer = {
        ...json.context_layers[0],
        id: 990001,
        name: 'Popup text test layer',
        layer_type: 'Geojson',
        url: GEOJSON_URL,
        data_fields: [],
        visible_by_default: true
      };
      json.context_layers.forEach(layer => {
        layer.visible_by_default = false;
      });
      json.context_layers.push(layer);
      json.context_layers_structure?.children?.push(layer.id);
    });
    await page.route(`**${GEOJSON_URL}*`, async route => {
      await route.fulfill({
        json: {
          type: 'FeatureCollection',
          features: [{
            type: 'Feature',
            properties: { name: HTML_TEXT },
            geometry: {
              type: 'Polygon',
              coordinates: [[[-170, -80], [170, -80], [170, 80], [-170, 80], [-170, -80]]]
            }
          }]
        }
      });
    });

    await page.goto(`/project/${PROJECT}`);
    await page.getByRole('button', { name: 'Close' }).click();
    // An empty spot outside the country: only the test polygon is there.
    await page.getByRole('region', { name: 'Map' }).click({ position: { x: 300, y: 30 } });

    await expectShownAsText(page, HTML_TEXT);
  });
});
