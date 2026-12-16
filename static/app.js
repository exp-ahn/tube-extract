'use strict';

const $ = id => document.getElementById(id);
const fragment = new URLSearchParams(location.hash.slice(1));
if (fragment.has('token')) {
  sessionStorage.setItem('tube-token', fragment.get('token'));
  history.replaceState(null, '', location.pathname);
}
const token = sessionStorage.getItem('tube-token') || '';
let metadata = null;
let environment = null;
let busy = false;
let currentJob = null;
let lastOutputJob = null;
let pollFailures = 0;
let stopped = false;
const modelOrder = ['small', 'turbo', 'medium'];
const modelDefaults = {
  small: {id: 'small', size_label: '약 481MB', memory_label: '약 2GB 이상', time_factor: 1, state: 'unknown', status_label: '상태 확인 중'},
  turbo: {id: 'turbo', size_label: '약 1.61GB', memory_label: '약 6GB 이상', time_factor: 1.4, state: 'unknown', status_label: '상태 확인 중'},
  medium: {id: 'medium', size_label: '약 1.52GB', memory_label: '약 5GB 이상', time_factor: 2, state: 'unknown', status_label: '상태 확인 중'}
};
const packageNotice = 'Whisper 실행 패키지와 설치 캐시만 약 1.7GB를 사용할 수 있습니다. Apple Silicon 참고 실측이며 환경에 따라 달라집니다. 모델 용량은 별도입니다. 당장 받아쓰기를 사용하지 않는다면 나중에 설치하는 것을 권장합니다.';

async function api(path, data) {
  const response = await fetch(path, {
    method: data === undefined ? 'GET' : 'POST',
    headers: {Authorization: `Bearer ${token}`, ...(data === undefined ? {} : {'Content-Type': 'application/json'})},
    ...(data === undefined ? {} : {body: JSON.stringify(data)})
  });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || '요청을 처리하지 못했습니다.');
  return body;
}

