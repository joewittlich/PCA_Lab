const start = __ENV.LOAD_PROFILE_START_MS ? Number(__ENV.LOAD_PROFILE_START_MS) : Date.now();
const scale = __ENV.LOAD_PROFILE_SCALE ? Number(__ENV.LOAD_PROFILE_SCALE) : 1;

if (!Number.isFinite(start) || !Number.isFinite(scale) || scale <= 0) {
  throw new Error('Invalid load profile start time or duration scale');
}

export function profileSeconds() {
  return Math.max(0, (Date.now() - start) / 1000 / scale);
}
