// Node 20+. Simulate device permissions, capture and delayed API responses.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const elements = {};
const $ = key => elements[key] ??= { style: {}, value: '', setAttribute() {} };
const toggle = $('#cam-toggle'), add = $('#cam-add');
let segments = 0;
$('#cam-lines').checked = true;
$('#cam-overlay').getContext = () => ({
  clearRect() {}, beginPath() {}, moveTo() {}, lineTo() { segments++; }, arc() {}, fill() {}, stroke() {}
});
$('#cam-view').play = async () => {};
let stops = 0;
const track = { stop: () => stops++ };
const stream = { getTracks: () => [track], getVideoTracks: () => [track] };
const mediaDevices = { getUserMedia: async () => { throw Error('denied'); } };
const events = { addEventListener(type, callback) { events[type] = callback; } };
const canvas = {getContext: () => ({ drawImage() {} }), toBlob: fn => fn(new Blob())};
const timers = [];
const context = vm.createContext({
  navigator: { mediaDevices }, window: events,
  document: { ...events, createElement: () => canvas },
  AbortController, FormData, setTimeout: (fn, ms) => ms === 120 || ms === 900 ? fn() : timers.push(fn)
});
vm.runInContext(fs.readFileSync(__dirname + '/../code/web/webcam.js', 'utf8'), context);
let api = async (path, {body}) => {
  const words = path.endsWith('words');
  assert.equal(body.getAll('frame').length, words ? 14 : 1);
  return { ok: true, data: { label: words ? 'yes' : 'L', landmarks: [Array(21).fill([.3, .5])] } };
};
const camera = context.setupCamera($, (...args) => api(...args));
const tick = () => new Promise(resolve => setImmediate(resolve));
(async () => {
  await toggle.onclick();
  assert.match($('#cam-status').textContent, /unavailable/);
  let grant;
  mediaDevices.getUserMedia = () => new Promise(resolve => { grant = resolve; });
  const pending = toggle.onclick();
  camera.stop();
  grant(stream);
  await pending;
  assert.equal(stops, 1);
  mediaDevices.getUserMedia = async () => stream;
  await toggle.onclick();
  await tick();
  assert.equal(add.disabled, true);
  timers.shift()();
  await tick();
  assert.equal(add.disabled, false);
  add.onclick();
  assert.equal(segments, 42);
  $('#cam-words').onclick();
  await $('#cam-record').onclick();
  add.onclick();
  assert.equal($('#cam-text').value, 'L yes ');
  // A pending word request must not block or queue preview frames.
  let worker, nextFrame, sent = 0;
  context.Worker = class {
    constructor() { worker = this; }
    postMessage() { sent++; }
    terminate() { this.stopped = true; }
  };
  context.OffscreenCanvas = class {};
  context.performance = performance;
  context.createImageBitmap = async () => ({close() {}});
  $('#cam-view').requestVideoFrameCallback = callback => { nextFrame = callback; };
  const lines = $('#cam-lines');
  lines.checked = false;
  lines.onchange();
  lines.checked = true;
  lines.onchange();
  worker.onmessage({data: {ready: true}});
  await nextFrame();
  assert.equal(sent, 1);
  let reply;
  api = () => new Promise(resolve => { reply = resolve; });
  const recording = $('#cam-record').onclick();
  await tick();
  const before = segments;
  worker.onmessage({data: {hands: [Array(21).fill([.2, .4])]}});
  assert.equal(segments, before + 21);
  await nextFrame();
  assert.equal(sent, 2);
  events.pagehide();
  assert.ok(worker.stopped);
  await nextFrame();
  assert.equal(sent, 2);
  reply({ok: true, data: {label: 'no'}});
  await recording;
  assert.equal(add.disabled, true);
  assert.equal(stops, 2);
  console.log('Camera lifecycle and prediction checks passed');
})();
