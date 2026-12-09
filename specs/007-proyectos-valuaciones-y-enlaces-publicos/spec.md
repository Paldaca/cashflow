# Especificación: Proyectos, Valuaciones y Enlaces Públicos Compartidos (`007-proyectos-valuaciones-y-enlaces-publicos`)

## 1. Resumen y Problema que Resuelve
Permite gestionar proyectos financieros que pueden pertenecer a una organización y compartirse de forma selectiva con otras organizaciones y usuarios específicos, realizar el seguimiento de su presupuesto mediante valuaciones (contratos/hitos de cobro), analizar su desempeño agregado con KPIs y gráficos interactivos independientemente de qué organización registró cada gasto o ingreso, y emitir enlaces públicos de solo lectura (sin login y revocables) protegidos por firma criptográfica y contraseña compartida de habilitación.

---

## 2. Usuarios y Actores
- **Usuario `Editor` (de organización dueña o compartida con `ProjectUserAccess`):**
  - En proyectos propios de la organización activa: puede crear, editar y eliminar proyectos.
  - En cualquier proyecto accesible (propio o compartido): puede gestionar valuaciones (crear, editar, eliminar), registrar/editar/eliminar transacciones asociadas al proyecto y generar/listar/revocar enlaces públicos.
- **Usuario `Viewer` (con `ProjectUserAccess`):** Puede consultar el listado de proyectos accesibles, su detalle completo, valuaciones, gráficos y transacciones, y acceder a los modales de generar/listar enlaces públicos (nota: `compartir_proyecto`, `listar_enlaces_compartidos` y `eliminar_enlace_compartido` no aplican `@viewer_restricted`), pero no puede crear/editar/eliminar proyectos, valuaciones ni transacciones.
- **Visitante externo sin login:** Puede visualizar la vista de solo lectura `/proyectos/compartido/<token>/` cuando posee un enlace firmado vigente y no revocado.
- **Superadministrador (`is_superuser`):** Gestiona la matriz de accesos de proyectos entre organizaciones y miembros desde `/superadmin/proyectos/` (feature `009-panel-superadmin`).

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Mostrar al usuario únicamente los proyectos que pertenecen a la organización activa o están compartidos con ella (`ProjectOrganizationAccess`) **y** en los que además posee acceso individual (`ProjectUserAccess`), asignando automáticamente `ProjectUserAccess` al creador de un proyecto nuevo.
- Restringir la edición y eliminación de la entidad `Project` exclusivamente a la organización propietaria (`project.organization == org`).
- Consolidar en `detalle_proyecto` todas las transacciones vinculadas al proyecto sin importar cuál de las organizaciones con acceso las registró, calculando KPIs por pista monetaria (`BS`, `USD`, `EUR`), saldo pendiente, gráficos ApexCharts en modo BCV y balances totales en el listado de proyectos.
- Gestionar valuaciones (`Valuation`) con conversión dual `USD`/`BS` y barra de progreso (`covered / amount`, tope `100%`) calculada con los ingresos positivos asociados a cada valuación.
- Emitir enlaces públicos firmados (`django.core.signing`) y persistidos en `ProjectShareLink`, previa verificación de contraseña compartida, permitiendo listarlos y revocarlos en tiempo real.

### No-Objetivos
- Compartir proyectos con otras organizaciones o asignar usuarios (`ProjectOrganizationAccess`, `ProjectUserAccess`) desde la UI de organizaciones regulares (se administra en `/superadmin/proyectos/` o `/admin/`).
- Permitir creación o edición de datos desde la vista pública `/proyectos/compartido/<token>/`.
- Exponer el detalle de valuaciones o fotografías adjuntas en la vista pública (la vista pública muestra KPIs, 3 gráficos y tabla filtrable de transacciones).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Listado, creación, edición y eliminación de proyectos
Como usuario de una organización, quiero administrar los proyectos de mi organización y consultar los que me han sido compartidos junto con su balance consolidado.

- **CA-1.1 (Visibilidad doble — organización + usuario — y balance consolidado):**
  - **Given** proyectos propios de la organización activa o compartidos con ella vía `ProjectOrganizationAccess`, algunos con `ProjectUserAccess` para el usuario actual y otros sin él,
  - **When** el usuario accede a `/proyectos/`,
  - **Then** visualiza únicamente los proyectos donde tiene `ProjectUserAccess`, anotados con el balance total de todas sus transacciones (de todas las organizaciones) por pista monetaria.
- **CA-1.2 (Creación con auto-acceso del creador):**
  - **Given** un usuario `Editor` en una organización activa desbloqueada (`@requiere_cuenta`),
  - **When** envía `POST /proyectos/guardar/` con nombre válido,
  - **Then** se crea el proyecto asociado a la organización activa, se crea automáticamente su `ProjectUserAccess` y redirige a `lista_proyectos`.
- **CA-1.3 (Edición y eliminación exclusivas de la organización dueña y bloqueo `Viewer`):**
  - **Given** un proyecto compartido con la organización `A` pero perteneciente a la organización `B`, o un usuario `Viewer`,
  - **When** desde `A` se intenta editar o eliminar el proyecto, o un `Viewer` intenta mutarlo,
  - **Then** la organización no dueña recibe HTTP `404`, el `Viewer` es bloqueado por `@viewer_restricted`, y solo un `Editor` de la organización propietaria puede modificar o eliminar el proyecto.

