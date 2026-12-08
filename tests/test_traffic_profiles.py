import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed to execute the k6 JavaScript")
@pytest.mark.parametrize("scale", [1, 0.25])
def test_module5_traffic_transitions_follow_the_scaled_scenario_clock(scale):
    load = ROOT / "load"
    payload = {
        "clock": (load / "profile-clock.js").read_text(encoding="utf-8"),
        "retries": (load / "profile-retries.js").read_text(encoding="utf-8"),
        "profiles": {
            name: (load / f"load-morning-{name}.js").read_text(encoding="utf-8")
            for name in ("tide", "spike", "mix-shift", "saturation", "error-storm")
        },
        "scale": scale,
    }
    driver = r"""
const vm = require('node:vm');
const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const output = {};
for (const [name, source] of Object.entries(input.profiles)) {
  let now = 1000000, randomValues = [0, 0.4], calls = [];
  const math = Object.create(Math);
  math.random = () => randomValues.shift() ?? 0;
  const context = vm.createContext({
    __ENV: { LOAD_PROFILE_START_MS: '1000000', LOAD_PROFILE_SCALE: String(input.scale) },
    Date: { now: () => now }, Math: math,
    http: { get: (url) => { calls.push(url); return { status: 200 }; } },
    check: () => {},
  });
  vm.runInContext(input.clock.replace('export function', 'function'), context);
  vm.runInContext(input.retries.replace(/^import .*;$/gm, '').replace('export function', 'function'), context);
  const body = source.replace(/^import .*;$/gm, '')
    .replace('export const options', 'const options')
    .replace('export default function ()', 'function run()');
  vm.runInContext(body, context);
  const at = (minute) => { now = 1000000 + minute * 60000 * input.scale; };
  at(-1);
  if (vm.runInContext('profileSeconds()', context) !== 0) throw Error('warmup clock advanced');
  if (name === 'tide') {
    at(0); randomValues = [0.5]; calls = []; vm.runInContext('run()', context);
    const before = calls.length;
    at(7.5); randomValues = [0.5, 0.1]; calls = []; vm.runInContext('run()', context);
    output[name] = [before, calls.length];
  } else if (name === 'spike') {
    at(19.99); const before = vm.runInContext('targetAt(profileSeconds()/60)', context);
    at(20); output[name] = [before, vm.runInContext('targetAt(profileSeconds()/60)', context)];
  } else if (name === 'mix-shift') {
    at(21.99); const before = vm.runInContext('probabilities(profileSeconds()/60)', context);
    at(22); output[name] = [before, vm.runInContext('probabilities(profileSeconds()/60)', context)];
  } else if (name === 'saturation') {
    at(21.99); randomValues = [0, 0.4]; calls = []; vm.runInContext('run()', context);
    const before = calls[0];
    at(22); randomValues = [0, 0.4]; calls = []; vm.runInContext('run()', context);
    output[name] = [before, calls[0]];
  } else {
    at(9.99); const before = vm.runInContext('phaseAt(profileSeconds()/60)', context);
    at(10); output[name] = [before, vm.runInContext('phaseAt(profileSeconds()/60)', context)];
  }
}
console.log(JSON.stringify(output));
"""
    result = subprocess.run(
        ["node", "-e", driver], input=json.dumps(payload), text=True, capture_output=True, check=True
    )
    transitions = json.loads(result.stdout)
    assert transitions["tide"] == [0, 1]
    assert transitions["spike"] == [20, 100]
    assert transitions["mix-shift"] == [[0.55, 0.3, 0.15], [0.25, 0.65, 0.1]]
    assert "/api/item" in transitions["saturation"][0]
    assert "/api/latest" in transitions["saturation"][1]
    assert transitions["error-storm"] == ["baseline", "auth"]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed to execute the k6 JavaScript")
def test_module5_client_retries_follow_the_fault_setting():
    source = (ROOT / "load" / "profile-retries.js").read_text(encoding="utf-8")
    driver = r"""
const vm = require('node:vm');
const source = require('node:fs').readFileSync(0, 'utf8');
let now = 10000, setting = 2, requests = 0;
const context = vm.createContext({
  __ENV: {}, Date: { now: () => now },
  http: { get: (url) => {
    if (url.endsWith('/fault')) return { status: 200, json: () => ({client_retries: setting}) };
    requests++;
    return { status: requests % 3 ? 500 : 200 };
  }},
});
vm.runInContext(source.replace(/^import .*;$/gm, '').replace('export function', 'function'), context);
const first = vm.runInContext('getWithRetries("http://catalog/api/item", {})', context);
const withRetries = requests;
setting = 0; now += 6000; requests = 0;
const second = vm.runInContext('getWithRetries("http://catalog/api/item", {})', context);
console.log(JSON.stringify([first.status, withRetries, second.status, requests]));
"""
    result = subprocess.run(["node", "-e", driver], input=source, text=True, capture_output=True, check=True)
    assert json.loads(result.stdout) == [200, 3, 500, 1]
