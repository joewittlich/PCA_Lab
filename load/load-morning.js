// Morning load for module 4. Catalog and checkout only. The demo app is not a target.
// Set LOAD_SCRIPT=/scripts/load-morning.js for this command. A plain load still runs load.js.
import http from 'k6/http';

const CATALOG = __ENV.CATALOG_URL || 'http://catalog:8000';
const CHECKOUT = __ENV.CHECKOUT_URL || 'http://checkout:8000';
const DURATION = __ENV.LOAD_DURATION || '10m';
const RPS = parseInt(__ENV.LOAD_RPS || '20', 10);

export const options = {
  scenarios: {
    morning: {
      executor: 'constant-arrival-rate',
      rate: RPS,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 20,
      maxVUs: 150,
    },
  },
  thresholds: {},
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
};

export default function () {
  const roll = Math.random();
  const opts = { timeout: '10s' };
  if (roll < 0.5) {
    http.get(`${CATALOG}/api/item?id=hot-1`, { ...opts, tags: { name: 'catalog-item' } });
  } else if (roll < 0.8) {
    http.get(`${CATALOG}/api/latest`, { ...opts, tags: { name: 'catalog-latest' } });
  } else {
    http.get(`${CHECKOUT}/api/checkout?id=hot-1`, { ...opts, tags: { name: 'checkout' } });
  }
}
