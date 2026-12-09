'use strict';
(() => {
  const form = document.querySelector('[data-attendance-form]');
  if (!form) return;
  const button = form.querySelector('[data-mark-present]');
  if (!button) return;
  button.addEventListener('click', (event) => {
    event.preventDefault();
    form.querySelectorAll('input[type="radio"][value="present"]').forEach((input) => {
      input.checked = true;
    });
    const feedback = document.getElementById('attendance-feedback');
    if (feedback) {
      feedback.textContent =
        'All displayed marks are now Present. Review exceptions, then save or submit. Nothing has been saved yet.';
    }
  });
})();
