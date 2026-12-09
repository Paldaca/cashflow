# Plan Técnico (Estado Actual): Gestión de Organizaciones, Alcance por Sesión y Configuración de Interfaz (`003-organizaciones-y-alcance-sesion`)

## 1. Enfoque Técnico y Arquitectura
El aislamiento multi-organización se implementa mediante **alcance en sesión de servidor (`request.session`)**:
- Al autenticarse, el usuario aterriza en `GET /` (`dashboard`), que consulta `OrganizationAccess` y renderiza el selector de tarjetas con `hide_sidebar=True`.
- `GET /seleccionar/<org_id>/` verifica la pertenencia en `OrganizationAccess` y fija `request.session['org_id']` y `request.session['org_name']`.
- Una vez en contexto organizacional, `templates/base.html` activa el sidebar operativo. El context processor `organizations.context_processors.estado_cuentas` calcula `org_sin_cuentas` delegando en `organizacion_bloqueada(request.user, org_id)`, función compartida con el decorador `@requiere_cuenta` para mantener sincronizados el bloqueo HTTP (`302` → `lista_cuentas`) y el estado visual (`is-locked`) del menú lateral.
- Las preferencias de interfaz en `/configuracion/` operan 100 % en cliente (`localStorage`) coordinadas con `templates/base.html` y `static/js/Base/base.js`.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `organizations/models.py` | Modelos `Organization` y `OrganizationAccess` (líneas 6-26). |
| `organizations/migrations/0001_initial.py`, `0006_...`, `0015_...` | Creación y ajuste de claves primarias (`BigAutoField`) de `Organization` y `OrganizationAccess`. |
| `organizations/decorators.py` | Constante `MENSAJE_SIN_CUENTAS`, función `organizacion_bloqueada(user, org_id)` y decorador `@requiere_cuenta`. |
| `organizations/context_processors.py` | Context processor `estado_cuentas` que expone `org_sin_cuentas`. |
| `organizations/views.py` | Vistas `dashboard` (línea 118), `seleccionar_organizacion` (línea 127), `configuracion` (línea 340), `salir_organizacion` (línea 365) y `crear_organizacion` (línea 372). |
| `organizations/urls.py` | Rutas `''`, `'configuracion/'`, `'nueva/'`, `'seleccionar/<int:org_id>/'`, `'salir/'`. |
| `templates/base.html` | Aplicación temprana de `theme_pref`, menú lateral con indicadores `is-locked` cuando `org_sin_cuentas=True` y enlace `"Mis Organizaciones"` (`salir_organizacion`) en el dropdown de usuario. |
| `templates/organizations/dashboard.html` | Selector de tarjetas `"Mis Organizaciones"` y estado vacío. |
| `templates/organizations/crear.html` | Formulario `"Nueva Organización"`. |
| `templates/organizations/configuracion.html` | Tarjetas de preferencias (`currency_pref`, `theme_pref`, `show_costcenter_chart`) y tarjeta de acceso a `configuracion_categorias`. |
| `static/js/Base/base.js` | Funciones `applyThemePreference()`, `applyCurrencyPreference()` y drawer móvil del sidebar. |
| `static/css/organizations/dashboard.css`, `crear.css`, `configuracion.css` | Estilos específicos de las tres pantallas. |
| `organizations/test_requiere_cuenta.py` | Suite de 9 funciones parametrizadas (17 ejecuciones) que valida `@requiere_cuenta`, `estado_cuentas` y la excepción por proyectos compartidos. |
| `organizations/test_categorias_configuracion.py` | Incluye pruebas sobre la portada `/configuracion/` y su tarjeta de enlace a categorías. |

---

## 3. Modelo de Datos y Contratos

### Esquema de Base de Datos
1. **`organizations_organization`:**
   - `id`: `BigAutoField` (PK).
   - `name`: `CharField(max_length=255)`.
2. **`organizations_organizationaccess`:**
   - `id`: `BigAutoField` (PK).
   - `user_id`: `ForeignKey(auth_user, on_delete=CASCADE, related_name='organization_accesses')`.
   - `organization_id`: `ForeignKey(organizations_organization, on_delete=CASCADE, related_name='user_accesses')`.
   - Restricción: `unique_together = ('user', 'organization')`.

### Contratos HTTP
| Método y Ruta | Nombre URL | Decoradores | Respuesta / Efecto |
|---------------|------------|-------------|--------------------|
| `GET /` | `dashboard` | `@login_required` | `200` con organizaciones del usuario (`hide_sidebar=True`). |
| `GET /seleccionar/<int:org_id>/` | `seleccionar_organizacion` | `@login_required` | Valida `OrganizationAccess` (`404` si no existe), escribe `session['org_id']` y `session['org_name']`, `302` a `home_organizacion`. |
| `GET /salir/` | `salir_organizacion` | `@login_required` | Borra `org_id` y `org_name` de sesión, `302` a `dashboard`. |
| `GET/POST /nueva/` | `crear_organizacion` | `@login_required`, `@viewer_restricted` | `GET`: `200` formulario (`hide_sidebar=True`). `POST`: crea `Organization` + `OrganizationAccess` y redirige `302` a `dashboard`. |
| `GET /configuracion/` | `configuracion` | `@login_required` | `302` a `dashboard` si no hay `org_id`; `200` con `categories_count`. |

