# Plan Técnico (Estado Actual): Toast de Notificación de Actualizaciones del Sistema (`011-notificaciones-actualizaciones`)

## 1. Enfoque Técnico y Arquitectura
La feature está implementada en `accounts/`, `superadmin_panel/`, `templates/base.html` y `static/js/Base/update-toast.js` reutilizando el sistema visual `cf-*` sin dependencias externas:

1. **Modelo de datos en `accounts/models.py`:**
   - `SystemUpdateNotice` (`message`, `is_active`, `created_by`, `created_at`, `updated_at`).
   - `SystemUpdateDismissal` (`user`, `notice`, `dismissed_at`, `unique_together = ('user', 'notice')`).
   - Migración de esquema `0003_systemupdatenotice_systemupdatedismissal.py` y migración de datos `0004_seed_initial_system_update_notice.py` que siembra el primer aviso activo: `"Novedad: Implementadas mejoras de estabilidad en CashFlow :)"`.

2. **Context Processor (`accounts/context_processors.py::system_update_toast`):**
   - Registrado en `CashFlow/settings.py`.
   - No ejecuta consultas SQL cuando el usuario es anónimo o superadministrador.
   - Para usuarios regulares autenticados, obtiene el aviso activo más reciente excluyendo los descartados por `request.user` (`SystemUpdateNotice.objects.filter(is_active=True).exclude(dismissals__user=user).order_by('-created_at', '-id').first()`).

3. **Endpoint idempotente de descarte (`accounts/views.py::cerrar_actualizacion`):**
   - `POST /accounts/actualizaciones/<int:notice_id>/cerrar/` protegido con `@login_required` y `@require_POST`.
   - Ejecuta `SystemUpdateDismissal.objects.get_or_create(user=request.user, notice=notice)`, registra `debug_event("sistema.actualizacion.cerrada", ...)` y responde `JsonResponse({'ok': True})`.

4. **UI Toast (`templates/base.html`, `static/css/base/components.css`, `static/js/Base/update-toast.js`):**
   - Renderiza `#systemUpdateToast` (`.cf-update-toast`, fijo centrado arriba, `z-index: 2500`, compatible con tema claro/oscuro y `paldaca_embedded`).
   - `update-toast.js` escucha `[data-cf-dismiss="update-toast"]`, anima el cierre y dispara `fetch(..., { method: 'POST', keepalive: true })` con `X-CSRFToken`.

5. **Gestión administrativa (`/superadmin/actualizaciones/` + `/admin/`):**
   - `superadmin_panel/views.py`: `actualizaciones`, `publicar_actualizacion` (desactiva anteriores y crea nueva instancia en `transaction.atomic()`), `editar_actualizacion` (actualiza `message` sin reiniciar descartes) y `desactivar_actualizacion`.
   - `accounts/admin.py`: registra `SystemUpdateNoticeAdmin` y `SystemUpdateDismissalAdmin`.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol |
|------|-----|
| `accounts/models.py` | Modelos `SystemUpdateNotice` y `SystemUpdateDismissal`. |
| `accounts/migrations/0003_systemupdatenotice_systemupdatedismissal.py` | Creación de tablas e índice/restricción única `(user, notice)`. |
| `accounts/migrations/0004_seed_initial_system_update_notice.py` | Semilla inicial con `"Novedad: Implementadas mejoras de estabilidad en CashFlow :)"`. |
| `accounts/context_processors.py` | Context processor `system_update_toast`. |
| `accounts/views.py`, `accounts/urls.py` | Vista `cerrar_actualizacion` y ruta `actualizaciones/<int:notice_id>/cerrar/`. |
| `accounts/admin.py` | Registro de `SystemUpdateNoticeAdmin` y `SystemUpdateDismissalAdmin`. |
| `superadmin_panel/forms.py`, `views.py`, `urls.py` | `SystemUpdateNoticeForm`, vistas de gestión y rutas `/superadmin/actualizaciones/*`. |
| `templates/base.html`, `templates/superadmin_panel/dashboard.html`, `templates/superadmin_panel/actualizaciones.html` | Renderizado del toast global, enlace en sidebar/dashboard de superadmin y pantalla de administración. |
| `static/css/base/components.css`, `static/js/Base/update-toast.js` | Estilos `.cf-update-toast` (claro/oscuro) y lógica cliente de cierre persistente. |
| `CashFlow/settings.py` | Registro de `accounts.context_processors.system_update_toast` en `TEMPLATES`. |
| `accounts/test_update_toast.py` | Suite de 10 tests `pytest` en español. |

