// Module 5: repeated morning tide.
// Set LOAD_SCRIPT=/scripts/load-morning-tide.js for this run.
import http from 'k6/http';
import { check } from 'k6';
import { profileSeconds } from './profile-clock.js';

const CATALOG = __ENV.CATALOG_URL || 'http://catalog:8000';
const CHECKOUT = __ENV.CHECKOUT_URL || 'http://checkout:8000';
const DURATION = __ENV.LOAD_DURATION || '90m';
const BASE_RPS = parseInt(__ENV.LOAD_RPS || '20', 10);

export const options = {
  scenarios: {
    tide: {
      executor: 'constant-arrival-rate',
      rate: BASE_RPS * 2,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 20,
      maxVUs: 180,
    },
  },
  thresholds: {},
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
};

export default function () {
  const elapsed = profileSeconds();
  const cycle = 900;
  const tide = 0.5 + 0.5 * Math.sin((2 * Math.PI * elapsed) / cycle - Math.PI / 2);
  const target = BASE_RPS * (0.35 + 1.15 * tide);
  const keep = Math.min(1, target / (BASE_RPS * 2));
  if (Math.random() > keep) return;

  const roll = Math.random();
  const opts = { timeout: '10s' };
  let response;
  if (roll < 0.50) {
    response = http.get(`${CATALOG}/api/item?id=hot-1`, { ...opts, tags: { name: 'catalog-item' } });
  } else if (roll < 0.82) {
    response = http.get(`${CATALOG}/api/latest`, { ...opts, tags: { name: 'catalog-latest' } });
  } else {
    response = http.get(`${CHECKOUT}/api/checkout?id=hot-1`, { ...opts, tags: { name: 'checkout' } });
  }
  check(response, { 'status is 2xx or caller-visible 4xx/5xx': (res) => res.status > 0 });
}
