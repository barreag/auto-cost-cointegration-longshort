// Offline cross-check of embedded browser math against the Python exports.
// Run with node tests/check_steel_viewer.js from the project root.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const html = fs.readFileSync("results/steel.html", "utf8");
const elements = {};
const document = {
  getElementById(id) {
    return elements[id] ??= {value: 0, selectedIndex: 1};
  },
};
const context = {document};
vm.runInNewContext(html.split("<script>")[1].split("</script>")[0], context);

function csv(name) {
  const [header, ...rows] = fs.readFileSync("results/steel_" + name + ".csv", "utf8").trim().split("\n");
  const keys = header.split(",");
  return rows.map(row => Object.fromEntries(row.split(",").map((x,i) => [keys[i], x])));
}
function near(a, b) {
  assert.ok(Math.abs(a-b) < 1e-8, a + " vs " + b);
}
const history = vm.runInNewContext("historyRows", context);
for (const r of csv("grid")) {
  const params = {w:1, v:1, r:+r.credit, u:+r.usd_share, bps:+r.carry_bps};
  const cover = [+r.long, +r.short, +r.fx];
  const metrics = context.risk(history.map(row => context.calculate(row,cover,params)));
  near(metrics[0], r.test_rmse);
  near(metrics[1], r.test_p95);
  near(metrics[3], r.test_worst);
}
for (const [id, value] of Object.entries({budget:100,w:20,r:10,u:50,v:100,bps:25,l:100,k:0,h:100})) {
  elements[id].value = value;
}
context.update();
assert.match(elements.chart.innerHTML, /1.68%/);
assert.match(elements.result.textContent, /R\$1.68m/);
elements.v.value = 70;
context.update();
assert.match(elements.sizing.textContent, /exceeds actual volume/);
assert.match(elements.result.textContent, /R\$1.03m/);
console.log("Viewer and Python agree for all fixed policies.");
