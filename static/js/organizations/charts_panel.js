(function () {
    const CC_COLORS = [
        '#0d6efd', '#6f42c1', '#20c997', '#fd7e14', '#dc3545',
        '#ffc107', '#17a2b8', '#6610f2', '#e83e8c', '#6c757d'
    ];

    const state = {
        config: null,
        charts: null,
        latestData: null,
        needsUpdate: false,
    };

    function readJsonFromEl(el) {
        if (!el) return null;
        try {
            return JSON.parse(el.textContent || '{}');
        } catch (e) {
            return null;
        }
    }

    function readShowCostCenter() {
        try {
            return localStorage.getItem('show_costcenter_chart') !== 'no';
        } catch (e) {
            return true;
        }
    }

    function readStoredVisibility(key) {
        if (!key) return false;
        try {
            return localStorage.getItem(key) === 'yes';
        } catch (e) {
            return false;
        }
    }

    function saveStoredVisibility(key, visible) {
        if (!key) return;
        try {
            localStorage.setItem(key, visible ? 'yes' : 'no');
        } catch (e) {
            // Ignorar si localStorage no está disponible
        }
    }

    function formatAmount(symbol, val) {
        const num = Number(val) || 0;
        return symbol + num.toLocaleString('de-DE', {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        });
    }

    function applyCostCenterLayout() {
        const showCC = readShowCostCenter();
        const gridEl = document.getElementById('chartsGrid');
        const ccCard = document.getElementById('costCenterChartCard');
        if (gridEl) {
            gridEl.classList.toggle('cf-grid--4', showCC);
            gridEl.classList.toggle('cf-grid--3', !showCC);
        }
        if (ccCard) {
            ccCard.style.display = showCC ? '' : 'none';
        }
        return showCC;
    }

    function syncEvolutionCurrencyLabel(data) {
        const labelEl = document.getElementById('evolutionChartCurrency');
        if (labelEl && data && data.currency_label) {
            labelEl.textContent = data.currency_label;
        }
    }

    function renderCharts(data) {
        if (typeof ApexCharts === 'undefined' || !data) return;

        const showCC = applyCostCenterLayout();
        const height = (state.config && state.config.height) || 250;
        const symbol = data.currency_symbol || '$';
        syncEvolutionCurrencyLabel(data);

        const commonOptions = {
            chart: { toolbar: { show: false }, zoom: { enabled: false }, fontFamily: 'inherit', height: height },
            noData: { text: 'No hay datos suficientes', style: { color: '#888', fontSize: '14px' } }
        };

        const categoryEl = document.querySelector('#categoryChart');
        const totalsEl = document.querySelector('#totalsChart');
        const evolutionEl = document.querySelector('#evolutionChart');
        const ccEl = document.querySelector('#costCenterChart');

        const charts = {};

        if (categoryEl) {
            charts.category = new ApexCharts(categoryEl, {
                ...commonOptions,
                series: data.cat_series || [],
                labels: data.cat_labels || [],
                colors: data.cat_colors || [],
                chart: { ...commonOptions.chart, type: 'donut' },
                legend: { position: 'bottom' },
                tooltip: { y: { formatter: (v) => formatAmount(symbol, v) } }
            });
            charts.category.render();
        }

        if (totalsEl) {
            charts.totals = new ApexCharts(totalsEl, {
                ...commonOptions,
                series: [{
                    name: 'Total',
                    data: [data.total_income || 0, data.total_expense || 0]
                }],
                xaxis: { categories: ['Ingresos', 'Gastos'] },
                colors: ['#198754', '#dc3545'],
                chart: { ...commonOptions.chart, type: 'bar' },
                plotOptions: { bar: { columnWidth: '50%', distributed: true, borderRadius: 4 } },
                legend: { show: false },
                tooltip: { y: { formatter: (v) => formatAmount(symbol, v) } }
            });
            charts.totals.render();
        }

        if (evolutionEl) {
            charts.evolution = new ApexCharts(evolutionEl, {
                ...commonOptions,
                series: [{ name: 'Saldo', data: data.evo_series || [], color: '#0d6efd' }],
                xaxis: {
                    type: 'datetime',
                    categories: data.evo_labels || [],
                    labels: { format: 'dd/MM/yy' }
                },
                chart: { ...commonOptions.chart, type: 'area' },
                stroke: { curve: 'smooth', width: 2 },
                fill: { type: 'gradient', gradient: { shadeIntensity: 1, opacityFrom: 0.45, opacityTo: 0.05 } },
                dataLabels: { enabled: false },
                tooltip: { x: { format: 'dd/MM/yyyy' }, y: { formatter: (v) => formatAmount(symbol, v) } }
            });
            charts.evolution.render();
        }

        if (showCC && ccEl) {
            charts.costCenter = new ApexCharts(ccEl, {
                ...commonOptions,
                series: data.cc_percentages || [],
                labels: data.cc_labels || [],
                colors: CC_COLORS,
                chart: { ...commonOptions.chart, type: 'pie' },
                legend: { position: 'bottom' },
                tooltip: { y: { formatter: (v) => `${(Number(v) || 0).toFixed(2)}%` } },
                plotOptions: { pie: { donut: { show: false }, dataLabels: { offset: -5 } } },
                dataLabels: { enabled: true, formatter: (val) => `${(Number(val) || 0).toFixed(1)}%` }
            });
            charts.costCenter.render();
        }

        state.charts = charts;
        state.needsUpdate = false;
        window.projectCharts = charts;
    }

    function applyDataToCharts(data) {
        if (!state.charts || !data) return;
        const symbol = data.currency_symbol || '$';
        syncEvolutionCurrencyLabel(data);

        if (state.charts.category) {
            state.charts.category.updateOptions({
                series: data.cat_series || [],
                labels: data.cat_labels || [],
                colors: data.cat_colors || [],
                tooltip: { y: { formatter: (v) => formatAmount(symbol, v) } }
            });
        }
        if (state.charts.totals) {
            state.charts.totals.updateOptions({
                tooltip: { y: { formatter: (v) => formatAmount(symbol, v) } }
            });
            state.charts.totals.updateSeries([{
                name: 'Total',
                data: [data.total_income || 0, data.total_expense || 0]
            }]);
        }
        if (state.charts.evolution) {
            state.charts.evolution.updateOptions({
                xaxis: { categories: data.evo_labels || [] },
                series: [{ name: 'Saldo', data: data.evo_series || [] }],
                tooltip: { x: { format: 'dd/MM/yyyy' }, y: { formatter: (v) => formatAmount(symbol, v) } }
            });
        }
        if (state.charts.costCenter) {
            state.charts.costCenter.updateOptions({
                series: data.cc_percentages || [],
                labels: data.cc_labels || []
            });
        }
        state.needsUpdate = false;
    }

    function updateToggleButton(btn, visible) {
        if (!btn) return;
        btn.setAttribute('aria-expanded', visible ? 'true' : 'false');
        if (visible) {
            btn.innerHTML = '<i class="fa-solid fa-eye-slash"></i> <span>Ocultar gráficos</span>';
        } else {
            btn.innerHTML = '<i class="fa-solid fa-chart-pie"></i> <span>Visualizar gráficos</span>';
        }
    }

    function wireViewModeTabs(section) {
        if (!section) return;
        section.addEventListener('click', function (e) {
            const btn = e.target.closest ? e.target.closest('[data-chart-view-mode]') : null;
            if (!btn) return;
            const mode = btn.getAttribute('data-chart-view-mode');
            const filterForm = document.querySelector('.cf-filter-form');
            if (!filterForm || !mode) return;

            let input = filterForm.querySelector('input[name="view_mode"]');
            if (!input) {
                input = document.createElement('input');
                input.type = 'hidden';
                input.name = 'view_mode';
                filterForm.appendChild(input);
            }
            input.value = mode;
            filterForm.dispatchEvent(new CustomEvent('cf:chartViewModeChange', { bubbles: true }));
        });
    }

    function init(options) {
        state.config = options || {};
        state.charts = null;
        state.needsUpdate = false;

        const run = function () {
            const section = document.getElementById('chartsSection');
            const dataEl = document.getElementById('chartDataJson');
            state.latestData = readJsonFromEl(dataEl);
            applyCostCenterLayout();
            wireViewModeTabs(section);

            if (state.config.collapsible) {
                const toggleBtn = document.getElementById(state.config.toggleBtnId || 'toggleChartsBtn');
                let visible = readStoredVisibility(state.config.storageKey);

                function syncSection(isVisible, persist) {
                    visible = isVisible;
                    if (section) {
                        section.classList.toggle('cf-hidden', !visible);
                    }
                    updateToggleButton(toggleBtn, visible);
                    if (persist) {
                        saveStoredVisibility(state.config.storageKey, visible);
                    }
                    if (visible) {
                        if (!state.charts) {
                            renderCharts(state.latestData);
                        } else if (state.needsUpdate) {
                            applyDataToCharts(state.latestData);
                        }
                    }
                }

                syncSection(visible, false);

                if (toggleBtn) {
                    toggleBtn.addEventListener('click', function () {
                        syncSection(!visible, true);
                    });
                }
            } else {
                renderCharts(state.latestData);
            }
        };

        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', run);
        } else {
            run();
        }
    }

    function updateFromDocument(doc) {
        if (!doc) return;
        const newHeader = doc.getElementById('chartsHeaderWrap');
        const currentHeader = document.getElementById('chartsHeaderWrap');
        if (newHeader && currentHeader) {
            currentHeader.innerHTML = newHeader.innerHTML;
        }

        const newData = readJsonFromEl(doc.getElementById('chartDataJson'));
        if (!newData) return;
        state.latestData = newData;

        const section = document.getElementById('chartsSection');
        const isVisible = section && !section.classList.contains('cf-hidden');
        if (!isVisible) {
            state.needsUpdate = true;
            return;
        }
        if (!state.charts) {
            renderCharts(newData);
        } else {
            applyDataToCharts(newData);
        }
    }

    window.CFCharts = {
        init: init,
        updateFromDocument: updateFromDocument,
    };
})();
