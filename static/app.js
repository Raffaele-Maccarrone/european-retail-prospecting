document.addEventListener('DOMContentLoaded', () => {
    const presets = {
        religious: ['religion', 'religious_books', 'religious_gifts', 'toys', 'gifts'],
        other: ['toys', 'gifts', 'baby'],
        all: ['religion', 'religious_books', 'religious_gifts', 'toys', 'gifts', 'baby']
    };
    document.querySelectorAll('[data-preset]').forEach(button => button.addEventListener('click', () => {
        document.querySelectorAll('[name=categories]').forEach(cb => cb.checked = presets[button.dataset.preset].includes(cb.value));
        document.querySelectorAll('[data-preset]').forEach(b => b.classList.toggle('selected', b === button));
    }));
    document.querySelectorAll('[name=categories]').forEach(cb => cb.addEventListener('change', () => document.querySelectorAll('[data-preset]').forEach(b => b.classList.remove('selected'))));
    document.querySelectorAll('[data-auto-submit]').forEach(cb => cb.addEventListener('change', () => cb.form.requestSubmit()));
    const copy = document.getElementById('copy-message');
    if (copy) copy.addEventListener('click', async () => {
        const text = document.getElementById('id_body');
        try {
            await navigator.clipboard.writeText(text.value);
            document.getElementById('copy-status').textContent = 'Message copied. After sending outside the application, mark the store as Contacted.';
        } catch {
            text.focus();
            text.select();
            document.getElementById('copy-status').textContent = 'Text selected. Press Ctrl+C to copy.';
        }
    });
    const compose = document.getElementById('compose-form');
    if (compose) compose.addEventListener('submit', () => {
        const btn = document.getElementById('send-email');
        if (btn) {
            btn.disabled = true;
            btn.textContent = 'Sending…';
        }
    });
});