function showError(message) {
  $('error-message').textContent = message;
  $('error-box').hidden = false;
}
function clearError() { $('error-box').hidden = true; }
function formats() { return [...document.querySelectorAll('input[name=format]:checked')].map(input => input.value); }
function setBusy(value) {
  busy = value;
  $('settings').disabled = value;
  $('url-input').disabled = value;
  $('preview-button').disabled = value;
  $('paste-button').disabled = value;
  $('cancel-button').hidden = !value;
  updateSelection();
}
function duration(seconds) {
  const total = Math.max(0, Math.floor(seconds));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor(total % 3600 / 60);
  const secs = total % 60;
  return hours ? `${hours}시간 ${minutes}분 ${secs}초` : `${minutes}분 ${secs}초`;
}
function bytes(size) {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1024 / 1024).toFixed(1)} MB`;
}
function updateSelection() {
  const selected = formats();
  const textNeeded = selected.some(format => format !== 'mp3');
  const whisper = $('whisper-toggle').checked;
  $('whisper-options').hidden = !whisper;
  $('selected-formats').textContent = selected.map(format => format.toUpperCase()).join(' + ') || '선택해 주세요';
  $('selected-source').textContent = !textNeeded ? '오디오 추출' : whisper ? ($('stt-mode').value === 'always' ? '로컬 Whisper' : '자막 → Whisper fallback') : 'YouTube 자막';
  $('language').disabled = busy || !textNeeded || (whisper && $('stt-mode').value === 'always');
  $('extract-button').disabled = busy || !metadata || !selected.length || stopped;
  $('ready-hint').textContent = !metadata ? '먼저 링크를 넣고 영상을 확인해 주세요.' : !selected.length ? '파일 형식을 하나 이상 선택해 주세요.' : !textNeeded ? '오디오를 MP3로 변환해 저장합니다.' : whisper ? '음성을 내려받은 뒤 이 Mac에서 처리합니다. 긴 영상은 시간이 걸릴 수 있어요.' : '선택한 언어의 자막을 정리해서 저장합니다.';
  updateEstimate();
}
function updateEstimate() {
  const model = $('model').value;
  const item = environment?.model_details?.[model] || modelDefaults[model];
  let estimate = '';
  if (metadata?.duration) {
    const mins = metadata.duration / 60;
    const low = environment?.stt_backend === 'mlx' ? .15 : 1;
    const high = environment?.stt_backend === 'mlx' ? 1.2 : 5;
    estimate = ` · 약 ${Math.max(1, Math.ceil(mins * low * item.time_factor))}~${Math.max(2, Math.ceil(mins * high * item.time_factor))}분 예상`;
  }
  $('stt-estimate').textContent = `추론 메모리 참고 ${item.memory_label} + OS·다른 앱 여유${estimate}. 장비별 편차가 큰 추정이며 다운로드 시간은 제외합니다.`;
  renderModels();
}

function renderModels() {
  const selected = $('model').value;
  $('model-list').replaceChildren();
  modelOrder.forEach(id => {
    const info = environment?.model_details?.[id] || modelDefaults[id];
    const row = document.createElement('li');
    row.className = `model-row${id === selected ? ' selected' : ''}`;
    const name = document.createElement('strong'); name.textContent = id;
    const size = document.createElement('span'); size.textContent = info.size_label;
    const state = document.createElement('span'); state.className = `model-state ${info.state}`;
    state.textContent = info.status_label;
    row.append(name, size, state); $('model-list').append(row);
    const option = [...$('model').options].find(option => option.value === id);
    if (option) option.textContent = `${id} · ${info.size_label} · ${info.status_label}`;
  });
  const info = environment?.model_details?.[selected] || modelDefaults[selected];
  let message;
  if (info.state === 'downloaded') {
    message = `${selected} 모델은 다운로드되어 있어요. 모델 용량 ${info.size_label} · 추가 모델 다운로드 없이 재사용합니다.`;
  } else if (info.state === 'partial') {
    message = `${selected} 모델의 일부 파일만 있어요. 전체 모델 용량은 ${info.size_label}이며 다음 받아쓰기에서 확인·재개합니다. 추가 다운로드량은 기존 캐시에 따라 달라집니다.`;
  } else if (info.state === 'missing') {
    message = `${selected} 모델이 아직 없어요. 첫 받아쓰기 때 ${info.size_label}를 추가로 내려받고 Mac에 저장합니다.`;
  } else {
    message = `${selected} 모델 용량 ${info.size_label}. 로컬 다운로드 상태를 확인하고 있습니다.`;
  }
  if (environment && !environment.stt_ready) message += ' 먼저 Whisper 실행 패키지를 준비해 주세요.';
  $('model-download-note').textContent = message;
  $('model-download-note').classList.toggle('downloaded', info.state === 'downloaded');
}

function renderMetadata(value) {
  metadata = value;
  $('preview').hidden = false;
  $('preview-empty').hidden = true;
  $('thumbnail').src = value.thumbnail;
  $('thumbnail').alt = `${value.title} 썸네일`;
  $('video-title').textContent = value.title;
  $('video-channel').textContent = value.channel;
  $('video-duration').textContent = value.duration ? duration(value.duration) : '길이 정보 없음';
  const manual = value.tracks.filter(track => track.source === 'manual').length;
  const automatic = value.tracks.length - manual;
  $('caption-count').textContent = value.tracks.length ? `수동 ${manual} · 자동 ${automatic}개 언어` : 'YouTube 자막 없음';
  $('youtube-link').href = value.url;
  $('language-badges').replaceChildren();
  value.tracks.slice(0, 5).forEach(track => {
    const badge = document.createElement('span');
    badge.className = 'badge';
    badge.textContent = `${track.name} · ${track.source === 'auto' ? '자동' : '수동'}${track.translated ? ' 번역' : ''}`;
    $('language-badges').append(badge);
  });
  if (value.tracks.length > 5) {
    const badge = document.createElement('span');
    badge.className = 'badge'; badge.textContent = `+${value.tracks.length - 5}개 · 아래에서 선택`;
    $('language-badges').append(badge);
  }
  $('language').replaceChildren(new Option('한국어 우선 → 영어 → 다른 언어', 'preferred'));
  value.tracks.forEach(track => $('language').append(new Option(`${track.name} (${track.code}) · ${track.source === 'auto' ? '자동 생성' : '수동 자막'}${track.translated ? ' · 자동 번역' : ''}`, track.id)));
  $('no-subtitles').hidden = value.tracks.length > 0;
  updateSelection();
}

async function refreshEnvironment() {
  environment = await api('/api/environment');
  if (!$('output-dir').value) $('output-dir').value = localStorage.getItem('tube-output') || environment.default_output;
  const missing = [...environment.missing];
  if (!environment.tools.deno.path) missing.push('Deno (권장)');
  const summary = $('environment-summary');
  summary.replaceChildren();
  const dot = document.createElement('i'); dot.className = 'status-dot'; summary.append(dot);
  summary.append(document.createTextNode(`${environment.machine === 'arm64' ? 'Apple Silicon' : environment.machine} · Python ${environment.python} · ${missing.length ? `확인 필요: ${missing.join(', ')}` : '기본 도구 준비 완료'}`));
  $('environment-panel').classList.toggle('status-warning', missing.length > 0);
  if (environment.missing.length) $('environment-panel').open = true;
  $('environment-details').replaceChildren();
  Object.entries(environment.tools).forEach(([name, value]) => {
    const row = document.createElement('div'); row.className = 'tool-row';
    const label = document.createElement('span'); label.textContent = name;
    const version = document.createElement('span'); version.textContent = value.version || '미설치';
    row.append(label, version); $('environment-details').append(row);
  });
  const row = document.createElement('div'); row.className = 'tool-row';
  const label = document.createElement('span'); label.textContent = 'Whisper';
  const value = document.createElement('span'); value.textContent = `${environment.stt_backend === 'mlx' ? 'mlx-whisper · Apple GPU' : 'faster-whisper · CPU int8'} · ${environment.stt_ready ? '설치됨' : '선택 설치'}`;
  row.append(label, value); $('environment-details').append(row);
  $('whisper-status').textContent = environment.stt_ready ? '✓ Whisper 실행 패키지 설치됨 · 모델 상태는 위에서 확인하세요' : 'Whisper 실행 패키지 미설치 · 필요할 때 준비하세요';
  $('whisper-package-note').textContent = environment.whisper_package_notice || packageNotice;
  $('install-button').hidden = environment.stt_ready;
  updateEstimate();
}

const stageNames = {queued: '작업 준비', metadata: '영상 정보 확인', subtitles: '자막 추출', download: '오디오 다운로드', audio: 'MP3 변환', stt_model: 'Whisper 모델 준비', stt: '로컬 받아쓰기', saving: '파일 저장', install: 'Whisper 설치', done: '완료', error: '오류', cancelled: '취소됨'};

function renderJob(job) {
  $('job-panel').hidden = false;
  $('job-stage').textContent = stageNames[job.stage] || job.stage;
  $('job-percent').textContent = job.progress === null ? '' : `${Math.round(job.progress)}%`;
  if (job.progress === null) $('job-progress').removeAttribute('value');
  else $('job-progress').value = job.progress;
  $('job-message').textContent = job.message;
  $('job-eta').textContent = job.eta || (job.state === 'running' ? `${duration(job.elapsed)} 경과` : '');
  $('job-log').textContent = job.logs.join('\n');
  $('log-details').hidden = !job.logs.length;
  if (job.files.length) renderFiles(job);
}
function renderFiles(job) {
  lastOutputJob = job.id;
  $('results').hidden = false;
  $('results').querySelector('h3').textContent = job.state === 'done' ? '파일이 준비됐어요' : '저장된 파일';
  $('result-source').textContent = job.result?.source || '이미 저장된 파일은 다운로드할 수 있어요.';
  $('file-list').replaceChildren();
  const files = [...job.files].sort((a, b) => Number(b.name.endsWith('.zip')) - Number(a.name.endsWith('.zip')));
  files.forEach(file => {
    const link = document.createElement('a'); link.className = 'file-link';
    link.href = file.download_url;
    link.download = file.name;
    link.addEventListener('click', async event => {
      event.preventDefault();
      try {
        // Refresh the short-lived, file-specific ticket when the user downloads.
        const latest = await api(`/api/jobs/${job.id}`);
        const current = latest.files.find(item => item.index === file.index);
        if (!current) throw new Error('파일을 찾지 못했습니다. Finder에서 저장 폴더를 확인해 주세요.');
        location.assign(current.download_url);
      } catch (error) { showError(error.message); }
    });
    const label = document.createElement('span'); label.append(document.createTextNode(file.name));
    const size = document.createElement('small'); size.textContent = `${file.name.endsWith('.zip') ? '전체 파일 묶음 · ' : ''}${bytes(file.size)}`;
    label.append(size);
    const icon = document.createElement('b'); icon.textContent = '↓';
    link.append(label, icon); $('file-list').append(link);
  });
}

async function watchJob(id) {
  currentJob = id;
  sessionStorage.setItem('tube-job', id);
  setBusy(true);
  try {
    const job = await api(`/api/jobs/${id}`);
    pollFailures = 0;
    renderJob(job);
    if (job.state === 'running') {
      setTimeout(() => { if (!stopped) watchJob(id); }, 900);
      return;
    }
    currentJob = null;
    sessionStorage.removeItem('tube-job');
    setBusy(false);
    if (job.state === 'error') showError(job.error);
    if (job.state === 'done' && job.kind === 'preview') renderMetadata(job.result);
    if (job.state === 'done' && job.kind === 'install') await refreshEnvironment();
    if (job.state === 'done' && job.kind === 'extract') {
      renderFiles(job);
      refreshEnvironment().catch(() => {});
    }
  } catch (error) {
    pollFailures += 1;
    if (pollFailures <= 3 && !stopped) {
      $('job-message').textContent = '앱 연결을 다시 확인하고 있습니다…';
      setTimeout(() => watchJob(id), 1500 * pollFailures);
      return;
    }
    setBusy(false);
    currentJob = null;
    sessionStorage.removeItem('tube-job');
    showError(`작업 상태를 확인할 수 없습니다. Start.command로 앱을 다시 열어 주세요. ${error.message}`);
  }
}
async function startJob(path, request) {
  clearError();
  setBusy(true);
  $('results').hidden = true;
  $('job-panel').hidden = false;
  $('job-stage').textContent = '작업 준비'; $('job-message').textContent = '요청을 준비하고 있습니다.';
  $('job-progress').removeAttribute('value'); $('job-percent').textContent = ''; $('job-eta').textContent = '';
  $('log-details').hidden = true;
  try {
    const job = await api(path, request);
    pollFailures = 0;
    await watchJob(job.id);
  } catch (error) {
    setBusy(false);
    $('job-panel').hidden = true;
    showError(error.message);
  }
}

$('url-form').addEventListener('submit', event => {
  event.preventDefault();
  metadata = null;
  $('preview').hidden = true; $('preview-empty').hidden = false; $('no-subtitles').hidden = true;
  startJob('/api/preview', {url: $('url-input').value});
});
$('url-input').addEventListener('input', () => {
  metadata = null; $('preview').hidden = true; $('preview-empty').hidden = false;
  $('no-subtitles').hidden = true; clearError(); updateSelection();
});
$('paste-button').addEventListener('click', async () => {
  try {
    $('url-input').value = await navigator.clipboard.readText();
    $('url-input').dispatchEvent(new Event('input')); $('url-input').focus();
  } catch { showError('클립보드 읽기가 허용되지 않았습니다. 링크 입력칸에서 ⌘V로 붙여 넣어 주세요.'); }
});
$('settings').addEventListener('change', updateSelection);
$('output-dir').addEventListener('change', () => localStorage.setItem('tube-output', $('output-dir').value.trim()));
$('extract-button').addEventListener('click', () => {
  if (!metadata) return;
  startJob('/api/extract', {metadata_id: metadata.id, formats: formats(), language: $('language').value,
    stt: $('whisper-toggle').checked ? $('stt-mode').value : 'off', model: $('model').value,
    speech_language: $('speech-language').value, output_dir: $('output-dir').value.trim()});
});
$('install-button').addEventListener('click', () => {
  $('install-size-notice').textContent = environment?.whisper_package_notice || packageNotice;
  $('install-dialog').showModal();
});
['close-install', 'install-later'].forEach(id => $(id).addEventListener('click', () => $('install-dialog').close()));
$('confirm-install').addEventListener('click', () => {
  $('install-dialog').close();
  startJob('/api/whisper/install', {});
});
$('refresh-models').addEventListener('click', async () => {
  $('refresh-models').disabled = true;
  try { await refreshEnvironment(); }
  catch (error) { showError(error.message); }
  finally { $('refresh-models').disabled = busy; }
});
$('folder-button').addEventListener('click', async () => {
  $('folder-button').disabled = true; clearError();
  try {
    const result = await api('/api/folder', {});
    if (result.path) { $('output-dir').value = result.path; localStorage.setItem('tube-output', result.path); }
  } catch (error) { showError(`폴더 선택 창을 확인하거나 전체 경로를 직접 입력해 주세요. ${error.message}`); }
  finally { $('folder-button').disabled = busy; }
});
$('cancel-button').addEventListener('click', async () => {
  if (!currentJob) return;
  $('cancel-button').disabled = true;
  try { await api(`/api/jobs/${currentJob}/cancel`, {}); }
  catch (error) { showError(error.message); }
  finally { $('cancel-button').disabled = false; }
});
$('open-folder-button').addEventListener('click', async () => {
  if (!lastOutputJob) return;
  try { await api(`/api/jobs/${lastOutputJob}/open`, {}); }
  catch (error) { showError(error.message); }
});
['help-button', 'format-help'].forEach(id => $(id).addEventListener('click', () => $('help-dialog').showModal()));
['close-help', 'help-done'].forEach(id => $(id).addEventListener('click', () => $('help-dialog').close()));
$('help-dialog').addEventListener('click', event => {
  const bounds = $('help-dialog').getBoundingClientRect();
  if (event.target === $('help-dialog') && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) $('help-dialog').close();
});
$('quit-button').addEventListener('click', async () => {
  try {
    await api('/api/shutdown', {});
    stopped = true; setBusy(false); $('preview-button').disabled = true; $('quit-button').disabled = true;
    $('job-panel').hidden = false; $('job-stage').textContent = '앱 종료됨';
    $('job-progress').value = 0; $('job-percent').textContent = ''; $('job-eta').textContent = '';
    $('job-message').textContent = '이 탭을 닫아도 됩니다. 다시 사용하려면 Start.command를 더블클릭하세요.';
    $('cancel-button').hidden = true;
  } catch (error) { showError(error.message); }
});

async function initialize() {
  updateSelection();
  if (!token) { showError('Start.command를 더블클릭해 앱을 열어 주세요. 이 탭에는 연결 키가 없습니다.'); return; }
  try {
    await refreshEnvironment();
    const {active} = await api('/api/jobs');
    const saved = sessionStorage.getItem('tube-job');
    if (active || saved) await watchJob(active || saved);
  } catch (error) { showError(error.message); }
}
initialize();
