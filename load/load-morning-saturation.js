// Module 5: slow saturation and partial recovery.
// Set LOAD_SCRIPT=/scripts/load-morning-saturation.js for this run.
import http from 'k6/http';
import { check } from 'k6';
import { profileSeconds } from './profile-clock.js';

const CATALOG = __ENV.CATALOG_URL || 'http://catalog:8000';
const CHECKOUT = __ENV.CHECKOUT_URL || 'http://checkout:8000';
const DURATION = __ENV.LOAD_DURATION || '90m';
const BASE_RPS = parseInt(__ENV.LOAD_RPS || '20', 10);

export const options = {
  scenarios: {
    saturation: {
      executor: 'constant-arrival-rate',
      rate: BASE_RPS * 5,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 30,
      maxVUs: 300,
    },
  },
  thresholds: {},
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
};

function targetAt(elapsedMinutes) {
  if (elapsedMinutes < 10) return BASE_RPS * 0.5;
  if (elapsedMinutes < 22) return BASE_RPS * (0.5 + (elapsedMinutes - 10) / 12);
  if (elapsedMinutes < 34) return BASE_RPS * (1.0 + (elapsedMinutes - 22) / 12 * 2.5);
  if (elapsedMinutes < 46) return BASE_RPS * 3.5;
  if (elapsedMinutes < 58) return BASE_RPS * (3.5 - (elapsedMinutes - 46) / 12 * 2.0);
  return BASE_RPS * 1.5;
}

export default function () {
  const elapsedMinutes = profileSeconds() / 60;
  const upper = BASE_RPS * 5;
  const keep = Math.min(1, targetAt(elapsedMinutes) / upper);
  if (Math.random() > keep) return;

  const stressed = elapsedMinutes >= 22;
  const roll = Math.random();
  const opts = { timeout: '10s' };
  let response;
  if (roll < (stressed ? 0.35 : 0.50)) {
    response = http.get(`${CATALOG}/api/item?id=hot-1`, { ...opts, tags: { name: 'catalog-item' } });
  } else if (roll < (stressed ? 0.55 : 0.82)) {
    response = http.get(`${CATALOG}/api/latest`, { ...opts, tags: { name: 'catalog-latest' } });
  } else {
    response = http.get(`${CHECKOUT}/api/checkout?id=hot-1`, { ...opts, tags: { name: 'checkout' } });
  }
  check(response, { 'status is 2xx or caller-visible 4xx/5xx': (res) => res.status > 0 });
}
