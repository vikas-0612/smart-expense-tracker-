/* app.js — global behaviour: theme toggle, mobile navigation, flash auto-dismiss, delete confirmations. */

document.addEventListener('DOMContentLoaded', () => {
    /* ---------------- Theme toggle ---------------- */
    const applyTheme = (theme) => {
        document.documentElement.setAttribute('data-theme', theme);
        document.querySelectorAll('.theme-label').forEach(el => {
            el.textContent = theme === 'dark' ? 'Light Mode' : 'Dark Mode';
        });
        // Let charts re-render with the new theme's colors.
        window.dispatchEvent(new CustomEvent('theme-changed', { detail: { theme } }));
    };

    const toggleTheme = async () => {
        try {
            const res = await fetch('/toggle-theme', { method: 'POST' });
            const data = await res.json();
            applyTheme(data.theme);
        } catch (err) {
            console.error('Theme toggle failed', err);
        }
    };

    document.querySelectorAll('.theme-toggle').forEach(btn => {
        btn.addEventListener('click', toggleTheme);
    });

    if (window.APP_THEME) applyTheme(window.APP_THEME);

    /* ---------------- Mobile sidebar ---------------- */
    const sidebar = document.getElementById('sidebar');
    const backdrop = document.getElementById('sidebarBackdrop');
    const hamburger = document.getElementById('hamburger');

    const openSidebar = () => {
        sidebar && sidebar.classList.add('open');
        backdrop && backdrop.classList.add('show');
    };
    const closeSidebar = () => {
        sidebar && sidebar.classList.remove('open');
        backdrop && backdrop.classList.remove('show');
    };

    hamburger && hamburger.addEventListener('click', openSidebar);
    backdrop && backdrop.addEventListener('click', closeSidebar);

    // Close the sidebar when a nav link is tapped on mobile.
    document.querySelectorAll('.sidebar .nav-link').forEach(link => {
        link.addEventListener('click', closeSidebar);
    });

    /* ---------------- Flash auto-dismiss ---------------- */
    document.querySelectorAll('.flash').forEach(flash => {
        const close = flash.querySelector('.flash-close');
        if (close) close.addEventListener('click', () => flash.remove());
        setTimeout(() => { if (flash.parentElement) flash.remove(); }, 6000);
    });

    /* ---------------- Delete confirmation ---------------- */
    document.querySelectorAll('form.confirm-delete').forEach(form => {
        form.addEventListener('submit', (e) => {
            const msg = form.dataset.confirm || 'Are you sure you want to delete this transaction?';
            if (!window.confirm(msg)) e.preventDefault();
        });
    });
});