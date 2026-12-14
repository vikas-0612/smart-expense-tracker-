/* dashboard.js — renders all Chart.js charts from the data embedded by Flask.
   Charts are re-created whenever the theme changes so the colors stay in sync. */

(function () {
    const chartData = window.EXPENSE_DATA || {};
    const analyticsData = window.ANALYTICS_DATA || { categorySpending: [] };
    const charts = {};

    const cssVar = (name, fallback) => {
        const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
        return v || fallback;
    };

    /* Indian-style currency formatting, e.g. 125000 -> ₹1,25,000.00 */
    function formatINR(value) {
        const v = Number(value) || 0;
        const sign = v < 0 ? '-' : '';
        const abs = Math.abs(v);
        let [num, dec] = abs.toFixed(2).split('.');
        let last3 = num.slice(-3);
        let rest = num.slice(0, -3);
        const groups = [];
        while (rest.length > 2) { groups.unshift(rest.slice(-2)); rest = rest.slice(0, -2); }
        if (rest) groups.unshift(rest);
        return `${sign}₹${groups.length ? groups.join(',') + ',' : ''}${last3}.${dec}`;
    }

    function compactINR(v) {
        if (Math.abs(v) >= 100000) return '₹' + (v / 100000).toFixed(1) + 'L';
        if (Math.abs(v) >= 1000) return '₹' + (v / 1000).toFixed(1) + 'k';
        return '₹' + v;
    }

    function axisOptions() {
        const grid = cssVar('--chart-grid', 'rgba(148,163,184,0.18)');
        const text = cssVar('--chart-text', '#8b93a7');
        return {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: text, usePointStyle: true, boxWidth: 8, padding: 16 }
                },
                tooltip: {
                    backgroundColor: cssVar('--card-2', '#18203a'),
                    titleColor: cssVar('--text', '#eef1f8'),
                    bodyColor: cssVar('--text-2', '#b7bfd1'),
                    borderColor: cssVar('--border-strong', 'rgba(255,255,255,0.14)'),
                    borderWidth: 1,
                    padding: 12,
                    callbacks: {
                        label: (item) => ` ${item.dataset.label}: ${formatINR(item.parsed.y ?? item.parsed)}`
                    }
                }
            },
            scales: {
                x: { ticks: { color: text }, grid: { display: false }, border: { color: grid } },
                y: {
                    ticks: { color: text, callback: (v) => compactINR(v) },
                    grid: { color: grid }, border: { display: false }
                }
            }
        };
    }

    function destroyAll() {
        Object.keys(charts).forEach((id) => {
            if (charts[id]) { charts[id].destroy(); delete charts[id]; }
        });
    }

    function renderCharts() {
        destroyAll();

        /* ---------- Donut: expense category distribution ---------- */
        const pieCanvas = document.getElementById('pieChart');
        if (pieCanvas && chartData.pie && chartData.pie.values && chartData.pie.values.length) {
            const total = chartData.pie.values.reduce((a, b) => a + b, 0);
            charts.pie = new Chart(pieCanvas, {
                type: 'doughnut',
                data: {
                    labels: chartData.pie.labels,
                    datasets: [{
                        data: chartData.pie.values,
                        backgroundColor: chartData.pie.colors,
                        borderWidth: 3,
                        borderColor: cssVar('--card', '#141b30'),
                        hoverOffset: 8
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    cutout: '62%',
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            backgroundColor: cssVar('--card-2', '#18203a'),
                            titleColor: cssVar('--text', '#eef1f8'),
                            bodyColor: cssVar('--text-2', '#b7bfd1'),
                            borderColor: cssVar('--border-strong', 'rgba(255,255,255,0.14)'),
                            borderWidth: 1,
                            callbacks: {
                                label: (item) => {
                                    const pct = total > 0 ? (item.parsed / total * 100).toFixed(1) : 0;
                                    return ` ${item.label}: ${formatINR(item.parsed)} (${pct}%)`;
                                }
                            }
                        }
                    }
                }
            });

            const legendEl = document.getElementById('pieLegend');
            if (legendEl) {
                legendEl.innerHTML = '';
                chartData.pie.labels.forEach((label, i) => {
                    const pct = total > 0 ? Math.round((chartData.pie.values[i] / total) * 100) : 0;
                    const li = document.createElement('li');
                    const dot = document.createElement('span');
                    dot.className = 'dot';
                    dot.style.background = chartData.pie.colors[i];
                    const name = document.createElement('span');
                    name.textContent = label;
                    const pctEl = document.createElement('span');
                    pctEl.className = 'pct';
                    pctEl.textContent = pct + '%';
                    li.append(dot, name, pctEl);
                    legendEl.appendChild(li);
                });
            }
        }

        /* ---------- Income vs Expense (bar) ---------- */
        const ive = document.getElementById('incomeVsExpense');
        if (ive && chartData.trend) {
            charts.ive = new Chart(ive, {
                type: 'bar',
                data: {
                    labels: chartData.trend.labels,
                    datasets: [
                        { label: 'Income', data: chartData.trend.income, backgroundColor: 'rgba(34,197,94,0.85)', borderRadius: 6, barPercentage: 0.55, categoryPercentage: 0.7 },
                        { label: 'Expenses', data: chartData.trend.expense, backgroundColor: 'rgba(239,68,68,0.85)', borderRadius: 6, barPercentage: 0.55, categoryPercentage: 0.7 }
                    ]
                },
                options: axisOptions()
            });
        }

        /* ---------- Monthly spending trend (line) ---------- */
        const trend = document.getElementById('trendChart');
        if (trend && chartData.trend) {
            charts.trend = new Chart(trend, {
                type: 'line',
                data: {
                    labels: chartData.trend.labels,
                    datasets: [{
                        label: 'Expenses',
                        data: chartData.trend.expense,
                        borderColor: cssVar('--primary', '#8b5cf6'),
                        backgroundColor: 'rgba(139,92,246,0.14)',
                        fill: true,
                        tension: 0.4,
                        borderWidth: 2.5,
                        pointRadius: 4,
                        pointBackgroundColor: cssVar('--primary', '#8b5cf6')
                    }]
                },
                options: axisOptions()
            });
        }

        /* ---------- Analytics: category spending (bar) ---------- */
        const catBar = document.getElementById('categoryBar');
        if (catBar && analyticsData.categorySpending && analyticsData.categorySpending.length) {
            const rows = analyticsData.categorySpending;
            charts.catBar = new Chart(catBar, {
                type: 'bar',
                data: {
                    labels: rows.map((r) => r.label),
                    datasets: [{
                        label: 'Spent',
                        data: rows.map((r) => r.value),
                        backgroundColor: rows.map((r) => r.color + 'd9'),
                        borderRadius: 6,
                        borderSkipped: false,
                        barPercentage: 0.6,
                        categoryPercentage: 0.7
                    }]
                },
                options: axisOptions()
            });
        }
    }

    window.addEventListener('theme-changed', renderCharts);
    document.addEventListener('DOMContentLoaded', renderCharts);
})();