'use strict';
const $ = id => document.getElementById(id);
let info = null, timer = null, busy = false;
const call = (name, ...args) => window.pywebview.api[name](...args);
const size = b => b >= 1e9 ? `${(b/1e9).toFixed(1)} GB` : b >= 1e6 ? `${Math.round(b/1e6)} MB` : `${Math.max(b ? 1 : 0, Math.round(b/1e3))} KB`;
function error(text) { $('alert').textContent = text; $('alert').hidden = !text; }
function page(name) { document.querySelectorAll('[data-page]').forEach(el => el.hidden = el.dataset.page !== name); window.scrollTo(0, 0); }
async function task(action) {
  if (busy) return;
  busy = true; error('');
  try { await action(); } catch (e) { error(e.message || String(e)); } finally { busy = false; }
}
function add(parent, tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; parent.append(el); return el; }
function list(id, texts) { $(id).replaceChildren(); for (const text of texts) add($(id), 'li', text); }
const model = () => document.querySelector('input[name=model]:checked').value === 'light' ? info.light : info.quality;

function place(data) {
  $('folder').textContent = data.folder; $('place-recordings').textContent = data.recordings; $('place-transcripts').textContent = data.transcripts;
  $('private').textContent = data.private ? ', which only your account can open' : '';
  $('folder-warnings').textContent = data.folder_warnings.join(' '); $('folder-warnings').hidden = !data.folder_warnings.length;
}
function welcome() {
  $('mode-label').textContent = info.mode === 'repair' ? 'Repair' : 'Setup';
  if (info.mode === 'repair') $('welcome-title').textContent = 'Let me put things right.';
  $('facts').replaceChildren();
  for (const [name, value] of [['System', info.system], ['Processor', info.processor], ['Memory', `${Math.round(info.memory_bytes/2**30)} GB`], ['Graphics', info.graphics.join(', ') || 'No supported card found: the processor does the work'], ['Free space', size(info.free_bytes)]]) {
    const row = add($('facts'), 'div'); add(row, 'dt', name); add(row, 'dd', value);
  }
  list('machine-notes', info.blocked ? [info.blocked] : info.warnings);
  $('to-options').disabled = !!info.blocked; $('why-options').textContent = info.blocked ? 'Setup cannot continue on this computer.' : '';
  const chosen = info.chosen || info.recommended;
  document.querySelector(`input[value=${chosen === info.light ? 'light' : 'quality'}]`).checked = true;
  document.querySelector(`[data-tag=${info.recommended === info.light ? 'light' : 'quality'}]`).hidden = false;
  $('advice').textContent = `${info.recommended === info.light ? 'Light' : 'Quality'} suits this computer. ${info.reason}`;
  $('agents-row').hidden = !info.agents.length; $('agent-names').textContent = info.agents.join(', '); $('agents').checked = info.agents_on;
  place(info); $('choose').hidden = info.mode === 'repair';
  page('welcome');
}
async function plan() {
  const data = await call('plan', model()), body = $('plan-table').tBodies[0];
  const here = data.download_bytes === 0;
  body.replaceChildren();
  for (const item of data.items) { const row = add(body, 'tr'); add(row, 'td', item.label); add(row, 'td', size(item.bytes), 'size'); const link = add(add(row, 'td'), 'button', item.license, 'link'); link.title = `Open the publisher's page: ${item.source}`; link.onclick = () => task(() => call('open_source', item.source)); }
  $('space').textContent = data.enough_space
    ? `${here ? 'Every part is already in this folder.' : `To download now: ${size(data.download_bytes)}.`} Free space: ${size(data.free_bytes)}. Every file is checked against its published fingerprint.`
    : `Not enough space: ${size(data.needed_bytes)} needed, ${size(data.free_bytes)} free. Choose another folder.`;
  // The button is the consent: nothing is downloaded before it is pressed.
  $('plan-title').textContent = here ? 'Everything is already here.' : 'What will be downloaded.';
  $('consent-line').textContent = here ? 'Nothing to download. Only a file that fails its check is downloaded again, under the licenses listed here.' : 'By continuing you download these files from their publishers and accept the licenses listed here.';
  $('install').textContent = here ? 'Check and install' : `Download and install (${size(data.download_bytes)})`;
  $('install').disabled = !data.enough_space;
  $('why-install').textContent = data.enough_space ? '' : 'Not enough free space in this folder.';
  page('plan');
}
const downloadText = {waiting: 'Waiting', downloading: '', checking: 'Checking', unpacking: 'Unpacking', done: 'Done', failed: 'Failed'};
function workRow(label, state, right, detail) {
  const li = add($('work'), 'li', undefined, state === 'done' || state === 'ok' ? 'ok' : state === 'failed' ? 'failed' : state === 'waiting' ? '' : 'active');
  add(li, 'span', undefined, 'dot'); add(li, 'span', label); add(li, 'span', right, 'state');
  if (detail) add(li, 'span', detail, 'detail');
}
function render(view) {
  const checking = view.phase === 'checks' || view.checks.some(c => c.state !== 'waiting');
  const all = view.downloads.reduce((n, d) => n + d.bytes, 0), done = view.downloads.reduce((n, d) => n + d.done, 0);
  $('total').value = all ? done / all : 0;
  $('work').replaceChildren();
  if (checking) for (const c of view.checks) workRow(c.label, c.state, {ok: 'Passed', failed: 'Failed', running: 'Checking', waiting: 'Waiting'}[c.state], c.detail);
  else for (const d of view.downloads) workRow(d.label, d.state, d.state === 'downloading' ? `${size(d.done)} of ${size(d.bytes)}` : downloadText[d.state], d.error);
  const over = ['failed', 'cancelled'].includes(view.phase);
  $('progress-title').textContent = {program: 'Copying the program…', downloads: 'Downloading…', checks: 'Checking everything…', failed: 'Not finished yet.', cancelled: 'Stopped.'}[view.phase] || 'Installing…';
  $('progress-note').textContent = over ? 'What is complete is kept. You can try again now or later.' : view.phase === 'checks' ? 'The last check transcribes a short speech on this computer.' : 'You can keep using the computer. If you stop, the next run continues from here.';
  $('retry').hidden = !over; $('retry').textContent = view.phase === 'failed' && checking ? 'Repair' : 'Try again';
  $('cancel').textContent = over ? 'Close' : 'Stop'; $('cancel').disabled = view.phase === 'checks';
  if (view.phase === 'failed') error(view.error);
}
async function poll() {
  const view = await call('status');
  if (view.phase === 'done') {
    clearTimeout(timer); $('sample').textContent = view.sample.text;
    $('next-step').textContent = view.shortcut ? 'Open it from the Desktop icon, now or whenever you want.' : 'Open SbobinAI from its folder, now or whenever you want.';
    $('done-folder').textContent = view.folder; $('done-data').textContent = view.data;
    $('speed').textContent = view.sample.hour_minutes ? `Rough estimate from this short test: about ${Math.max(1, Math.round(view.sample.hour_minutes))} min for one hour of audio.` : '';
    list('done-notes', [...(view.agents.length ? [`${view.agents.join(', ')} can now use SbobinAI: ask “transcribe this recording”.`] : []), ...view.warnings]); page('done'); return;
  }
  render(view);
  if (!['failed', 'cancelled'].includes(view.phase)) timer = setTimeout(() => poll().catch(e => error(e.message || String(e))), 400);
}
async function install() { await call('install', model(), true, $('shortcuts').checked, $('agents').checked); page('progress'); await poll(); }

