import test from "node:test";
import assert from "node:assert/strict";
import { publishedSymbols } from "../src/lib/publication.ts";

const universe = ["AR", "AAPL", "HNG", "NO_VERSION"];
const report = {
  enabled: true, head: "current", batch: { id: "current", committed: "2026-12-18" },
  members: [
    { symbol: "AR", decision: "FAIL", version: "old" },
    { symbol: "HNG", decision: "WARNING", version: "v1" },
    { symbol: "AAPL", decision: "PASS", version: "v2" },
    { symbol: "NO_VERSION", decision: "PASS" },
    { symbol: "NOT_CONFIGURED", decision: "PASS", version: "v3" },
  ],
};

test("only approved configured symbols with a published version are selectable", () => {
  assert.deepEqual(publishedSymbols(universe, report), ["AAPL", "HNG"]);
  assert.deepEqual(publishedSymbols(universe, { ...report, members: [] }), []);
});
test("a pending run cannot replace the committed head or race a newer release", () => {
  const pending = { ...report, batch: { id: "next" } };
  assert.equal(publishedSymbols(universe, pending), undefined);
  assert.deepEqual(publishedSymbols(universe, pending, report), ["AAPL", "HNG"]);
  assert.equal(publishedSymbols(universe, pending, { ...report, head: "next" }), undefined);
  assert.equal(publishedSymbols(universe, { ...report, batch: { id: "current" } }), undefined);
});
test("distinguish legacy mode from missing catalog responses", () => {
  assert.deepEqual(publishedSymbols(universe, { enabled: false }), universe);
  assert.deepEqual(publishedSymbols(universe, { enabled: true, head: null }), universe);
  assert.equal(publishedSymbols(universe), undefined);
  assert.equal(publishedSymbols(universe, { enabled: true }), undefined);
});
