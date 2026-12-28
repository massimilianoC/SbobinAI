'use strict';
/* The license is accepted before the first use; the same dialog in the app and in setup. Needs $ and task. */
window.addEventListener('pywebviewready', async () => {
  const api = window.pywebview.api, gate = $('license-gate');
  let state;
  try { state = await api.license_state(); } catch (e) { error(e.message || String(e)); return; } // the app refuses to start work
  if (!state.needed) return;
  let done = false;
  $('gate-text').textContent = state.text;
  for (const item of state.summary) { // text only: a table row is a list of cells
    const box = document.createElement(Array.isArray(item) ? 'div' : 'p');
    if (Array.isArray(item)) item.forEach((cell, i) => { const e = document.createElement(i ? 'span' : 'b'); e.textContent = cell; box.append(e); });
    else box.textContent = item;
    $('gate-summary').append(box);
  }
  // Escape is not an answer: ignore the key, and show the dialog again if the system closes it anyway.
  gate.addEventListener('cancel', e => e.preventDefault());
  window.addEventListener('keydown', e => { if (e.key === 'Escape' && gate.open) e.preventDefault(); }, true);
  new MutationObserver(() => { if (!done && !gate.open) gate.showModal(); }).observe(gate, {attributes: true, attributeFilter: ['open']});
  $('gate-accept').onclick = async () => {
    try { await api.accept_license(state.sha256); done = true; gate.close(); }
    catch (e) { $('gate-problem').textContent = e.message || String(e); }
  };
  $('gate-decline').onclick = () => api.decline_license();
  gate.showModal(); $('gate-text').focus();
});
