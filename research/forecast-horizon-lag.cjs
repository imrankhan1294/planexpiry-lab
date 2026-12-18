/*
When a 24-hour demand band is learning from yesterday
=====================================================
For a capacity planner, a narrow interval is useful only if it still covers
demand. This experiment isolates how a known hour-of-day scale, delayed labels
and a change in the error process affect that tradeoff.

Run (Node.js 20+, no dependencies; tested on 24.24.0):
  node research/forecast-horizon-lag.cjs --self-test
  node research/forecast-horizon-lag.cjs > intervals.csv

All methods use the same fixed seasonal point forecast. Errors are simulated
with AR(1) innovations and paired across three scenarios and 32 fresh seeds
(10001–10032). At hour 432, volatility either stays seasonal, jumps 2.3×,
or reverses the day/night pattern. The calculator sees outcomes eight hours
after target time: a forecast made for hour t at lead h can calibrate with
outcomes through t-h-8 only. Test targets are identical for every lead.

The baselines are a frozen raw residual quantile and a rolling raw residual
quantile (96 resolved forecasts). The third method uses the same rolling
window, but divides residuals by a fixed, pre-specified hour-of-day scale
before calibration and multiplies the quantile by the target hour's scale.
All use the ceil(0.9(n+1)) rank, with no test-label tuning. Interval score is
width plus 20 times the amount outside the interval (lower is better).

Selected 24-hour results. Each first-day row has 768 forecasts per method;
each later row has 8,448. Coverage %, with mean width in parentheses:

Scenario, slice         Frozen          Rolling raw     Rolling hour-scaled
Seasonal, later         88.97 (7.55)    90.52 (8.15)    89.87 (6.48)
Surprise, first day     66.02 (7.55)    66.41 (7.92)    53.52 (6.50)
Surprise, later         67.61 (7.55)    86.84 (16.66)   84.39 (13.47)
Reversal, later         89.45 (7.55)    90.13 (8.07)    85.67 (16.11)

The scale-aware interval is about 20% narrower than rolling raw in the stable
later slice. That does not make it a safe default: after the clock pattern
reverses it is almost twice as wide and still covers fewer targets. During an
unannounced jump, even the rolling raw baseline misses the nominal 90% target.
Before enough updated labels arrive, don't treat narrow bands as evidence
that capacity risk is unchanged. These are synthetic stress cases; the hour
scale is exact in the stable generator by design. The dependent time series
does not support an exchangeability guarantee or a joint coverage claim.

Recent context: Wang & Hyndman, Online conformal inference for multi-step
time series forecasting, https://otext.robjhyndman.com/publications/cpts.html
This fixture examines the same practical delayed-feedback issue but does not
implement AcMCP or reproduce that paper's results.
*/
'use strict';
const assert = require('node:assert/strict');
const HS = [1, 6, 24], N = 720, START = 240, SHIFT = 432, W = 96, LAG = 8;
const modes = ['seasonal', 'surprise', 'reversal'];
const methods = ['frozen', 'rolling', 'hourScaled'];
const scale = t => t % 24 >= 8 && t % 24 < 20 ? 2.5 : 0.7;
const center = t => 55 + 14 * Math.sin(2 * Math.PI * (t - 6) / 24);
function series(seed, mode) {
  let state = seed >>> 0, shock = 0;
  const u = () => ((state = (Math.imul(state, 1664525) + 1013904223) >>> 0) + 0.5) / 4294967296;
  return Array.from({length:N+24}, (_,t) => {
    const z = Math.sqrt(-2 * Math.log(u())) * Math.cos(2 * Math.PI * u());
    shock = 0.55 * shock + z;
    const s = t < SHIFT || mode === 'seasonal' ? scale(t)
      : mode === 'surprise' ? 2.3 * scale(t) : 3.2 - scale(t);
    return center(t) + s * shock;
  });
}
const lastKnown = (origin, h) => origin - h - LAG;
function scores(y, origin, h, method) {
  const last = lastKnown(method === 'frozen' ? START : origin, h);
  const first = method === 'frozen' ? 0 : Math.max(0, last - W + 1);
  const out = [];
  for (let i=first;i<=last;i++) {
    const t=i+h;
    const s=method === 'hourScaled' ? scale(t) : 1;
    out.push(Math.abs(y[t]-center(t))/s);
  }
  return out;
}
function q90(values) {
  const copy = values.slice().sort((a,b)=>a-b);
  const k = Math.ceil(0.9 * (copy.length + 1));
  return k > copy.length ? Infinity : copy[k-1];
}
function interval(y, origin, h, method) {
  const t=origin+h;
  return q90(scores(y, origin, h, method)) * (method === 'hourScaled' ? scale(t) : 1);
}
function run() {
  const rows = new Map();
  for (const mode of modes) for (let seed=10001;seed<=10032;seed++) {
    const y=series(seed,mode);
    for (const h of HS) for (let t=SHIFT;t<N;t++) {
      const origin=t-h;
      const slice=t<SHIFT+24 ? 'first-day' : 'later';
      const err=Math.abs(y[t]-center(t));
      for (const method of methods) {
        const half=interval(y,origin,h,method);
        const key=[mode,h,slice,method].join(',');
        const a=rows.get(key)||[0,0,0,0];
        a[0]++; a[1]+=Number(err<=half); a[2]+=2*half; a[3]+=2*half+20*Math.max(0,err-half);
        rows.set(key,a);
      }
    }
  }
  return rows;
}
function report(rows) {
  const lines=['scenario,horizon_hours,slice,method,n,hits,coverage_pct,mean_width,mean_interval_score'];
  for (const [key,[n,hits,width,score]] of [...rows].sort(([a],[b])=>a<b?-1:a>b?1:0)) {
    lines.push([key,n,hits,(100*hits/n).toFixed(2),(width/n).toFixed(4),(score/n).toFixed(4)].join(','));
  }
  return lines.join('\n');
}
function selfTest() {
  assert.equal(lastKnown(400,24),368);
  assert.equal(lastKnown(400,1),391);
  assert.equal(q90(Array.from({length:19},(_,i)=>19-i)),18);
  assert.equal(q90([1,2,3]),Infinity);
  const y=series(10001,'surprise'), alt=y.slice();
  for(let t=401-LAG;t<alt.length;t++) alt[t]+=10000;
  for(const h of HS) for(const m of methods) assert.equal(interval(y,400,h,m),interval(alt,400,h,m));
  const z=y.slice(); z[400-LAG]+=1e6;
  assert.notDeepEqual(scores(y,400,24,'rolling'),scores(z,400,24,'rolling'));
  assert.deepEqual(series(42,'reversal'),series(42,'reversal'));
  assert.deepEqual(series(42,'surprise').slice(0,SHIFT),series(42,'reversal').slice(0,SHIFT));
  assert.equal(scores(y,400,6,'rolling').length,W);
  const results=run();
  assert.equal(results.size,54);
  for(const [key,[n,hits,w,s]] of results) {
    assert.equal(n,key.includes('first-day')?32*24:32*(N-SHIFT-24));
    assert.ok(hits>=0 && hits<=n && Number.isFinite(w) && s>=w);
  }
  console.log('Passed horizon, quantile, no-lookahead, boundary, pairing and metric checks.');
}
if (process.argv.includes('--self-test')) selfTest();
else console.log(report(run()));