### HU-2: Detalle consolidado de proyecto, filtros y gráficos
Como usuario autorizado de un proyecto, quiero ver su detalle consolidado con KPIs, filtros y gráficos para monitorear ingresos, gastos y saldos de todas las organizaciones participantes.

- **CA-2.1 (Detalle consolidado multi-organización y activación dinámica de monedas):**
  - **Given** un proyecto accesible (propio o compartido) con `ProjectUserAccess` para el usuario,
  - **When** accede a `/proyectos/detalle/<proj_id>/`,
  - **Then** visualiza todas las transacciones del proyecto (sin filtrar por la organización en sesión), las banderas `has_bs`/`has_usd`/`has_eur` derivadas de las cuentas de las transacciones del proyecto, los 3 gráficos ApexCharts en modo BCV (`Evolución del Balance`, `Ingresos vs Gastos`, `Gastos por Categoría`), filtros combinados (con paginación de 20/página) y el modal de transacción con selectores dinámicos de organización, cuenta, categoría y centro de costo según las organizaciones con acceso.
- **CA-2.2 (Bloqueo de proyecto sin `ProjectUserAccess`):**
  - **Given** un proyecto de la organización activa o compartido con ella donde el usuario actual **no** tiene `ProjectUserAccess`,
  - **When** intenta abrir `/proyectos/detalle/<proj_id>/`,
  - **Then** el sistema responde HTTP `404`.

### HU-3: Valuaciones del proyecto y cálculo de avance
Como usuario `Editor` con acceso al proyecto, quiero definir valuaciones en USD/BS y ver el porcentaje cubierto por los ingresos vinculados.

- **CA-3.1 (Creación, edición y eliminación de valuaciones):**
  - **Given** un usuario `Editor` con acceso al proyecto (org dueña o compartida + `ProjectUserAccess`),
  - **When** envía `POST /valuaciones/guardar/<proj_id>/` (o `/<val_id>/`) con `daily_rate > 0`, o `POST /valuaciones/eliminar/<val_id>/`,
  - **Then** `ValuationForm` calcula automáticamente el equivalente faltante (`amount_bs` o `amount_usd`), guarda o elimina la valuación y redirige a `detalle_proyecto`; si el usuario no tiene acceso al proyecto/organización al eliminar, muestra error y redirige a `lista_proyectos`, y si es `Viewer`, es bloqueado por `@viewer_restricted` y no ve botones `"Añadir Valuación"` ni edición/borrado.
- **CA-3.2 (Cálculo de avance de valuación):**
  - **Given** valuaciones asociadas a un proyecto con transacciones de ingreso positivas (`amount_usd > 0`, `real_dollars > 0` o `amount_bs > 0`) vinculadas a la valuación,
  - **When** se renderiza `detalle_proyecto` (para `Editor` o `Viewer`),
  - **Then** la sección `"Gestionar Valuaciones"` muestra cada valuación con `covered_usd` (suma de `amount_usd + real_dollars` en ingresos positivos) y porcentaje `min(round((covered / amount) * 100, 2), 100)`.

### HU-4: Enlaces públicos firmados de solo lectura y revocación
Como usuario autorizado de un proyecto, quiero generar enlaces públicos revocables protegidos por una contraseña de habilitación para compartir avances del proyecto con externos sin cuenta.

- **CA-4.1 (Generación de enlace público firmado con contraseña de habilitación):**
  - **Given** un usuario autenticado con acceso al proyecto (`_get_project_for_share`),
  - **When** envía `POST /proyectos/<proj_id>/compartir/` con `password == PROJECT_SHARE_PASSWORD`,
  - **Then** se firma un token con `signing.dumps({'proj_id': project.id}, salt=PROJECT_SHARE_SALT)`, se persiste en `ProjectShareLink`, se registra `proyecto.compartir.generado` y se devuelve JSON `200` con la URL pública y metadatos del enlace; si la contraseña es incorrecta, responde `403` registrando `proyecto.compartir.acceso_denegado`.
- **CA-4.2 (Listado y revocación global de enlaces de proyectos accesibles):**
  - **Given** un usuario autenticado,
  - **When** envía `POST /proyectos/enlaces/listar/` con la contraseña correcta o `POST /proyectos/enlaces/<link_id>/eliminar/` sobre un enlace de un proyecto con su `ProjectUserAccess`,
  - **Then** `listar_enlaces_compartidos` devuelve todos los `ProjectShareLink` de los proyectos donde tiene `ProjectUserAccess` (sin depender de la org en sesión), y `eliminar_enlace_compartido` elimina el registro registrando `proyecto.compartir.eliminado` y devolviendo `{"ok": true}`.
