# Plan Técnico: Gestión de Centros de Costo por Organización en Superadmin (`012-centros-costo-superadmin`)

## 1. Enfoque Técnico y Arquitectura
La funcionalidad se integra íntegramente dentro de la app `superadmin_panel/` sobre el modelo ya existente `CostCenter` (`organizations/models.py`), reutilizando la arquitectura servidor-plantilla (`@superadmin_required`, `ModelForm`, `transaction.atomic()`, `debug_event`, `messages`) y el patrón visual de acordeones por organización establecido en `/superadmin/proyectos/`:

1. **Capa de validación (`superadmin_panel/forms.py`):**
   - `SuperadminCostCenterForm(forms.ModelForm)` ligado a `CostCenter` con campos `['organization', 'code', 'name']`.
   - `clean_code()` y `clean_name()` normalizan espacios (`strip()`) y garantizan valores no vacíos.
   - `clean()` verifica unicidad `code__iexact` dentro de `organization` excluyendo `self.instance.pk`, e impide reasignar `organization` si `self.instance.pk` ya posee transacciones (`self.instance.transactions.exists()`).

2. **Vistas y URLs (`superadmin_panel/views.py`, `superadmin_panel/urls.py`):**
   - `centros_costo(request)`: consulta `Organization.objects.order_by('name')` y `CostCenter.objects.select_related('organization').annotate(transactions_count=Count('transactions', distinct=True)).order_by('code', 'name')`, calcula estadísticas globales y renderiza `templates/superadmin_panel/centros_costo.html`.
   - `guardar_centro_costo(request, cost_center_id=None)`: maneja creación y edición vía `POST`, registra `debug_event('centro_costo.creado' | 'centro_costo.actualizado' | 'centro_costo.validacion_fallida', ...)`, muestra mensajes flash y redirige a `#org-<org_id>`.
   - `eliminar_centro_costo(request, cost_center_id)`: elimina el `CostCenter` en `transaction.atomic()` (activando `SET_NULL` en `Transaction.cost_center`), registra `debug_event('centro_costo.eliminado', ...)` y redirige a `#org-<org_id>`.

3. **Interfaz y JS reutilizable (`templates/superadmin_panel/`, `static/js/superadmin_panel/superadmin.js`, `static/css/superadmin_panel/superadmin.css`):**
   - Extracción del helper compartido `initOrgAccordion(...)` en `superadmin.js` para unificar apertura/cierre de acordeones, búsqueda en vivo, expandir/contraer todo y autoapertura por hash `#org-<id>` entre `initSuperadminProjects` e `initSuperadminCostCenters`.
   - Dos modales en `centros_costo.html`: modal unificado Crear/Editar (`#costCenterModal`) y modal de confirmación de borrado (`#deleteCostCenterModal`) con aviso de transacciones desasociadas.
   - Enlaces en `templates/base.html` (sidebar), `templates/superadmin_panel/dashboard.html` (accesos rápidos) y `templates/superadmin_panel/organizaciones.html` (botón por fila).

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `organizations/models.py` | Modelo existente `CostCenter` (`organization`, `code`, `name`, `unique_together = ('organization', 'code')`) y relación `Transaction.cost_center` (`SET_NULL`). |
| `superadmin_panel/forms.py` | `SuperadminCostCenterForm` con validación de campos, unicidad case-insensitive por organización y bloqueo de cambio de organización con transacciones asociadas. |
| `superadmin_panel/views.py` | Vistas `@superadmin_required`: `centros_costo`, `guardar_centro_costo`, `eliminar_centro_costo` y helper `_centros_costo_url`. |
| `superadmin_panel/urls.py` | Rutas `centros-costo/`, `centros-costo/guardar/`, `centros-costo/guardar/<int:cost_center_id>/`, `centros-costo/eliminar/<int:cost_center_id>/`. |
| `templates/superadmin_panel/centros_costo.html` | Vista principal agrupada por organización, métricas, barra de búsqueda y modales CRUD/eliminación. |
| `templates/base.html`, `templates/superadmin_panel/dashboard.html`, `templates/superadmin_panel/organizaciones.html` | Acceso desde sidebar, tarjeta de acceso rápido y acceso por organización. |
| `static/js/superadmin_panel/superadmin.js` | Helper compartido `initOrgAccordion` e inicializador `initSuperadminCostCenters`. |
| `static/css/superadmin_panel/superadmin.css` | Reutilización de `.sa-proj-*` y ajustes específicos mínimos (`.sa-cc-code`, `.sa-module-card--cc`). |
| `superadmin_panel/tests.py` | Suite `SuperadminCostCenterTests` cubriendo permisos, listado, creación, edición, unicidad, bloqueo de cambio de org con transacciones y eliminación `SET_NULL`. |

