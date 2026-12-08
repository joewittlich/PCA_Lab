// Module 5: launch spike and thundering herd.
// Set LOAD_SCRIPT=/scripts/load-morning-spike.js for this run.
import { check } from 'k6';
import { profileSeconds } from './profile-clock.js';
import { getWithRetries } from './profile-retries.js';

const CATALOG = __ENV.CATALOG_URL || 'http://catalog:8000';
const CHECKOUT = __ENV.CHECKOUT_URL || 'http://checkout:8000';
const DURATION = __ENV.LOAD_DURATION || '90m';
const BASE_RPS = parseInt(__ENV.LOAD_RPS || '20', 10);

export const options = {
  scenarios: {
    launch: {
      executor: 'constant-arrival-rate',
      rate: BASE_RPS * 6,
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
  if (elapsedMinutes < 20) return BASE_RPS;
  if (elapsedMinutes < 30) return BASE_RPS * 5;
  if (elapsedMinutes < 38) return BASE_RPS * 3;
  if (elapsedMinutes < 50) return BASE_RPS * 1.5;
  return BASE_RPS;
}

export default function () {
  const elapsedMinutes = profileSeconds() / 60;
  const upper = BASE_RPS * 6;
  const keep = Math.min(1, targetAt(elapsedMinutes) / upper);
  if (Math.random() > keep) return;

  const surge = elapsedMinutes >= 20 && elapsedMinutes < 38;
  const roll = Math.random();
  const opts = { timeout: '10s' };
  let response;
  if (roll < (surge ? 0.30 : 0.50)) {
    response = getWithRetries(`${CATALOG}/api/item?id=hot-1`, { ...opts, tags: { name: 'catalog-item' } });
  } else if (roll < (surge ? 0.45 : 0.82)) {
    response = getWithRetries(`${CATALOG}/api/latest`, { ...opts, tags: { name: 'catalog-latest' } });
  } else {
    response = getWithRetries(`${CHECKOUT}/api/checkout?id=hot-1`, { ...opts, tags: { name: 'checkout' } });
  }
  check(response, { 'status is 2xx or caller-visible 4xx/5xx': (res) => res.status > 0 });
}
