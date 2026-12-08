import http from 'k6/http';

const target = __ENV.TARGET || 'http://demo-app:8000';
let retries = 0;
let fetchedAt = 0;

export function getWithRetries(url, options) {
  const now = Date.now();
  if (!fetchedAt || now - fetchedAt >= 5000) {
    const state = http.get(`${target}/fault`, { tags: { name: 'fault-state' }, timeout: '2s' });
    if (state.status !== 200) {
      throw new Error(`Could not read client retry settings: HTTP ${state.status}`);
    }
    const count = Number(state.json().client_retries);
    if (!Number.isInteger(count) || count < 0) {
      throw new Error('Invalid client retry setting');
    }
    retries = Math.min(2, count);
    fetchedAt = now;
  }
  let response = http.get(url, options);
  for (let attempt = 0; attempt < retries && (response.status === 0 || response.status >= 500); attempt++) {
    response = http.get(url, options);
  }
  return response;
}
