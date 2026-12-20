// Exercise frontend storage guidance and install choice without browser dependencies.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');

class Element {
  constructor() {
    this.value = ''; this.textContent = ''; this.checked = false;
    this.children = []; this.listeners = {}; this.open = false;
    this.classList = {toggle() {}};
  }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  addEventListener(type, callback) { this.listeners[type] = callback; }
  showModal() { this.open = true; }
  close() { this.open = false; }
  removeAttribute() {}
  click() { return this.listeners.click?.({target: this}); }
}
const html = fs.readFileSync(path.join(root, 'static/index.html'), 'utf8');
const elements = Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(match => [match[1], new Element()]));
const modelIds = ['small', 'turbo', 'medium'];
elements.model.value = 'small';
elements.model.options = modelIds.map(value => ({value}));
elements['stt-mode'].value = 'always';
const storage = {getItem() { return ''; }, setItem() {}, removeItem() {}};
const context = vm.createContext({
  document: {
    getElementById(id) { assert.ok(elements[id], `Missing HTML element: ${id}`); return elements[id]; },
    createElement() { return new Element(); },
    querySelectorAll() { return [{value: 'txt'}]; }
  },
  location: {hash: '', pathname: '/'}, URLSearchParams,
  sessionStorage: storage, localStorage: storage
});
vm.runInContext(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'), context);
vm.runInContext(`environment = {stt_ready: false, model_details: {
  small: {...modelDefaults.small, state: 'missing', status_label: '미다운로드'},
  turbo: {...modelDefaults.turbo, state: 'downloaded', status_label: '다운로드 완료'},
  medium: {...modelDefaults.medium, state: 'partial', status_label: '다운로드 미완료'}
}};`, context);

elements['whisper-toggle'].checked = true;
vm.runInContext('updateSelection()', context);
assert.equal(elements['whisper-options'].hidden, false);
assert.equal(elements['model-list'].children.length, 3);
assert.match(elements['model-download-note'].textContent, /첫 받아쓰기.*481MB/);
assert.match(elements['model-download-note'].textContent, /실행 패키지/);
assert.match(elements.model.options[1].textContent, /1.61GB.*다운로드 완료/);

elements.model.value = 'turbo';
vm.runInContext('updateEstimate()', context);
assert.match(elements['model-download-note'].textContent, /추가 모델 다운로드 없이 재사용/);
elements.model.value = 'medium';
vm.runInContext('updateEstimate()', context);
assert.match(elements['model-download-note'].textContent, /일부 파일.*1.52GB.*확인·재개/);

vm.runInContext('let installRequests = []; startJob = (path) => installRequests.push(path);', context);
elements['install-button'].click();
assert.equal(elements['install-dialog'].open, true);
assert.match(elements['install-size-notice'].textContent, /1.7GB.*모델 용량은 별도.*나중에 설치/);
elements['install-later'].click();
assert.equal(elements['install-dialog'].open, false);
assert.equal(vm.runInContext('installRequests.length', context), 0);
elements['install-button'].click();
elements['confirm-install'].click();
assert.equal(elements['install-dialog'].open, false);
assert.equal(vm.runInContext('installRequests[0]', context), '/api/whisper/install');
assert.match(html, /class="brand-name">Tube <span class="brand-light">Extract/);
console.log('Whisper model states, storage notices, install choices and logo: passed');