async function removal() {
  const data = await call('uninstall_plan'), body = $('remove-table').tBodies[0];
  $('mode-label').textContent = 'Uninstall'; $('remove-folder').textContent = data.folder;
  body.replaceChildren();
  for (const group of data.groups) { const row = add(body, 'tr'); add(row, 'td', group.label); add(row, 'td', `${group.files} files`); add(row, 'td', size(group.bytes), 'size'); }
  for (const path of data.outside) { const row = add(body, 'tr'); const cell = add(row, 'td'); cell.colSpan = 3; add(cell, 'code', path); }
  $('data-label').textContent = data.data.label; $('data-size').textContent = `${data.data.files} files, ${size(data.data.bytes)}`;
  const notes = [];
  if (data.processes.length) notes.push('SbobinAI is running. It will be closed, and a transcription in progress will stop.');
  if (data.refused.length) notes.push(`${data.refused.length} recorded names look unsafe and will not be touched.`);
  list('remove-notes', notes); page('remove');
}
function removalState() {
  const erase = $('delete-data').checked;
  $('confirm-box').hidden = !erase; $('data-title').textContent = erase ? 'Will be deleted' : 'Will be kept';
  $('remove').disabled = erase && $('confirm-word').value !== 'DELETE';
  $('why-remove').textContent = $('remove').disabled ? 'Type DELETE above to continue.' : '';
  $('remove').textContent = erase ? 'Remove everything' : 'Remove SbobinAI'; $('remove').classList.toggle('danger-button', erase);
}
async function remove() {
  $('remove').disabled = true; $('keep-all').disabled = true;
  try {
    const result = await call('uninstall', $('delete-data').checked, $('confirm-word').value);
    if (!result.ok) $('removed-title').textContent = 'Some files could not be removed.';
    $('removed-text').textContent = `${size(result.removed_bytes)} removed.` + (result.data_kept ? ` Your recordings and transcripts are still in ${result.folder}.` : '') + (result.finishing ? ' The last program files go when you close this window.' : '');
    list('removed-notes', [...result.failed, ...result.kept.map(name => `Left, because SbobinAI did not install it: ${name}`)]);
    page('removed');
  } finally { $('keep-all').disabled = false; removalState(); }
}

$('to-options').onclick = () => { error(''); page('options'); };
$('to-welcome').onclick = () => { error(''); page('welcome'); };
$('to-options-back').onclick = () => { error(''); page('options'); };
$('to-plan').onclick = () => task(plan);
$('choose').onclick = () => task(async () => { place(await call('choose_folder')); });
$('install').onclick = $('retry').onclick = () => task(install);
$('cancel').onclick = () => task(async () => { if ($('cancel').textContent === 'Close') await call('quit'); else await call('cancel'); });
$('open').onclick = () => task(async () => {
  $('open').disabled = $('done-close').disabled = true; $('opening').textContent = 'Opening SbobinAI… This window closes by itself.';
  try { await call('open_app'); } catch (e) { $('open').disabled = $('done-close').disabled = false; $('opening').textContent = ''; throw e; }
});
$('done-files').onclick = () => task(() => call('open_files'));
$('close').onclick = $('done-close').onclick = $('keep-all').onclick = () => task(() => call('quit'));
$('delete-data').onchange = removalState; $('confirm-word').oninput = removalState;
$('remove').onclick = () => task(remove);
window.addEventListener('pywebviewready', () => task(async () => { info = await call('start'); if (info.mode === 'uninstall') await removal(); else welcome(); }));