### Claves de Sesión y `localStorage`
- **Sesión Django (`request.session`):** `org_id` (`int`), `org_name` (`str`).
- **Navegador (`window.localStorage`):**
  - `currency_pref`: `'USD'` (default) | `'BS'`
  - `theme_pref`: `'light'` (default) | `'dark'`
  - `show_costcenter_chart`: `'yes'` (default) | `'no'`

### Eventos de Logging (`debug_event`)
- `organizacion.sin_cuentas.acceso_bloqueado` (`org_id`, `user_id`, `vista`).

---

## 4. Dependencias Internas y Externas
- **Internas:**
  - `accounts.decorators.viewer_restricted` y `accounts.context_processors.user_permissions`.
  - Modelos `Account` y `Project` (incluyendo `ProjectOrganizationAccess` y `ProjectUserAccess`) consultados por `organizacion_bloqueada`.
  - `superadmin_panel.utils.clear_org_session` limpia las mismas claves `org_id` y `org_name`.
- **Externas:** Ninguna fuera de Django estándar.

---

## 5. Decisiones Clave Inferidas
1. **Contexto en sesión en lugar de `/org/<slug>/...` en cada URL:** Simplifica todas las rutas y plantillas heredadas, evitando pasar `org_id` en decenas de enlaces, formularios y parciales AJAX.
2. **Compartir una única función `organizacion_bloqueada(user, org_id)` entre decorador y context processor:** Garantiza que el menú lateral nunca muestre desbloqueada una sección que la vista va a redirigir, ni bloquee a organizaciones invitadas a un proyecto compartido sin cuentas propias.
3. **Cortocircuito SQL en `organizacion_bloqueada`:** Primero evalúa un `EXISTS` simple sobre `Account(organization_id=org_id)` (caso del 99 % de organizaciones operativas) y solo ejecuta el `JOIN` contra `Project`/`shared_organizations`/`user_accesses` cuando la organización tiene cero cuentas.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- Ausencia de revalidación por petición de `OrganizationAccess(user=request.user, organization_id=org_id)` una vez establecido `session['org_id']`.
- `crear_organizacion` no emplea un `Form`/`ModelForm` de Django (no aplica `.strip()` ni límite explícito de longitud más allá de la BD) y no emite `debug_event`.
- Faltan tests unitarios específicos para `seleccionar_organizacion` (incluyendo `404` ante organización ajena), `salir_organizacion` y `crear_organizacion`.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R1.1`, `R3.3`, `R3.4` (Multi-organización por sesión y `@requiere_cuenta`) | Cumple | Implementa el patrón canónico de sesión y guardia `@requiere_cuenta`. |
| `R4.1`–`R4.4` (Idioma, FBVs, `cf-*`, sin comentarios multilínea) | Cumple | Cumple convenciones de nombres y plantillas. |
| `R5.1`–`R5.3` (Tests `pytest` descriptivos en español) | Cumple parcial | `test_requiere_cuenta.py` tiene cobertura exhaustiva; faltan tests directos de `crear_organizacion`, `seleccionar_organizacion` y `salir_organizacion`. |
| `R6.1` (Logging estructurado) | Cumple parcial | `@requiere_cuenta` registra `organizacion.sin_cuentas.acceso_bloqueado`, pero `crear_organizacion` y `seleccionar_organizacion` no emiten `debug_event`. |
| `R7.2`, `R7.3`, `R7.4` (CSRF, `@viewer_restricted`, alcance por membresía) | Cumple parcial | `crear_organizacion` valida CSRF y `@viewer_restricted`; `seleccionar_organizacion` valida `OrganizationAccess`, con la observación ya documentada de no revalidar membresía en requests subsiguientes. |

---

## 8. Estrategia de Tests Existente
- **`organizations/test_requiere_cuenta.py` (17 casos ejecutados):**
  - Parametriza las 7 rutas bloqueadas verificando `302` → `lista_cuentas` y renderizado de `MENSAJE_SIN_CUENTAS`.
  - Verifica accesibilidad de `lista_cuentas`, `home_organizacion` y `configuracion` sin cuentas.
  - Parametriza las 3 monedas (`BS`, `USD`, `EUR`) verificando desbloqueo, aislamiento frente a cuentas de otra organización, presencia/ausencia de `is-locked` en el sidebar y desbloqueo condicional por proyecto compartido solo cuando existe `ProjectUserAccess` para el usuario actual.
- **`organizations/test_categorias_configuracion.py`:**
  - `test_portada_configuracion_enlaza_a_la_pantalla_de_categorias` y `test_el_enlace_comparte_la_caja_de_las_filas_de_radios` validan la vista `configuracion`.
