// Module 5: clustered auth, files, store, retry, and recovery storms.
// Set LOAD_SCRIPT=/scripts/load-morning-error-storm.js for this run.
import { check } from 'k6';
import { profileSeconds } from './profile-clock.js';
import { getWithRetries } from './profile-retries.js';

const CATALOG = __ENV.CATALOG_URL || 'http://catalog:8000';
const CHECKOUT = __ENV.CHECKOUT_URL || 'http://checkout:8000';
const DURATION = __ENV.LOAD_DURATION || '90m';
const RPS = parseInt(__ENV.LOAD_RPS || '20', 10);

export const options = {
  scenarios: {
    error_storm: {
      executor: 'constant-arrival-rate',
      rate: RPS * 2,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 20,
      maxVUs: 220,
    },
  },
  thresholds: {},
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
};

function phaseAt(elapsedMinutes) {
  if (elapsedMinutes < 10) return 'baseline';
  if (elapsedMinutes < 18) return 'auth';
  if (elapsedMinutes < 26) return 'files';
  if (elapsedMinutes < 34) return 'store';
  if (elapsedMinutes < 44) return 'retry';
  return 'recovery';
}

export default function () {
  const elapsedMinutes = profileSeconds() / 60;
  const phase = phaseAt(elapsedMinutes);
  const keepByPhase = {
    baseline: 0.55,
    auth: 0.70,
    files: 0.80,
    store: 0.90,
    retry: 0.95,
    recovery: 0.60,
  };
  if (Math.random() > keepByPhase[phase]) return;

  const roll = Math.random();
  const opts = { timeout: '10s' };
  let response;
  if (roll < 0.40) {
    response = getWithRetries(`${CATALOG}/api/item?id=hot-1`, { ...opts, tags: { name: 'catalog-item' } });
  } else if (roll < (phase === 'auth' ? 0.55 : 0.72)) {
    response = getWithRetries(`${CATALOG}/api/latest`, { ...opts, tags: { name: 'catalog-latest' } });
  } else {
    response = getWithRetries(`${CHECKOUT}/api/checkout?id=hot-1`, { ...opts, tags: { name: 'checkout' } });
  }
  check(response, { 'status is 2xx or caller-visible 4xx/5xx': (res) => res.status > 0 });
}
