const { test } = require("node:test");
const assert = require("node:assert/strict");
test("example pass", () => assert.equal(2 + 2, 4));
test("example array", () => assert.deepEqual([1, 2].map(x => x * 2), [2, 4]));
