'use strict';
/* Copyright, project page and licenses; the same line in the app and in setup. Needs $ and task. */
window.addEventListener('pywebviewready', async () => {
  const api = window.pywebview.api;
  let info;
  try { info = await api.about(); } catch { return; } // the line stays hidden; the app still works
  $('about-copyright').textContent = info.copyright;
  $('about-license').textContent = `License: ${info.license_name}`;
  $('about-notices').hidden = !info.notices;
  $('about').hidden = false;
  const show = name => task(async () => {
    const texts = await api.legal();
    $('legal-title').textContent = name === 'license' ? `License: ${info.license_name}` : 'Third-party notices';
    $('legal-note').textContent = `${info.name} ${info.version} · ${info.copyright}`;
    $('legal-text').textContent = texts[name];
    $('legal').showModal(); $('legal-text').scrollTop = 0;
  });
  $('about-project').onclick = () => task(() => api.open_project());
  $('about-license').onclick = () => show('license');
  $('about-notices').onclick = () => show('notices');
  $('legal-close').onclick = () => $('legal').close();
});
