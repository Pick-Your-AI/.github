'use strict';
const search = document.querySelector('#search');
const kind = document.querySelector('#kind');
const mapping = document.querySelector('#mapping');
const rows = [...document.querySelectorAll('tbody tr')];
function filter() {
  let shown = 0;
  for (const row of rows) {
    const text = row.textContent.toLocaleLowerCase();
    row.hidden = !(text.includes(search.value.toLocaleLowerCase()) &&
      (!kind.value || kind.value === row.dataset.kind) &&
      (!mapping.value || (mapping.value === 'unmapped' && row.dataset.mapped === 'false')));
    if (!row.hidden) shown++;
  }
  document.querySelector('#count').textContent = `${shown} of ${rows.length} entities shown`;
}
for (const control of [search, kind, mapping]) control.addEventListener('input', filter);
function age() {
  const status = document.querySelector('#freshness');
  const observed = Date.parse(status.dataset.observed);
  const threshold = Number(status.dataset.threshold);
  const stale = !Number.isFinite(observed) || observed > Date.now() + 60000 ||
    !Number.isFinite(threshold) || threshold <= 0 || Date.now() - observed > threshold * 1000;
  const hours = Number.isFinite(threshold) && threshold > 0 ? `${+(threshold / 3600).toFixed(1)}-hour` : 'proposed';
  const verdict = stale
    ? `Snapshot may be out of date: it is older than the ${hours} freshness threshold (a proposed setting), so teams, repositories or channels may have changed since. This is not an error; check GitHub before relying on a specific entry.`
    : `Within the ${hours} freshness threshold (a proposed setting).`;
  status.classList.toggle('fresh', !stale);
  status.textContent = `${verdict} Last observed: ${status.dataset.observed}. See refresh run status and pending publication reviews below. Publication time requires deployment readback.`;
}
filter(); age(); setInterval(age, 60000);
