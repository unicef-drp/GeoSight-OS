const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");
const typescript = require("typescript");

function load(source, imports = {}) {
  const file = path.join(__dirname, "..", "src", source);
  const compiled = typescript.transpileModule(fs.readFileSync(file, "utf8"), {
    compilerOptions: {
      module: typescript.ModuleKind.CommonJS,
      jsx: typescript.JsxEmit.React,
    },
  });
  const exports = {};
  vm.runInNewContext(compiled.outputText, {
    exports,
    require: (name) => imports[name] || {},
    URLSearchParams,
  });
  return exports;
}

const definition = {
  SeriesDataType: { PREDEFINED: "Predefined list", SYNC: "Sync with the current map" },
  SeriesTypeNone: "None",
  WidgetLayerUsed: { INDICATOR: "Indicator", INDICATOR_LAYER: "Indicator Layer" },
  WidgetType: { GENERIC_SUMMARY_WIDGET: "GenericSummaryWidget" },
};

test("H3 summaries ignore no-data, preserve zero and support all operations", () => {
  const { aggregateH3Values } = load("components/Widget/GenericWidget/H3Summary.tsx");
  const rows = [null, "", "  ", "invalid", 0, "2", 4].map((value) => ({ value }));
  for (const [method, expected] of [["SUM", 6], ["MIN", 0], ["MAX", 4], ["AVG", 2], ["COUNT", 3]]) {
    assert.equal(aggregateH3Values(method, rows), expected);
  }
  assert.equal(aggregateH3Values("AVG", [{ value: null }]), null);
  assert.equal(aggregateH3Values("MAX", Array.from({ length: 150000 }, () => ({ value: 1 }))), 1);
  assert.throws(() => aggregateH3Values("COUNT_UNIQUE", rows));
});

test("widget requests the primary map resolution, date, and project independently", () => {
  let state = {
    dashboard: { data: { id: 12, referenceLayer: { identifier: "som", h3_config: { default_resolution: 5 } } } },
    map: { indicatorLayers: [], referenceLayers: [] },
    selectedGlobalTime: { max: "2025-12-31T00:00:00Z" },
    h3Resolution: { projectId: 12, referenceLayerId: "som", resolution: 7 },
    filteredGeometries: null,
  };
  const requests = [];
  const statuses = [];
  const react = {
    default: { createElement: () => null },
    useMemo: (callback) => callback(),
    useEffect: (callback) => callback(),
    useState: (initial) => [initial, (value) => statuses.push(value)],
  };
  const summary = load("components/Widget/GenericWidget/H3Summary.tsx", {
    react,
    "react-redux": { useSelector: (selector) => selector(state) },
    "../../../utils/Request": { default: { get: (url) => {
      requests.push(url);
      return { then: () => ({ catch: () => {} }) };
    } } },
    "../../../utils/urls": { apiUrl: () => "/api/v1/" },
    "../Definition": definition,
  });
  const widget = {
    type: "GenericSummaryWidget",
    config: {
      seriesType: "None", indicatorsType: "Predefined list",
      indicators: [{ id: 42 }], aggregation: { method: "SUM" },
    },
  };
  summary.default({ widget });
  let url = new URL(requests.pop(), "http://localhost");
  assert.equal(url.pathname, "/api/v1/indicators/42/h3/values/");
  assert.equal(url.searchParams.get("resolution"), "7");
  assert.equal(url.searchParams.get("date"), "2025-12-31");
  assert.equal(url.searchParams.get("project"), "12");
  assert.equal(url.searchParams.get("reference_layer"), "som");
  assert.equal(url.searchParams.has("bbox"), false);

  state = { ...state, selectedGlobalTime: { max: "2020-12-31" }, h3Resolution: { ...state.h3Resolution, resolution: 5 } };
  summary.default({ widget });
  url = new URL(requests.pop(), "http://localhost");
  assert.equal(url.searchParams.get("resolution"), "5");
  assert.equal(url.searchParams.get("date"), "2020-12-31");

  state = { ...state, filteredGeometries: ["some-admin-unit"] };
  summary.default({ widget });
  assert.equal(requests.length, 0);
  assert.equal(statuses.at(-1).error, "Not available for H3 layers yet");
});

test("primary map resolution state can be updated and cleared", () => {
  const reducer = load("store/dashboard/reducers/h3Resolution.ts");
  const resolution = { projectId: 12, referenceLayerId: "som", resolution: 7 };
  assert.equal(reducer.default(null, { type: reducer.H3_RESOLUTION_CHANGED, payload: resolution }), resolution);
  assert.equal(reducer.default(resolution, { type: reducer.H3_RESOLUTION_CHANGED }), null);
});