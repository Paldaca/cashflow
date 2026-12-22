# Tareas: Gestión de Transacciones Multimoneda y Auditoría (`005-transacciones-y-auditoria`)

## Implementado

- [x] **T1 — Modelos `Transaction` y `TransactionAuditLog` con soporte multimoneda e instantánea JSON**
  - **Criterios vinculados:** `CA-1.3`, `CA-2.1`, `CA-2.2`, `CA-3.3`
  - **Archivos:** `organizations/models.py`, `organizations/migrations/`, `organizations/admin.py`
  - **Verificación:** Persiste movimientos con `amount_bs`/`amount_usd`/`daily_rate`, `real_dollars`, `amount_eur`, comisiones por pista, estado y logs `created`/`updated`/`deleted` con `snapshot` JSON.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "balances_por_moneda" -p no:cacheprovider`

- [x] **T2 — Listado `lista_transacciones` con filtros múltiples, búsqueda M2M sin duplicados, paginación, gráficos colapsables y KPIs por pista**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.3`
  - **Archivos:** `organizations/views.py`, `templates/organizations/transacciones.html`, `templates/organizations/partials/kpi_balances.html`, `templates/organizations/partials/charts_grid.html`, `static/js/Base/base.js`, `static/js/organizations/transacciones.js`, `static/js/organizations/charts_panel.js`
  - **Verificación:** Aplica filtros combinados con `.distinct()`, calcula `balance_*`, `currency_totals`, `pending_*` usando sumas reales históricas en `amount_bs` y `chart_data` por pista, pagina de 20 en 20 y oculta inicialmente los gráficos tras `"Visualizar gráficos"`/`"Ocultar gráficos"` con persistencia y refresco AJAX.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_kpi_conversion_bs.py organizations/tests.py -k "kpi or graficos" -p no:cacheprovider`

- [x] **T3 — Validación multimoneda (`TransactionForm` y `organizations/amounts.py`)**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`, `RF-01`, `RF-02`
  - **Archivos:** `organizations/forms.py`, `organizations/amounts.py`
  - **Verificación:** Aplica cálculo dual `Bs.`/`USD-BCV` en cuentas `BS` (`daily_rate > 0`), rescata/aísla `real_dollars` en cuentas `USD` y `amount_eur` en cuentas `EUR`, poniendo a `0` columnas extranjeras.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "transaction_form" -p no:cacheprovider`

- [x] **T4 — Guardado atómico (`guardar_transaccion`), control de acceso compartido (`_transacciones_accesibles`) y retorno seguro**
  - **Criterios vinculados:** `CA-2.3`, `CA-3.1`, `CA-3.3`
  - **Archivos:** `organizations/views.py`, `organizations/audit.py`, `organizations/urls.py`
  - **Verificación:** Valida `@viewer_restricted`, `@requiere_cuenta`, pertenencia de proyecto (`ProjectUserAccess`), guarda transacción + fotos + `TransactionAuditLog` dentro de `atomic()`, registra `debug_event` y valida `next` con `_safe_next_url`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "edit_shared_project_transaction" -p no:cacheprovider`

- [x] **T5 — Detalle (`detalle_transaccion`) con trazabilidad de auditoría y eliminación (`eliminar_transaccion`)**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`, `CA-3.3`
  - **Archivos:** `organizations/views.py`, `organizations/audit.py`, `templates/organizations/partials/detalle_transaccion.html`
  - **Verificación:** Muestra `created_log` y `last_updated_log` en el parcial de detalle y registra `ACTION_DELETED` antes de eliminar la transacción accesible.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "detail_shared_project_transaction or delete_shared_project_transaction" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD1 — Registrar criterios actuales sin cobertura directa de test en `005-transacciones-y-auditoria`**
  - **Criterios vinculados:** `CA-1.2` (filtros directos de `lista_transacciones`), `CA-2.1` (`daily_rate <= 0` y conversión dual vía HTTP), `CA-2.2` (rescate desde `amount_usd` en cuentas `USD`/`EUR`), `CA-3.1` (`transaccion.guardar.acceso_denegado`), `CA-3.3` (aserciones sobre `TransactionAuditLog.snapshot`)
  - **Verificación documental:** Mantener identificadas estas brechas de cobertura en `plan.md` (Sección 6 y Sección 8).
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py organizations/test_kpi_conversion_bs.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Envolver `eliminar_transaccion` en `transaction.atomic()`, emitir `debug_event("transaccion.eliminada", ...)` y unificar la lectura de `next` mediante `_safe_next_url`.
- Eliminar la comprobación inalcanzable `if daily_rate < 0:` tras `if daily_rate <= 0:` en `TransactionForm.clean()` y el badge huérfano `"Cancelado"` en `detalle_transaccion.html`.
- Evaluar si las transacciones de proyectos compartidos (o al menos su filtro de proyecto en `lista_transacciones`) deben ser visibles también en el listado general además de `detalle_proyecto`.
- Añadir tests específicos para `TransactionAuditLog`, rescate de `amount_usd` en cuentas `USD`/`EUR`, filtros de `lista_transacciones` y rechazo de proyecto sin acceso.
