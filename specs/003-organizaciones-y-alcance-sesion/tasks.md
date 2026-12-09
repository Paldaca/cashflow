# Tareas: Gestión de Organizaciones, Alcance por Sesión y Configuración de Interfaz (`003-organizaciones-y-alcance-sesion`)

## Implementado

- [x] **TD1 — Resolver aclaración sobre creación autoservicio de organizaciones (`/nueva/`) por usuarios `Editor`**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`
  - **Archivos:** `specs/003-organizaciones-y-alcance-sesion/spec.md`
  - **Verificación documental:** Aclarado el 2026-12-09: la creación de organizaciones pasará preferiblemente a realizarse solo desde `superadmin_panel` en el futuro; el comportamiento actual queda documentado sin modificaciones.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -p no:cacheprovider`

- [x] **T1 — Modelos `Organization` y `OrganizationAccess` con membresía única por usuario**
  - **Criterios vinculados:** `CA-1.1`, `CA-2.1`
  - **Archivos:** `organizations/models.py`, `organizations/migrations/0001_initial.py`, `organizations/admin.py`
  - **Verificación:** Persistir organizaciones y accesos usuario↔organización respetando `unique_together = ('user', 'organization')`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -p no:cacheprovider`

- [x] **T2 — Selector `Mis Organizaciones` (`dashboard`), activación en sesión (`seleccionar_organizacion`) y salida (`salir_organizacion`)**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.3`, `CA-1.4`, `CA-1.5`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`, `templates/organizations/dashboard.html`, `templates/base.html`, `static/css/organizations/dashboard.css`
  - **Verificación:** Lista organizaciones del usuario, exige `OrganizationAccess` al seleccionar, fija/limpia `org_id` y `org_name` en `request.session` y redirige a `dashboard` cuando falta sesión activa.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_categorias_configuracion.py -k "exige_organizacion_en_sesion" -p no:cacheprovider`

- [x] **T3 — Creación de organización con auto-asignación de acceso y restricción `Viewer`**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`, `templates/organizations/crear.html`, `static/css/organizations/crear.css`
  - **Verificación:** `POST /nueva/` bloquea a usuarios `Viewer`, exige `nombre` no vacío y crea `Organization` + `OrganizationAccess` para `request.user`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "viewer_restricted" -p no:cacheprovider`

- [x] **T4 — Guardia `@requiere_cuenta`, context processor `estado_cuentas` e indicadores `is-locked` en sidebar**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`, `CA-3.3`
  - **Archivos:** `organizations/decorators.py`, `organizations/context_processors.py`, `CashFlow/settings.py`, `templates/base.html`
  - **Verificación:** Redirige a `lista_cuentas` con `MENSAJE_SIN_CUENTAS` y marca `is-locked` cuando no hay cuentas propias ni proyectos accesibles al usuario; desbloquea con cuenta en cualquier moneda o proyecto compartido con `ProjectUserAccess`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py -p no:cacheprovider`

- [x] **T5 — Pantalla `Configuración` y aplicación cliente de preferencias (`localStorage`)**
  - **Criterios vinculados:** `CA-4.1`, `CA-4.2`
  - **Archivos:** `organizations/views.py`, `templates/organizations/configuracion.html`, `templates/base.html`, `static/js/Base/base.js`, `static/css/organizations/configuracion.css`
  - **Verificación:** Renderiza preferencias `currency_pref`, `theme_pref` y `show_costcenter_chart`, enlaza a `configuracion_categorias` con contador de categorías y oculta `#save-config` para `Viewer`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/test_categorias_configuracion.py -k "portada_configuracion or caja_de_las_filas" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD2 — Registrar criterios actuales sin test directo (`seleccionar_organizacion` con organización ajena, `salir_organizacion` y `crear_organizacion`)**
  - **Criterios vinculados:** `CA-1.2`, `CA-1.3`, `CA-1.4`, `CA-2.1`, `CA-2.2`
  - **Verificación documental:** Mantener documentada en `plan.md` (Sección 6 y Sección 8) la ausencia de pruebas automatizadas directas sobre esas tres vistas.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/test_requiere_cuenta.py organizations/test_categorias_configuracion.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Revalidar la existencia de `OrganizationAccess(user=request.user, organization_id=org_id)` en un helper central o middleware de alcance organizacional para invalidar de inmediato sesiones cuyo acceso haya sido revocado desde `/superadmin/`.
- Ocultar el botón `"Crear Organización"` en `templates/organizations/dashboard.html` para usuarios `Viewer` y permitirles guardar preferencias visuales locales (como modo oscuro) en `configuracion.html`.
- Migrar `crear_organizacion` a un `ModelForm` que aplique `.strip()` al nombre y emita `debug_event("organizacion.creada", ...)`, añadiendo tests en `pytest` para selección, salida y creación.
