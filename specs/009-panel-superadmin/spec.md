# Especificación: Panel de Superadministración Global (`009-panel-superadmin`)

## 1. Resumen y Problema que Resuelve
Proporciona un área administrativa separada bajo `/superadmin/` exclusiva para cuentas con `is_superuser=True`, aislando completamente al superadministrador del flujo operativo de organizaciones y concentrando la administración transversal del sistema:
1. **Confinamiento del superadministrador:** Impide que un superusuario opere dentro de vistas de organizaciones (redirigiéndolo a `/superadmin/` y limpiando `org_id`/`org_name` de su sesión) y bloquea (`403`) a cualquier usuario regular.
2. **Gestión de Usuarios:** Alta, edición (incluyendo rol `Editor`/`Viewer`, contraseña opcional y banderas `is_active`/`is_staff`/`is_superuser`) y eliminación (con autoprotección frente a auto-eliminación o auto-desactivación).
3. **Gestión de Organizaciones y Wizard de Alta:** Edición, eliminación, asignación masiva de miembros (`OrganizationAccess`) y asistente atómico para crear organización + administradores (existentes o usuario nuevo) + múltiples cuentas iniciales (`BS`/`USD`/`EUR`) con sus transacciones de saldo inicial.
4. **Matriz de Accesos a Proyectos:** Administración por proyecto individual o por matriz completa (`miembros × proyectos`) de `ProjectUserAccess`, respetando usuarios de organizaciones compartidas.
5. **Gestión Manual de Tasas BCV:** Calendario interactivo mensual, consulta API interna y alta/edición/eliminación manual de tasas `USD`/`EUR` en `ExchangeRateHistory` (`source='bcv'`).
6. **Auditoría de Transacciones:** Listado paginado (30 por página) con filtros por organización, acción (`created`/`updated`/`deleted`) y descripción, más visor modal de la instantánea JSON (`snapshot`).

---

## 2. Usuarios y Actores
- **Superadministrador (`is_superuser=True`):** Único actor autorizado para acceder a `/superadmin/`. No opera como miembro dentro de organizaciones regulares.
- **Usuario regular autenticado (`is_superuser=False`):** Recibe HTTP `403 Forbidden` (`PermissionDenied`) en cualquier ruta de `/superadmin/`.
- **Visitante anónimo:** Es redirigido al formulario de inicio de sesión (`redirect_to_login`).

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Aislar mediante middleware a los superusuarios autenticados fuera del espacio operativo de organizaciones, manteniendo accesibles `/superadmin/`, `/admin/`, `/accounts/logout/`, `/accounts/password-reset/`, `/static/` y `/media/`.
- Garantizar el acceso exclusivo a `/superadmin/` con `@superadmin_required`, limpiando cualquier sesión organizacional (`org_id`, `org_name`) en cada petición.
- Proveer estadísticas globales en el dashboard (total de organizaciones, usuarios activos, accesos a organizaciones y proyectos).
- Crear atómicamente (`transaction.atomic()`) organizaciones nuevas mediante el wizard junto con sus miembros y cuentas iniciales en `BS`, `USD` o `EUR`.
- Gestionar `ProjectUserAccess` restringiendo la asignación únicamente a usuarios elegibles (miembros de la organización dueña y de organizaciones con `ProjectOrganizationAccess`), sin borrar accesos de organizaciones compartidas al guardar la matriz por organización.
- Permitir al superadministrador consultar y mantener tasas oficiales `BCV` (`USD`/`EUR`) y auditar el historial completo de `TransactionAuditLog` con su instantánea JSON.

### No-Objetivos
- Permitir que un superadministrador entre a trabajar dentro de una organización como usuario regular.
- Administrar `ProjectOrganizationAccess` (compartición entre organizaciones) desde `/superadmin/proyectos/` (actualmente la UI/endpoints de `/superadmin/proyectos/` administran `ProjectUserAccess`; `ProjectOrganizationAccess` solo se lee o se gestiona vía `/admin/`).
- Administrar Centros de Costo (`CostCenter`) dentro de las vistas anteriores de `009` (documentado como feature independiente en `specs/012-centros-costo-superadmin/`).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Confinamiento y autorización del panel superadmin
Como operador de la plataforma, quiero que los superusuarios trabajen únicamente en `/superadmin/` y que ningún usuario normal pueda entrar allí.

- **CA-1.1 (Redirección de superusuario fuera de `/superadmin/`):**
  - **Given** un usuario autenticado con `is_superuser=True`,
  - **When** navega a una ruta operativa de organizaciones (como `/`, `/home/`, `/transacciones/`) u otra ruta fuera de la lista permitida (`ALLOWED_PATH_PREFIXES`),
  - **Then** `SuperuserPanelMiddleware` lo redirige inmediatamente (`302`) a `superadmin_dashboard` (permitiendo únicamente `/superadmin/`, `/admin/`, `/accounts/logout/`, `/accounts/password-reset/`, `/static/` y `/media/`).
