/* Node standard-library checks of the actual browser script. No npm dependencies. */
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'web/app.js'), 'utf8');
const html = fs.readFileSync(path.join(root, 'web/index.html'), 'utf8');
const base = JSON.parse(fs.readFileSync(path.join(root, 'data/project.json'), 'utf8'));

function browser(project) {
  const nodes = {}, calls = [], downloads = [];
  const element = value => ({_value: String(value ?? ''), disabled: false,
    get value() {return this._value;}, set value(v) {this._value=String(v);},
    addEventListener() {}, reportValidity() {}, checkValidity() {
      if (this.disabled || !this.numberInput) return true;
      const value = Number(this.value);
      return this.value !== '' && Number.isFinite(value)
        && (this.min === undefined || value >= Number(this.min))
        && (this.max === undefined || value <= Number(this.max));
    }});
  for (const [id, value] of Object.entries({delay: 0, finish: 1, electric: 1, deadline: 22,
                                          policy: 'slack', runs: 5000, seed: 430912})) {
    nodes[id] = element(value);
    nodes[id].control = true;
    const tag = html.match(new RegExp('<input[^>]*id="'+id+'"[^>]*>'))?.[0];
    if (tag) {
      nodes[id].numberInput = tag.includes('type="number"');
      for (const attr of ['min', 'max']) {
        const match = tag.match(new RegExp(attr+'="([^"]+)"'));
        if (match) nodes[id][attr] = match[1];
      }
    }
  }
  const get = id => nodes[id] ||= element();
  const context = vm.createContext({
    structuredClone, Blob, setTimeout, clearTimeout,
    URL: {createObjectURL: blob => {downloads.push({blob}); return 'blob:result';}, revokeObjectURL() {}},
    document: {
      getElementById: get,
      querySelectorAll: selector => selector === 'input,select' ? Object.values(nodes).filter(n => n.control) : [],
      createElement: () => ({click() {downloads.push({href: this.href, filename: this.download});}, remove() {}}),
      body: {appendChild() {}},
    },
    fetch: async (url, opts) => {
      if (url === '/api/project') return {ok: true, json: async () => structuredClone(project)};
      calls.push({url, payload: JSON.parse(opts.body)});
      return new Promise(() => {}); // Request recorded; result rendering is a separate UI check.
    },
  });
  vm.runInContext(source, context);
  return {context, nodes, calls, downloads};
}

test('initial request honors the loaded deadline and resource capacities', async () => {
  const custom = structuredClone(base);
  custom.deadline = 20; custom.resources.finish.capacity = 2;
  const ui = browser(custom);
  await new Promise(setImmediate);
  const request = ui.calls[0].payload;
  assert.equal(request.options.deadline, 20);
  assert.equal(request.options.finisher_capacity, 2);
  assert.equal(ui.nodes.finish.value, '2');
});

test('a positive fractional deadline reaches calculation', async () => {
  const custom = {name: 'Своя модель', deadline: 0.5, resources: {},
                  tasks: [{id: 'review', name: 'Проверка', duration: 0.25, predecessors: []}]};
  const ui = browser(custom); await new Promise(setImmediate);
  assert.equal(ui.calls.length, 1, 'Valid model must not be blocked by HTML constraints');
  assert.equal(ui.calls[0].payload.options.deadline, 0.5);
});

test('reset and resource presets are relative to the loaded model', async () => {
  const custom = structuredClone(base);
  custom.resources.finish.capacity = 2; custom.resources.electric.capacity = 3;
  const ui = browser(custom); await new Promise(setImmediate);
  vm.runInContext('busy=false; preset("finish2")', ui.context);
  assert.equal(ui.calls.at(-1).payload.options.finisher_capacity, 3);
  assert.equal(ui.calls.at(-1).payload.options.electrician_capacity, 3);
  vm.runInContext('busy=false; document.getElementById("reset").onclick()', ui.context);
  assert.equal(ui.calls.at(-1).payload.options.finisher_capacity, 2);
  assert.equal(ui.calls.at(-1).payload.options.electrician_capacity, 3);
});

test('unrelated domains do not send demo-specific resource overrides', async () => {
  const custom = {name: 'Своя модель', deadline: 4, resources: {},
                  tasks: [{id: 'review', name: 'Проверка', duration: 2, predecessors: []}]};
  const ui = browser(custom); await new Promise(setImmediate);
  const options = ui.calls[0].payload.options;
  assert.equal(options.deadline, 4);
  assert.equal(options.finisher_capacity, undefined);
  assert.equal(options.electrician_capacity, undefined);
  assert.equal(options.delivery_delay, undefined);
  assert.equal(ui.nodes.finish.disabled, true);
});

test('long Cyrillic models export the displayed result without a GET payload', async () => {
  const ui = browser(base); await new Promise(setImmediate);
  const name = 'Работа, "проверка"\n' + 'Название на русском '.repeat(60);
  const result = {model: {tasks: [{id: 'A', name}]}, plan: {tasks: {A: {
    start: 0, finish: 2, resource_wait: 0, reason: 'Можно начинать',
  }}, cpm: {tasks: {A: {slack: 0}}}}, risk: {durations: [2, 3]}};
  ui.context.fixture = result;
  vm.runInContext('result=fixture; fresh=true; exportFile("json"); exportFile("csv")', ui.context);
  const clicks = ui.downloads.filter(d => d.href);
  assert.equal(clicks.length, 2);
  assert.ok(clicks.every(d => d.href.startsWith('blob:')));
  const blobs = ui.downloads.filter(d => d.blob);
  assert.deepEqual(JSON.parse(await blobs[0].blob.text()), result);
  const csv = await blobs[1].blob.text();
  assert.ok(csv.includes('"' + name.replaceAll('"', '""') + '"'));
  assert.ok(csv.includes('A,'));
  assert.equal(ui.calls.length, 1, 'Export must not recalculate the displayed experiment');
});
