// Module 5: route/request mix shift with constant arrival volume.
// Set LOAD_SCRIPT=/scripts/load-morning-mix-shift.js for this run.
import http from 'k6/http';
import { check } from 'k6';
import { profileSeconds } from './profile-clock.js';

const CATALOG = __ENV.CATALOG_URL || 'http://catalog:8000';
const CHECKOUT = __ENV.CHECKOUT_URL || 'http://checkout:8000';
const DURATION = __ENV.LOAD_DURATION || '90m';
const RPS = parseInt(__ENV.LOAD_RPS || '20', 10);

export const options = {
  scenarios: {
    mix_shift: {
      executor: 'constant-arrival-rate',
      rate: RPS,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 20,
      maxVUs: 180,
    },
  },
  thresholds: {},
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
};

function probabilities(elapsedMinutes) {
  if (elapsedMinutes < 22) return [0.55, 0.30, 0.15];
  if (elapsedMinutes < 34) return [0.25, 0.65, 0.10];
  if (elapsedMinutes < 46) return [0.20, 0.25, 0.55];
  return [0.50, 0.35, 0.15];
}

export default function () {
  const elapsedMinutes = profileSeconds() / 60;
  const [catalog, latest, checkout] = probabilities(elapsedMinutes);
  const roll = Math.random();
  const opts = { timeout: '10s' };
  let response;
  if (roll < catalog) {
    response = http.get(`${CATALOG}/api/item?id=hot-1`, { ...opts, tags: { name: 'catalog-item' } });
  } else if (roll < catalog + latest) {
    response = http.get(`${CATALOG}/api/latest`, { ...opts, tags: { name: 'catalog-latest' } });
  } else if (roll < catalog + latest + checkout) {
    response = http.get(`${CHECKOUT}/api/checkout?id=hot-1`, { ...opts, tags: { name: 'checkout' } });
  }
  check(response, { 'status is 2xx or caller-visible 4xx/5xx': (res) => res.status > 0 });
}
