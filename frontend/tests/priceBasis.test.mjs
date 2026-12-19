import test from "node:test";
import assert from "node:assert/strict";
import { matchesPrice, distinctInputs } from "../src/lib/priceBasis.ts";
import { marketFilters, withMarketFilter } from "../src/utils/marketFilters.ts";

const quote = { latest_session: "2026-12-16", close: 326.57, data_version: "v16" };

test("a different session, price or published snapshot prevents a price comparison", () => {
  assert.equal(matchesPrice(quote, { ...quote, close: 326.57000001 }), true);
  for (const field of [
    { latest_session: "2026-12-18" }, { close: 337.76 }, { data_version: "v18" },
    { latest_session: null }, { close: null }, { close: Number.NaN },
  ]) {
    assert.equal(matchesPrice(quote, { ...quote, ...field }), false);
  }
});

test("models sharing an input show it once, while a second session or version stays visible", () => {
  const row = { input_session: "2026-12-16", reference_close: 326.57, data_version: "v16" };
  const inputs = distinctInputs([row, { ...row }, { ...row, data_version: "v17" },
    { input_session: "2026-12-18", reference_close: 337.76, data_version: "v18" }]);
  assert.deepEqual(inputs.map(input => matchesPrice(quote, input)), [true, false, false]);
  assert.deepEqual(inputs.map(input => input.close), [326.57, 326.57, 337.76]);
});

test("returning to a chart URL restores range, bar interval, symbol and comparison", () => {
  const initial = new URLSearchParams("symbol=FPT&compare=AAPL&compare=MSFT");
  const saved = withMarketFilter(withMarketFilter(initial, "range", "1M"), "bar", "1w");
  const restored = new URLSearchParams(saved.toString());
  assert.deepEqual(marketFilters(restored), { range: "1M", barInterval: "1w" });
  assert.equal(restored.get("symbol"), "FPT");
  assert.deepEqual(restored.getAll("compare"), ["AAPL", "MSFT"]);
  assert.deepEqual(marketFilters(initial), { range: "1Y", barInterval: "1d" });
  assert.deepEqual(marketFilters(new URLSearchParams("range=unknown&bar=1hr")), marketFilters(initial));
});
