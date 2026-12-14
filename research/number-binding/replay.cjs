"use strict";
// Synthetic reporting fixture. No input files, dependencies, service or model calls.
const fields = ["metric", "site", "window", "unit", "comparison", "claimType"];
const panels = [
  {
    label: "design/warehouse",
    evidence: {ref:"wh-06", value:12, metric:"late_orders", site:"north", window:"week_06", unit:"orders", comparison:"week_05", claimType:"observed_delta"},
    alternate:["returned_orders","south","week_07","percent","year_ago","caused_by_staffing"]
  },
  {
    label: "transfer/clinic",
    evidence: {ref:"cl-17", value:-4, metric:"missed_visits", site:"east", window:"week_17", unit:"visits", comparison:"week_16", claimType:"observed_delta"},
    alternate:["late_arrivals","west","week_18","percentage_points","target","forecast"]
  }
];

function numeric(check, evidence) {
  return evidence.some(row => row.value === check.value);
}
function sourceNumeric(check, evidence) {
  return evidence.some(row => row.ref === check.ref && row.value === check.value);
}
function typed(check, evidence) {
  if (!Number.isFinite(check.value) || typeof check.ref !== "string" || !check.ref ||
      !fields.every(key => typeof check[key] === "string" && check[key])) return false;
  const rows = evidence.filter(row => row.ref === check.ref);
  if (rows.length !== 1) return false; // Do not resolve ambiguous references by picking a row.
  return rows[0].value === check.value && fields.every(key => rows[0][key] === check[key]);
}
function render(check, evidence) {
  if (!typed(check,evidence) || check.claimType !== "observed_delta") {
    return "No verified change is available.";
  }
  const direction = check.value === 0 ? "was unchanged" :
    (check.value < 0 ? "fell by " : "rose by ") + Math.abs(check.value) + " " + check.unit;
  return check.metric.replaceAll("_"," ") + " at " + check.site + " " + direction +
    " in " + check.window.replaceAll("_"," ") + " compared with " +
    check.comparison.replaceAll("_"," ") + ".";
}
function replay(panel) {
  const counts = {cases:0, supported:0, number_only:[0,0], source_and_number:[0,0], typed:[0,0]};
  for (let mask = 0; mask < 2 ** fields.length; mask++) {
    const candidate = {...panel.evidence};
    fields.forEach((key,i) => { if (mask & (1 << i)) candidate[key] = panel.alternate[i]; });
    const expected = mask === 0;
    counts.cases++;
    counts.supported += Number(expected);
    for (const [key, verify] of [["number_only",numeric],["source_and_number",sourceNumeric],["typed",typed]]) {
      if (verify(candidate,[panel.evidence])) counts[key][expected ? 0 : 1]++;
    }
  }
  return {panel:panel.label,...counts};
}
function selfTest() {
  function ok(value, label) { if (!value) throw new Error(label); }
  for (const panel of panels) {
    const row = panel.evidence;
    ok(typed({...row},[row]),"exact match");
    ok(render(row,[row]).includes(row.value < 0 ? "fell by " : "rose by "),"signed rendering");
    ok(render({...row,claimType:"forecast"},[row]) === "No verified change is available.","unsafe claim withheld");
    ok(!typed({...row,value:row.value+1},[row]),"wrong value");
    ok(!typed({...row,ref:"missing"},[row]),"missing ref");
    ok(!typed(row,[]),"missing evidence");
    ok(!typed(row,[row,{...row,metric:"another"}]),"ambiguous reference");
    ok(!typed({...row,unit:undefined},[row]),"missing unit");
    const {window,...incomplete} = row;
    ok(!typed(incomplete,[incomplete]),"matching missing fields");
    for (const key of fields) ok(!typed({...row,[key]:"different"},[row]),"single-field change: "+key);
    // Different rows carry the number and scope; neither can establish the whole assertion.
    ok(!typed(row,[{...row,site:"another"},{...row,ref:"different"}]),"do not combine rows");
  }
  for (const result of panels.map(replay)) {
    ok(result.cases === 64 && result.supported === 1,"fixture size");
    ok(String(result.number_only)==="1,63" && String(result.source_and_number)==="1,63","baseline");
    ok(String(result.typed)==="1,0","typed");
  }
  return "Tests passed: exact, single-field, missing and ambiguous evidence, no cross-row joins, both matrices.";
}
if (typeof require !== "undefined" && require.main === module) {
  console.log(process.argv.includes("--self-test") ? selfTest() : JSON.stringify(panels.map(replay),null,2));
}
