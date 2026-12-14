/* transaction_form.js — handles the Income/Expense toggle on add & edit forms. */

document.addEventListener('DOMContentLoaded', () => {
    const input = document.getElementById('txTypeInput');
    const switchEl = document.getElementById('txTypeSwitch');
    if (!input || !switchEl) return;

    const expenseOpt = document.getElementById('expenseOpt');
    const incomeOpt = document.getElementById('incomeOpt');
    const categorySelect = document.getElementById('category');

    const setType = (type) => {
        input.value = type;

        // Highlight the correct toggle button.
        switchEl.querySelectorAll('.tx-type-btn').forEach((btn) => {
            btn.classList.toggle('active', btn.dataset.type === type);
        });

        // Show the matching category group.
        if (expenseOpt && incomeOpt && categorySelect) {
            expenseOpt.hidden = type !== 'expense';
            incomeOpt.hidden = type !== 'income';

            // If the currently selected category no longer fits, reset the selection.
            const selected = categorySelect.value;
            const available = Array.from(categorySelect.options)
                .filter((o) => !o.hidden && o.value)
                .some((o) => o.value === selected);
            if (selected && !available) categorySelect.value = '';
        }
    };

    switchEl.querySelectorAll('.tx-type-btn').forEach((btn) => {
        btn.addEventListener('click', () => setType(btn.dataset.type));
    });

    // Initialise from the hidden input value.
    setType(input.value);
});