- **CA-1.2 (Bloqueo de usuarios normales y limpieza de sesión):**
  - **Given** un usuario regular autenticado (`is_superuser=False`) o un visitante anónimo,
  - **When** solicita cualquier vista de `/superadmin/`,
  - **Then** el anónimo es redirigido al login y el usuario regular recibe HTTP `403 Forbidden`; para el superusuario válido, `@superadmin_required` elimina `org_id` y `org_name` de su sesión antes de renderizar.

### HU-2: Administración de Usuarios
Como superadministrador, quiero crear, editar (incluyendo rol `Editor`/`Viewer` y contraseña) y eliminar usuarios sin poder bloquearme ni borrarme a mí mismo.

- **CA-2.1 (Listado, creación y edición de usuarios con rol `Profile.edit`):**
  - **Given** un superadministrador en `/superadmin/usuarios/`,
  - **When** consulta la lista o envía `POST /superadmin/usuarios/guardar/` (o `/<user_id>/`),
  - **Then** visualiza los usuarios con su rol (`Profile.edit`) y cantidad de organizaciones, crea o actualiza el `User` y sincroniza `Profile.edit`, aplicando cambio de contraseña en edición solo si se proporciona `new_password` coincidente y válida.
- **CA-2.2 (Autoprotección del superadministrador actual):**
  - **Given** un superadministrador que se edita a sí mismo o intenta eliminar su propia cuenta (`/superadmin/usuarios/eliminar/<propio_id>/`),
  - **When** procesa el `POST`,
  - **Then** en auto-edición el servidor fuerza `is_superuser=True` e `is_active=True` independientemente de lo enviado, y en auto-eliminación cancela la operación mostrando mensaje de error sin borrar la cuenta.

### HU-3: Gestión de Organizaciones, Wizard de Alta y Accesos
Como superadministrador, quiero dar de alta organizaciones completas en un solo paso atómico, editarlas, eliminarlas y administrar qué usuarios pertenecen a cada una.

- **CA-3.1 (Wizard de creación atómica con soporte AJAX y HTML):**
  - **Given** un superadministrador en `/superadmin/organizaciones/`,
  - **When** envía `POST /superadmin/organizaciones/crear/` con nombre único de organización, al menos un usuario existente (no superusuario) o datos completos de un nuevo usuario, y al menos una cuenta válida (`BS`, `USD` o `EUR`, con saldo inicial `>= 0`),
  - **Then** dentro de `transaction.atomic()` se crea la `Organization`, el usuario nuevo (si se indicó), los registros `OrganizationAccess`, cada `Account` y su transacción de saldo inicial aislada por moneda (usando tasa BCV del día); si es AJAX (`X-Requested-With: XMLHttpRequest`) responde `200` `{"ok": true, "redirect": ...}` o `400` `{"ok": false, "errors": [...]}`; si es HTML normal muestra mensajes flash y redirige.
- **CA-3.2 (Edición, eliminación y actualización de miembros de organización):**
  - **Given** una organización existente,
  - **When** el superadministrador envía `POST` a `/superadmin/organizaciones/guardar/<org_id>/`, `/eliminar/<org_id>/` o `/<org_id>/accesos/`,
  - **Then** renombra o elimina la organización, o sincroniza diferencialmente `OrganizationAccess` (agregando seleccionados y revocando desmarcados, excluyendo superusuarios del selector).

### HU-4: Accesos de Miembros a Proyectos (`ProjectUserAccess`)
Como superadministrador, quiero controlar qué usuarios elegibles tienen acceso a cada proyecto individualmente o mediante una matriz por organización.

- **CA-4.1 (Listado agrupado por organización con elegibilidad y conteo externo):**
  - **Given** organizaciones, miembros y proyectos (incluyendo proyectos compartidos vía `ProjectOrganizationAccess`),
  - **When** el superadministrador accede a `/superadmin/proyectos/`,
  - **Then** visualiza los proyectos agrupados por organización propietaria, sus usuarios asignados, usuarios elegibles (dueña + compartidas) y `outside_count` (usuarios externos con acceso).
- **CA-4.2 (Actualización de accesos por proyecto individual):**
  - **Given** un proyecto `P`,
  - **When** el superadministrador envía `POST /superadmin/proyectos/<P.id>/accesos/` con una lista de `users`,
  - **Then** concede/revoca `ProjectUserAccess` atómicamente solo para usuarios elegibles (miembros de la org dueña o de orgs con `ProjectOrganizationAccess`), ignorando con un warning a usuarios no elegibles, preservando eventuales accesos previos no elegibles, emitiendo `proyecto.accesos.actualizado` y redirigiendo a `#org-<P.organization_id>`.
- **CA-4.3 (Actualización masiva por matriz de organización):**
  - **Given** una organización `O`,
  - **When** el superadministrador envía `POST /superadmin/proyectos/matriz/<O.id>/` con pares `access="<proj_id>:<user_id>"`,
  - **Then** actualiza atómicamente `ProjectUserAccess` únicamente sobre el producto cartesiano `(proyectos propios de O) × (miembros de O)` ignorando pares inválidos/externos, preservando los accesos de usuarios pertenecientes a organizaciones compartidas, emitiendo `proyecto.accesos.matriz_actualizada` y redirigiendo a `#org-<O.id>`.

