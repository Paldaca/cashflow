# Tareas: Toast de Notificación de Actualizaciones del Sistema (`011-notificaciones-actualizaciones`)

## Implementado

- [x] **TD1 — Confirmar aclaraciones del diseño propuesto**
  - **Criterios vinculados:** `CA-1.1`, `CA-3.1`
  - **Archivos:** `specs/011-notificaciones-actualizaciones/spec.md`
  - **Verificación documental:** Confirmado el 2026-12-09 por el usuario: gestión desde `/superadmin/actualizaciones/`, toast exclusivo para usuarios regulares (excluyendo superadministradores) y visible hasta pulsar `×`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/test_update_toast.py -p no:cacheprovider`

- [x] **T1 — Modelos `SystemUpdateNotice` y `SystemUpdateDismissal` + migración inicial y semilla**
  - **Criterios vinculados:** `CA-1.1`, `CA-2.1`, `CA-2.2`, `CA-3.2`
  - **Archivos:** `accounts/models.py`, `accounts/migrations/0003_systemupdatenotice_systemupdatedismissal.py`, `accounts/migrations/0004_seed_initial_system_update_notice.py`, `accounts/admin.py`
  - **Verificación:** Existe un registro `SystemUpdateNotice` activo tras migrar con `"Novedad: Implementadas mejoras de estabilidad en CashFlow :)"` y `unique_together = ('user', 'notice')`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/test_update_toast.py -k "inicial" -p no:cacheprovider`

- [x] **T2 — Context processor `system_update_toast` y endpoint idempotente de descarte**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-2.1`, `CA-2.2`, `RNF-01`, `RNF-02`
  - **Archivos:** `accounts/context_processors.py`, `accounts/views.py`, `accounts/urls.py`, `CashFlow/settings.py`
  - **Verificación:** Expone `system_update_notice` solo a usuarios regulares autenticados sin descarte previo; `POST /accounts/actualizaciones/<id>/cerrar/` registra el descarte idempotente y devuelve `{"ok": true}`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/test_update_toast.py -k "cerrar or anonimo or superusuario or nueva_actualizacion" -p no:cacheprovider`

- [x] **T3 — Componente UI Toast en tope de pantalla y script JS de cierre persistente**
  - **Criterios vinculados:** `CA-1.1`, `CA-2.1`, `RF-03`
  - **Archivos:** `templates/base.html`, `static/css/base/components.css`, `static/js/Base/update-toast.js`
  - **Verificación:** Renderiza `#systemUpdateToast` fijo centrado arriba (`z-index: 2500`, tema claro/oscuro y modo embebido) sin comentarios Django multilínea, enviando `POST` con `X-CSRFToken` y `keepalive: true` al pulsar `×`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/test_update_toast.py organizations/tests.py -k "toast or comentarios_django" -p no:cacheprovider`

- [x] **T4 — Gestión de mensajes y publicación de actualizaciones en `superadmin_panel`**
  - **Criterios vinculados:** `CA-2.2`, `CA-3.1`, `RF-01`
  - **Archivos:** `superadmin_panel/forms.py`, `superadmin_panel/views.py`, `superadmin_panel/urls.py`, `templates/superadmin_panel/actualizaciones.html`, `templates/superadmin_panel/dashboard.html`, `templates/base.html`
  - **Verificación:** Solo `is_superuser` accede (`403` al resto); permite editar el mensaje vigente sin reabrir descartes, publicar nueva actualización en `atomic()` desactivando anteriores y desactivar el aviso activo.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/test_update_toast.py -k "superadmin or editar or publicar or desactivar" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- Ninguna tarea pendiente.
