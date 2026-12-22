# Tareas: Gestión de Cuentas, Categorías y Centros de Costo (`004-cuentas-y-categorias`)

## Implementado

- [x] **T1 — Modelos `Account`, `Category` y `CostCenter` con registro en Django Admin**
  - **Criterios vinculados:** `CA-1.1`, `CA-3.1`, `RF-03`
  - **Archivos:** `organizations/models.py`, `organizations/admin.py`, `organizations/migrations/`
  - **Verificación:** Cuentas soportan monedas `BS`, `USD`, `EUR`; categorías pertenecen a una organización con color hex; `CostCenter` impone unicidad `(organization, code)`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "balances_por_moneda or cost_center" -p no:cacheprovider`

- [x] **T2 — Listado de cuentas (`lista_cuentas`) con saldos agregados netos por pista monetaria**
  - **Criterios vinculados:** `CA-1.1`
  - **Archivos:** `organizations/views.py`, `templates/organizations/cuentas.html`, `static/js/organizations/cuentas.js`
  - **Verificación:** Consulta `Account` anotando `balance_aggregates('transactions__')`, serializa cuentas para JS y renderiza tarjetas por moneda.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -k "seccion_de_cuentas" -p no:cacheprovider`

- [x] **T3 — Creación y edición de cuentas (`guardar_cuenta`, `AccountForm`, `create_initial_balance_transaction`)**
  - **Criterios vinculados:** `CA-1.2`, `CA-1.3`, `CA-1.4`, `CA-1.5`
  - **Archivos:** `organizations/views.py`, `organizations/forms.py`, `organizations/amounts.py`, `static/js/organizations/cuentas.js`
  - **Verificación:** Valida saldo inicial `>= 0`, bloquea cambio de moneda en edición, genera transacción de saldo inicial aislada por moneda + auditoría al crear con saldo != 0 y registra eventos `cuenta.*`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "saldo_inicial or crear_cuenta_bs" -p no:cacheprovider`

- [x] **T4 — Eliminación de cuentas (`eliminar_cuenta`) con aislamiento organizacional y restricción `Viewer`**
  - **Criterios vinculados:** `CA-1.5`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`, `templates/organizations/cuentas.html`
  - **Verificación:** Exige `POST`, `@viewer_restricted` y pertenencia a la organización en sesión antes de eliminar.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "viewer_restricted" -p no:cacheprovider`

- [x] **T5 — Detalle de cuenta (`detalle_cuenta`) con KPIs, gráficos colapsables, filtros múltiples y paginación**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`, `RF-01`
  - **Archivos:** `organizations/views.py`, `templates/organizations/detalle_cuenta.html`, `templates/organizations/partials/charts_grid.html`, `static/js/organizations/charts_panel.js`, `static/js/organizations/transacciones.js`
  - **Verificación:** Filtra transacciones de la cuenta propia por búsqueda (con `.distinct()`), rango/periodo, categorías, centro de costo, proyecto y estado; pagina de 20 en 20, calcula KPIs filtrados y `chart_data` en la moneda de la cuenta, y oculta inicialmente los gráficos tras el botón `"Visualizar gráficos"`/`"Ocultar gráficos"` con persistencia y refresco AJAX.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "balances_por_moneda or graficos" -p no:cacheprovider`

- [x] **T6 — CRUD de categorías (`/categorias/` y `/configuracion/categorias/`) con retorno seguro `CATEGORY_RETURN_VIEWS`**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`, `CA-3.3`
  - **Archivos:** `organizations/views.py`, `organizations/forms.py`, `organizations/urls.py`, `templates/organizations/categorias.html`, `templates/organizations/configuracion_categorias.html`, `static/js/organizations/categorias.js`, `static/js/organizations/configuracion-categorias.js`
  - **Verificación:** Aísla categorías por organización, sincroniza selector de color/hex/presets, bloquea mutaciones a `Viewer` y valida `next` contra lista blanca.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_categorias_configuracion.py -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD1 — Registrar criterios actuales de cuentas sin test automatizado dedicado**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.3` (caso `USD` vía vista HTTP), `CA-1.4`, `CA-1.5`, `CA-2.1`, `CA-2.2`
  - **Verificación documental:** Mantener documentada en `plan.md` (Sección 6 y Sección 8) la falta de pruebas HTTP directas para edición/eliminación de cuentas, validación de `initial_balance < 0`, preservación de `currency` al editar y vista `detalle_cuenta`.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py organizations/test_categorias_configuracion.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Corregir `templates/organizations/cuentas.html` (línea 53) para que las cuentas en `USD` muestren su saldo `balance_real_usd` también bajo la clase `currency-bs-content`, evitando mostrar `0,00 Bs.`.
- Envolver `guardar_cuenta` en `transaction.atomic()` para garantizar atomicidad entre la creación de la cuenta, la transacción de saldo inicial y su log de auditoría, y añadir `debug_event` en `eliminar_cuenta` y operaciones de categorías.
- Incluir proyectos compartidos en el selector de filtros de `detalle_cuenta` (`views.py`, línea 1776).