### HU-5: Gestión Manual de Tasas BCV y Auditoría de Transacciones
Como superadministrador, quiero consultar/corregir tasas BCV por fecha y auditar todas las operaciones sobre transacciones.

- **CA-5.1 (Calendario, API y CRUD de tasas BCV):**
  - **Given** un superadministrador en `/superadmin/tasas-bcv/`,
  - **When** consulta `/superadmin/tasas-bcv/api/?date=YYYY-MM-DD` o `?year=Y&month=M`, guarda (`POST /guardar/`) o elimina (`POST /eliminar/<rate_id>/`) una tasa,
  - **Then** la API responde JSON (`400` si fecha/mes/año son inválidos), `guardar_tasa_bcv` valida moneda (`USD`/`EUR`) y `rate > 0` realizando `update_or_create` con `source='bcv'` y `raw_label='Manual (Superadmin)'`, y `eliminar_tasa_bcv` borra únicamente tasas con `source='bcv'`.
- **CA-5.2 (Visor de auditoría de transacciones e instantánea JSON):**
  - **Given** registros en `TransactionAuditLog`,
  - **When** el superadministrador accede a `/superadmin/auditoria/` (con filtros opcionales `?organization=`, `?action=`, `?search=`) o solicita `/superadmin/auditoria/<log_id>/instantanea/`,
  - **Then** visualiza los eventos paginados de 30 en 30 y el parcial HTML con la instantánea completa de la transacción en el momento del evento (o mensaje informativo si el log es previo a la implementación de `snapshot`).

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** Todas las vistas de mutación de `superadmin_panel` que reciban `GET` en lugar de `POST` deben redirigir de forma segura al listado correspondiente sin ejecutar cambios.
- **RF-02:** El wizard de organizaciones valida unicidad de nombre de organización (`name__iexact`) y de nuevo usuario (`username__iexact`), y rechaza explícitamente asignar superusuarios como administradores de organización.
- **RF-03:** `_parse_wizard_accounts` descarta filas sin nombre (`not name`) para permitir que el formulario envíe filas vacías por defecto, pero exige al menos una cuenta válida con saldo `>= 0`.

### Requisitos No Funcionales
- **RNF-01 (Atomicidad):** `crear_organizacion_wizard`, `actualizar_accesos_proyecto` y `actualizar_matriz_accesos_proyectos` ejecutan todas sus escrituras dentro de `transaction.atomic()`.
- **RNF-02 (Optimización de consultas):** `organizaciones`, `usuarios`, `proyectos` y `auditoria_transacciones` utilizan `select_related`, `prefetch_related` y `Count(..., distinct=True)` para evitar consultas N+1.

---

## 6. Casos Límite
- **Superusuario accediendo a `/healthz/` autenticado:** Dado que `/healthz/` no está en `SuperuserPanelMiddleware.ALLOWED_PATH_PREFIXES`, un superusuario autenticado en el navegador es redirigido a `superadmin_dashboard` (mientras que un healthcheck anónimo recibe `200 ok`).
- **Usuario nuevo en el wizard sin `edit` explícito:** `User.objects.create_user(...)` crea el usuario y la señal `post_save` le asigna `Profile(edit='Editor')` por defecto.
- **Búsqueda en `/superadmin/auditoria/`:** Filtra únicamente por `transaction_description__icontains`, no por usuario ni por contenido interno del campo `snapshot`.

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Helper muerto `_resolve_account_amounts` en `superadmin_panel/views.py`:** Las líneas 112-121 definen `_resolve_account_amounts(usd_raw, bs_raw, rate)`, pero ninguna vista la invoca (el wizard delega directamente en `create_initial_balance_transaction`).
2. **Desalineación menor de elegibles en `organizaciones()` vs `SuperadminOrganizationWizardForm`:** `organizaciones()` pasa `'all_users': User.objects.filter(is_superuser=False)` (incluye usuarios inactivos) al contexto para el modal de `OrganizationAccessForm`, mientras que `SuperadminOrganizationWizardForm.org_users` filtra `is_superuser=False, is_active=True`.
3. **Ausencia de administración de `ProjectOrganizationAccess` en `/superadmin/proyectos/`:** El panel muestra y respeta accesos provenientes de `ProjectOrganizationAccess`, pero la relación organización↔proyecto compartida solo se crea/edita hoy desde Django Admin (`/admin/`).
4. **Eventos `debug_event` parciales:** `actualizar_accesos_proyecto` y `actualizar_matriz_accesos_proyectos` registran `proyecto.accesos.actualizado` / `proyecto.accesos.matriz_actualizada`, mientras que el CRUD de usuarios, organizaciones, wizard, tasas BCV y eliminaciones no emiten `debug_event`.
5. **Creación de organizaciones dual:** Como se confirmó en Fase 3 Lote 1, este wizard coexiste hoy con `/nueva/` en `organizations`, aunque la intención futura es centralizar el alta exclusivamente aquí.

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (la futura gestión de `CostCenter` por organización en este panel ya fue aclarada en Fase 1/2 como feature independiente posterior).
