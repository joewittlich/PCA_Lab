// Day-load profile for module 3. Same sine and 70/30 mix as load.js.
// Arrival scale comes from GET /fault (arrival_scale). Missing or unset means 1 (quiet).
// The executor rate is fixed at start, so the busy scale is a higher keep probability
// under a ceiling of SCALE_MAX, not a second constant-arrival-rate.
import http from 'k6/http';
import { check } from 'k6';

const TARGET = __ENV.TARGET || 'http://localhost:8000';
const DURATION = __ENV.LOAD_DURATION || '10m';
const RPS = parseInt(__ENV.LOAD_RPS || '20', 10);
const WAVE = parseFloat(__ENV.LOAD_WAVE_PERIOD_S || '300');
const SCALE_MAX = 4;
const DEFAULT_TIMEOUT = '60s';

let faultCache = { client_retries: 0, timeout_ms: 0, arrival_scale: 1 };
let faultFetchedAt = 0;

function currentFaults() {
  const now = Date.now();
  if (now - faultFetchedAt < 5000) return faultCache;
  faultFetchedAt = now;
  const res = http.get(`${TARGET}/fault`, { tags: { name: 'fault-state' }, timeout: '2s' });
  if (res.status === 200) {
    try {
      const body = res.json();
      const scale = Number(body.arrival_scale);
      faultCache = {
        client_retries: Number(body.client_retries || 0),
        timeout_ms: Number(body.timeout_ms || 0),
        arrival_scale: Number.isFinite(scale) && scale > 0 ? scale : 1,
      };
    } catch (_err) {
      // Keep the previous snapshot. A bad read should not stop the load.
    }
  }
  return faultCache;
}

function arrivalScale(faults) {
  const raw = Number(faults.arrival_scale);
  if (!Number.isFinite(raw)) return 1;
  return Math.max(1, Math.min(SCALE_MAX, raw));
}

function requestTimeout(faults) {
  if (faults.timeout_ms > 0) return `${Math.round(faults.timeout_ms + 500)}ms`;
  return DEFAULT_TIMEOUT;
}

function send(url, name, timeout) {
  return http.get(url, { tags: { name }, timeout });
}

export const options = {
  scenarios: {
    steady: {
      executor: 'constant-arrival-rate',
      rate: RPS * 2 * SCALE_MAX,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 50,
      maxVUs: 400,
    },
  },
  thresholds: {},
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
};

const start = Date.now();

export default function () {
  const faults = currentFaults();
  const t = (Date.now() - start) / 1000;
  const keep = (0.5 + 0.25 * Math.sin((2 * Math.PI * t) / WAVE)) * (arrivalScale(faults) / SCALE_MAX);
  if (Math.random() > keep) return;

  const timeout = requestTimeout(faults);
  const r = Math.random();
  let url;
  let name;
  if (r < 0.7) {
    name = 'items';
    url = `${TARGET}/api/items`;
  } else {
    name = 'work';
    const n = 1000 + Math.floor(Math.random() * 3000);
    url = `${TARGET}/api/work?n=${n}`;
  }
  let res = send(url, name, timeout);
  const extra = Math.max(0, Math.min(2, faults.client_retries || 0));
  for (let i = 0; i < extra && (res.status === 0 || res.status >= 500); i++) {
    res = send(url, name, timeout);
  }
  check(res, { 'status is 2xx': (x) => x.status >= 200 && x.status < 300 });
}
