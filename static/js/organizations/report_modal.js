(function () {
    function initReportOptionsModal() {
        const modal = document.getElementById('reportOptionsModal');
        if (!modal || modal.dataset.reportModalBound === '1') return;
        modal.dataset.reportModalBound = '1';

        const titleEl = document.getElementById('reportOptionsModalTitle');
        const subtitleEl = document.getElementById('reportOptionsSubtitle');
        const amountsLabelEl = document.getElementById('reportOptAmountsLabel');
        const pdfOptionalCols = document.getElementById('reportPdfOptionalColumns');
        const rateRow = document.getElementById('reportOptRateRow');
        const rateCheck = document.getElementById('reportOptRate');
        const statusCheck = document.getElementById('reportOptStatus');
        const costCenterCheck = document.getElementById('reportOptCostCenter');
        const excelExtraCols = document.getElementById('reportExcelExtraColumns');
        const excelExtraToggle = document.getElementById('reportExcelExtraToggle');
        const excelExtraPanel = document.getElementById('reportExcelExtraPanel');
        const excelExtraCount = document.getElementById('reportExcelExtraCount');
        const excelSelectAllBtn = document.getElementById('reportExcelSelectAllBtn');
        const excelClearAllBtn = document.getElementById('reportExcelClearAllBtn');
        const excelDailyRateRow = document.getElementById('reportExcelColDailyRateRow');
        const excelExtraCheckboxes = excelExtraCols
            ? Array.from(excelExtraCols.querySelectorAll('input[type="checkbox"][data-excel-col]'))
            : [];
        const organizationCheck = document.getElementById('reportOptOrganization');
        const filtersCheck = document.getElementById('reportOptFilters');
        const confirmBtn = document.getElementById('confirmGenerateReportBtn');

        let pendingUrl = null;
        let pendingReportType = 'bcv';
        let pendingIsExcel = false;

        function isRateApplicable(reportType) {
            return reportType === 'bcv';
        }

        function isExcelCheckboxVisible(cb) {
            const colKey = cb.dataset.excelCol;
            if (colKey === 'daily_rate' && !isRateApplicable(pendingReportType)) {
                return false;
            }
            const row = cb.closest('label');
            return !row || row.style.display !== 'none';
        }

        function setExcelAccordionOpen(isOpen) {
            if (!excelExtraCols || !excelExtraToggle || !excelExtraPanel) return;
            excelExtraCols.classList.toggle('is-open', isOpen);
            excelExtraToggle.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
            excelExtraPanel.hidden = !isOpen;
        }

        function updateExcelSelectionCount() {
            if (!excelExtraCount) return;
            const selectedCount = excelExtraCheckboxes.filter(function (cb) {
                return isExcelCheckboxVisible(cb) && cb.checked;
            }).length;
            if (selectedCount > 0) {
                excelExtraCount.textContent = selectedCount === 1
                    ? '1 seleccionada'
                    : selectedCount + ' seleccionadas';
                excelExtraCount.style.display = 'inline-block';
            } else {
                excelExtraCount.textContent = '';
                excelExtraCount.style.display = 'none';
            }
        }

        function resetExcelExtraSelection() {
            excelExtraCheckboxes.forEach(function (cb) {
                cb.checked = false;
            });
            setExcelAccordionOpen(false);
            updateExcelSelectionCount();
        }

        if (excelExtraToggle) {
            excelExtraToggle.addEventListener('click', function () {
                const isOpen = excelExtraToggle.getAttribute('aria-expanded') === 'true';
                setExcelAccordionOpen(!isOpen);
            });
        }

        if (excelSelectAllBtn) {
            excelSelectAllBtn.addEventListener('click', function () {
                excelExtraCheckboxes.forEach(function (cb) {
                    cb.checked = isExcelCheckboxVisible(cb);
                });
                updateExcelSelectionCount();
            });
        }

        if (excelClearAllBtn) {
            excelClearAllBtn.addEventListener('click', function () {
                excelExtraCheckboxes.forEach(function (cb) {
                    cb.checked = false;
                });
                updateExcelSelectionCount();
            });
        }

        excelExtraCheckboxes.forEach(function (cb) {
            cb.addEventListener('change', updateExcelSelectionCount);
        });

        const PREFS_KEY = 'report_column_prefs';

        function loadPrefs() {
            const defaults = {
                include_rate: true,
                include_status: true,
                include_cost_center: false,
                include_organization: true,
                include_filters: true,
            };
            try {
                const raw = localStorage.getItem(PREFS_KEY);
                if (!raw) return defaults;
                const parsed = JSON.parse(raw);
                if (!parsed || typeof parsed !== 'object') return defaults;
                return {
                    include_rate: parsed.include_rate !== false,
                    include_status: parsed.include_status !== false,
                    include_cost_center: Boolean(parsed.include_cost_center),
                    include_organization: parsed.include_organization !== false,
                    include_filters: parsed.include_filters !== false,
                };
            } catch (e) {
                return defaults;
            }
        }

        function savePrefs(prefs) {
            try {
                localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
            } catch (e) {
                // Ignorar si localStorage no está disponible en el navegador
            }
        }

        const REPORT_LABELS = {
            bcv: 'BCV (Bs/$)',
            real: 'Dólares ($)',
            eur: 'Euros (€)',
        };

        const AMOUNT_LABELS = {
            bcv: 'Montos (Bs. y USD)',
            real: 'Monto (Dólares)',
            eur: 'Monto (Euros)',
        };

        document.addEventListener('click', function (e) {
            const link = e.target.closest(
                'a[href*="/transacciones/exportar-pdf/"], a[href*="/transacciones/exportar-xlsx/"]'
            );
            if (!link) return;

            e.preventDefault();

            document.querySelectorAll('.cf-dropdown.is-open').forEach(function (dd) {
                dd.classList.remove('is-open');
            });

            pendingUrl = new URL(link.href, window.location.origin);
            pendingReportType = pendingUrl.searchParams.get('report_type') || 'bcv';
            pendingIsExcel = pendingUrl.pathname.indexOf('/exportar-xlsx/') !== -1;
            const rateApplies = isRateApplicable(pendingReportType);
            const formatLabel = pendingIsExcel ? 'Excel' : 'PDF';
            const typeLabel = REPORT_LABELS[pendingReportType] || 'BCV (Bs/$)';

            if (titleEl) {
                titleEl.textContent = 'Opciones del Reporte ' + formatLabel;
            }
            if (subtitleEl) {
                subtitleEl.textContent = 'Configura el reporte ' + formatLabel + ' · ' + typeLabel + '.';
            }
            if (amountsLabelEl) {
                amountsLabelEl.textContent = AMOUNT_LABELS[pendingReportType] || 'Montos';
            }

            const prefs = loadPrefs();
            if (organizationCheck) organizationCheck.checked = prefs.include_organization;
            if (filtersCheck) filtersCheck.checked = prefs.include_filters;

            if (pendingIsExcel) {
                if (pdfOptionalCols) pdfOptionalCols.style.display = 'none';
                if (excelExtraCols) excelExtraCols.style.display = 'block';
                if (excelDailyRateRow) {
                    excelDailyRateRow.style.display = rateApplies ? 'flex' : 'none';
                }
                resetExcelExtraSelection();
            } else {
                if (pdfOptionalCols) pdfOptionalCols.style.display = 'flex';
                if (excelExtraCols) excelExtraCols.style.display = 'none';
                if (rateRow) {
                    rateRow.style.display = rateApplies ? 'flex' : 'none';
                }
                if (rateCheck) rateCheck.checked = prefs.include_rate;
                if (statusCheck) statusCheck.checked = prefs.include_status;
                if (costCenterCheck) costCenterCheck.checked = prefs.include_cost_center;
            }

            if (window.CFModal) {
                window.CFModal.open(modal);
            }
        });

        if (confirmBtn) {
            confirmBtn.addEventListener('click', function () {
                if (!pendingUrl) return;

                const currentPrefs = loadPrefs();
                const includeOrganization = organizationCheck ? organizationCheck.checked : true;
                const includeFilters = filtersCheck ? filtersCheck.checked : true;

                if (pendingIsExcel) {
                    savePrefs({
                        include_rate: currentPrefs.include_rate,
                        include_status: currentPrefs.include_status,
                        include_cost_center: currentPrefs.include_cost_center,
                        include_organization: includeOrganization,
                        include_filters: includeFilters,
                    });

                    pendingUrl.searchParams.delete('include_rate');
                    pendingUrl.searchParams.delete('include_status');
                    pendingUrl.searchParams.delete('include_cost_center');
                    pendingUrl.searchParams.delete('columns');

                    excelExtraCheckboxes.forEach(function (cb) {
                        if (cb.checked && isExcelCheckboxVisible(cb)) {
                            pendingUrl.searchParams.append('columns', cb.dataset.excelCol);
                        }
                    });
                } else {
                    const includeStatus = statusCheck ? statusCheck.checked : true;
                    const includeCostCenter = costCenterCheck ? costCenterCheck.checked : false;
                    const includeRate = isRateApplicable(pendingReportType)
                        ? (rateCheck ? rateCheck.checked : true)
                        : currentPrefs.include_rate;

                    savePrefs({
                        include_rate: includeRate,
                        include_status: includeStatus,
                        include_cost_center: includeCostCenter,
                        include_organization: includeOrganization,
                        include_filters: includeFilters,
                    });

                    if (isRateApplicable(pendingReportType)) {
                        pendingUrl.searchParams.set('include_rate', includeRate ? '1' : '0');
                    } else {
                        pendingUrl.searchParams.delete('include_rate');
                    }
                    pendingUrl.searchParams.set('include_status', includeStatus ? '1' : '0');
                    pendingUrl.searchParams.set('include_cost_center', includeCostCenter ? '1' : '0');
                }

                pendingUrl.searchParams.set('include_organization', includeOrganization ? '1' : '0');
                pendingUrl.searchParams.set('include_filters', includeFilters ? '1' : '0');

                const finalUrl = pendingUrl.pathname + pendingUrl.search;
                if (window.CFModal) {
                    window.CFModal.close(modal);
                }
                window.open(finalUrl, '_blank');
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initReportOptionsModal);
    } else {
        initReportOptionsModal();
    }
})();