---

## 3. Modelo de Datos y Contratos

### Esquema de Base de Datos
1. **`accounts_systemupdatenotice`:** `id`, `message` (`CharField(280)`), `is_active` (`BooleanField`, `db_index=True`, default `True`), `created_by_id` (FK `User`, `SET_NULL`, nullable), `created_at`, `updated_at`.
2. **`accounts_systemupdatedismissal`:** `id`, `user_id` (FK `User`, `CASCADE`), `notice_id` (FK `SystemUpdateNotice`, `CASCADE`), `dismissed_at`, `unique_together = ('user', 'notice')`.

### Contratos HTTP
- `POST /accounts/actualizaciones/<int:notice_id>/cerrar/` (`cerrar_actualizacion`): `@login_required`, `@require_POST` → `200` `{"ok": true}` (`404` si no existe, `405` si no es `POST`).
- `GET /superadmin/actualizaciones/` (`superadmin_actualizaciones`): `@superadmin_required` → `200` HTML.
- `POST /superadmin/actualizaciones/publicar/` (`superadmin_publicar_actualizacion`): `@superadmin_required` → desactiva anteriores y crea nueva `SystemUpdateNotice(is_active=True)` en `transaction.atomic()`.
- `POST /superadmin/actualizaciones/editar/<int:notice_id>/` (`superadmin_editar_actualizacion`): `@superadmin_required` → actualiza `message` sin reiniciar descartes.
- `POST /superadmin/actualizaciones/desactivar/<int:notice_id>/` (`superadmin_desactivar_actualizacion`): `@superadmin_required` → marca `is_active=False`.

### Eventos de Logging (`debug_event`)
- `sistema.actualizacion.cerrada` (`DEBUG`)
- `sistema.actualizacion.publicada` (`DEBUG`)
- `sistema.actualizacion.editada` (`DEBUG`)
- `sistema.actualizacion.desactivada` (`DEBUG`)

---

## 4. Dependencias Internas y Externas
- **Internas:** `001-autenticacion-y-perfiles` (`accounts`), `009-panel-superadmin` (`@superadmin_required`), `010-integracion-portal-embed` (compatible con `paldaca_embedded` en `templates/base.html`).
- **Externas:** Ninguna nueva.

---

## 5. Cumplimiento de `constitution.md`
- **R3.2, R3.5, R3.6:** Modelos/endpoint en `accounts/`, gestión en `superadmin_panel/`, plantilla en `templates/superadmin_panel/`, JS/CSS en `static/`.
- **R4.1–R4.4:** Modelos en inglés con `verbose_name` en español, vistas/rutas en español `snake_case`, clases `cf-*`, sin comentarios `{# #}` multilínea.
- **R5.1–R5.3:** Suite `accounts/test_update_toast.py` en `pytest` y español cubriendo anónimos, persistencia, reaparición, edición, desactivación y permisos `403`.
- **R6.1, R6.4:** Uso de `debug_event` y `JsonResponse({'ok': True})`.
- **R7.2:** Protección CSRF en `POST` de cierre y formularios de superadmin.
- **R8.6:** `transaction.atomic()` al publicar nueva actualización y `get_or_create` idempotente al cerrar.
- **R10.2:** Cambio en `CashFlow/settings.py` documentado por `merge=ours` al fusionar ramas.

---

## 6. Estrategia de Tests Existente
- **`accounts/test_update_toast.py` (10 tests):** Semilla inicial en migración, ocultación a anónimos y superusuarios, visibilidad tras iniciar sesión, persistencia e idempotencia al cerrar, exigencia de `POST` y login, edición sin reabrir descartes, publicación de nueva actualización re-notificando, desactivación global y `403` para usuarios normales.