- **CA-4.3 (Acceso público de solo lectura y bloqueo tras revocación o manipulación):**
  - **Given** un enlace `/proyectos/compartido/<token>/`,
  - **When** un visitante anónimo (o usuario logueado) accede al URL,
  - **Then** si la firma es válida **y** el `token` existe en `ProjectShareLink`, responde `200` con `proyecto_publico.html` sin navbar ni sidebar (`hide_navbar=True`, `hide_sidebar=True`, `wide_layout=True`) mostrando KPIs, 3 gráficos y tabla filtrable/paginada de transacciones de todas las orgs del proyecto; si la firma es inválida o el registro fue eliminado, responde `404` renderizando `enlace_publico_invalido.html`.

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** La unicidad de compartición está garantizada en BD por `unique_together = ('project', 'organization')` (`ProjectOrganizationAccess`) y `unique_together = ('user', 'project')` (`ProjectUserAccess`), y la unicidad del token por `ProjectShareLink.token(unique=True)`.
- **RF-02:** Los endpoints JSON de compartición (`compartir_proyecto`, `listar_enlaces_compartidos`, `eliminar_enlace_compartido`) solo aceptan método `POST` (devolviendo `405` para otros métodos).
- **RF-03:** `proyecto_publico` no debe leer ni exigir `request.session['org_id']`, y debe permanecer excluida de redirecciones al shell del Portal (`/proyectos/compartido/` en `PALDACA_EMBED_EXCLUDED_PREFIXES`).

### Requisitos No Funcionales
- **RNF-01 (Seguridad criptográfica y revocabilidad):** `signing.dumps` utiliza `SECRET_KEY` + `PROJECT_SHARE_SALT` sin caducidad (`loads` sin `max_age`), pero exige presencia del registro `ProjectShareLink` en BD para revocación inmediata.
- **RNF-02 (Rendimiento en listado):** `lista_proyectos` calcula los balances totales por proyecto en una sola consulta mediante subconsultas `OuterRef`/`Subquery` y `Coalesce` por cada pista en `CURRENCY_TRACKS`.

---

## 6. Casos Límite
- **Generación de enlace sin organización en sesión:** `_get_project_for_share` devuelve `(None, None)` y `compartir_proyecto` responde JSON `400`, mientras que `listar_enlaces_compartidos` y `eliminar_enlace_compartido` dependen de `@requiere_cuenta` (que pasa si no hay `org_id`) y filtran por `ProjectUserAccess` sin requerir `org_id` en sesión.
- **Proyecto con transacciones exclusivamente en `EUR`:** `lista_proyectos` anota `total_balance_eur`, y `detalle_proyecto` pasa `has_eur=True` a `kpi_balances.html`; sin embargo, la plantilla `proyectos.html` solo imprime `total_balance_usd`, `total_balance_real_usd` y `total_balance_bs`, el menú de reportes de `detalle_proyecto.html` solo ofrece BCV y Dólares, y la tabla de `proyecto_publico.html` solo muestra `$` (USD/BCV).
- **Proyecto cuya valuación solo tiene `amount_bs > 0` y `amount_usd = 0`:** `detalle_proyecto` y `proyecto_publico` calculan el progreso usando `covered_bs / val.amount_bs`, pero la plantilla `detalle_proyecto.html` (línea 85) imprime `val.covered_usd / val.amount_usd`.

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Contraseña de compartir proyectos hardcodeada en código:** `PROJECT_SHARE_PASSWORD = "CashFlow-Compartir-2026"` está definida literalmente en `organizations/views.py` (línea 2154).
2. **Ausencia de `@viewer_restricted` en endpoints de enlaces compartidos (comportamiento transitorio):** `compartir_proyecto`, `listar_enlaces_compartidos` y `eliminar_enlace_compartido` tienen `@login_required` y `@requiere_cuenta`, pero **no** tienen `@viewer_restricted` (y `detalle_proyecto.html` línea 60 muestra el botón `"Compartir Proyecto"` también a usuarios `Viewer`). Decisión confirmada el 2026-12-09: estas acciones deberán restringirse únicamente a `Editor` en un cambio futuro.
3. **Soporte parcial de Euros en vistas de proyecto:** Aunque el backend (`lista_proyectos`, `detalle_proyecto`, `proyecto_publico`) calcula `EUR` y `kpi_balances.html` sí lo renderiza cuando `has_eur=True`, `templates/organizations/proyectos.html` omite `total_balance_eur`, `detalle_proyecto.html` omite las opciones de reporte `report_type=eur`, y `proyecto_publico.html` (líneas 197-208) omite la rama `amount_eur` en la tabla de transacciones.
4. **Duplicación de lógica de filtrado/valuaciones:** `detalle_proyecto` y `proyecto_publico` duplican casi íntegramente ~140 líneas de filtrado, paginación y cálculo de progreso de valuaciones, y `ValuationForm.clean()` duplica el cálculo dual de `apply_dual_currency_amounts` (incluyendo el chequeo redundante `if rate < 0:` tras `if rate <= 0:`).
5. **En `proyecto_publico` se calcula `valuations` pero `proyecto_publico.html` no las renderiza:** Solo se muestran KPIs, los 3 gráficos y la tabla de transacciones.

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (aclarado por el usuario el 2026-12-09: la generación y eliminación de enlaces compartidos deberá restringirse solo a `Editor` en una actualización futura).