---

## 3. Modelo de Datos y Contratos

### Contratos HTTP
| Método y Ruta | Nombre URL | Decoradores | Respuesta / Efecto |
|---------------|------------|-------------|--------------------|
| `GET /superadmin/centros-costo/` | `superadmin_centros_costo` | `@superadmin_required` | `200` listado agrupado por organización y `SuperadminCostCenterForm`; `403` usuario regular. |
| `POST /superadmin/centros-costo/guardar/` | `superadmin_crear_centro_costo` | `@superadmin_required` | Crea `CostCenter`, emite `debug_event` y `302` a `/superadmin/centros-costo/#org-<id>`. |
| `POST /superadmin/centros-costo/guardar/<int:cost_center_id>/` | `superadmin_editar_centro_costo` | `@superadmin_required` | Actualiza `CostCenter`, emite `debug_event` y `302` a `/superadmin/centros-costo/#org-<id>`. |
| `POST /superadmin/centros-costo/eliminar/<int:cost_center_id>/` | `superadmin_eliminar_centro_costo` | `@superadmin_required` | Elimina `CostCenter` (`SET_NULL` en transacciones), emite `debug_event` y `302` a `/superadmin/centros-costo/#org-<id>`. |

---

## 4. Dependencias Internas y Externas
- **Internas:** `001` (`@superadmin_required`), `004` (`CostCenter` en `organizations/models.py`), `005` (`Transaction.cost_center`), `009` (`superadmin_panel` layout, sidebar, `first_form_error` y estilos `.sa-*`).
- **Externas:** Sin nuevas librerías (`Django` estándar, `FontAwesome` ya cargado en `base.html`).

---

## 5. Cumplimiento de `constitution.md`
- **`R3.1` / `R3.3` / `R7.3`:** Todas las rutas protegidas por `@superadmin_required`; no usa `session['org_id']`.
- **`R4.1`–`R4.4`:** Nombres en español para vistas/URLs/mensajes y tests; sin `{# #}` multilínea en plantillas.
- **`R5.1`–`R5.3`:** Suite dedicada en `superadmin_panel/tests.py` verificando autorización (`403` para no superusuarios) y CRUD completo.
- **`R6.3` / `R6.4`:** Validación por `ModelForm` + `first_form_error` y registro estructurado con `debug_event` en altas, ediciones, fallos de validación y eliminaciones.
- **No duplicación:** Extracción del acordeón/búsqueda de organizaciones en `initOrgAccordion` dentro de `superadmin.js` evitando duplicar la lógica de `proyectos.html`.

---

## 6. Estrategia de Tests
- **`superadmin_panel/tests.py::SuperadminCostCenterTests`:** Verifica bloqueo `403` para usuarios normales, carga `200` y enlaces en sidebar/dashboard/organizaciones, creación de centro de costo, rechazo de código duplicado (case-insensitive) dentro de la misma organización, permisión de igual código en distinta organización, edición de datos, bloqueo de cambio de organización cuando tiene transacciones asociadas, redirección en `GET` sobre endpoints `POST` y eliminación preservando las transacciones (`cost_center=None`).
