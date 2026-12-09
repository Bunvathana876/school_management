'use strict';
// Advisory conflict check uses the same CSRF-protected, authorized endpoint as Save.
(() => {
  const printButton = document.querySelector('[data-print]');
  if (printButton) {
    printButton.addEventListener('click', () => window.print());
  }
  const form = document.querySelector('[data-schedule-form]');
  if (!form) return;
  const feedback = document.getElementById('schedule-feedback');
  if (!feedback) return;

  let timer;
  let pending;
  let sequence = 0;

  function scheduleCheck() {
    clearTimeout(timer);
    if (pending) pending.abort();
    const current = ++sequence;
    if (!form.checkValidity()) {
      feedback.className = 'schedule-feedback';
      feedback.textContent = 'Complete the fields to check conflicts.';
      return;
    }
    feedback.className = 'schedule-feedback';
    feedback.textContent = 'Checking schedule conflicts…';
    timer = setTimeout(async () => {
      pending = new AbortController();
      const data = new FormData(form);
      data.set('intent', 'check');
      try {
        const response = await fetch(form.action || location.href, {
          method: 'POST',
          credentials: 'same-origin',
          body: data,
          headers: { Accept: 'application/json' },
          signal: pending.signal,
        });
        const result = await response.json();
        if (current !== sequence) return;
        feedback.className =
          'schedule-feedback alert ' + (result.valid ? 'alert-success' : 'alert-danger');
        feedback.textContent = result.valid ? result.message : (result.errors || []).join('\n');
      } catch (error) {
        if (current !== sequence || error.name === 'AbortError') return;
        feedback.className = 'schedule-feedback alert alert-warning';
        feedback.textContent =
          'Live checking is unavailable. Use Check conflicts or sign in again; Save will revalidate.';
      }
    }, 450);
  }

  form.addEventListener('input', scheduleCheck);
  form.addEventListener('change', scheduleCheck);
  form.addEventListener('submit', () => {
    clearTimeout(timer);
    ++sequence;
    if (pending) pending.abort();
  });
})();
