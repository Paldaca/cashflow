# Especificación: Gestión de Centros de Costo por Organización en Superadmin (`012-centros-costo-superadmin`)

## 1. Resumen y Problema que Resuelve
El modelo `CostCenter` (`organizations/models.py`) ya se utiliza en transacciones, gráficos de torta por centro de costo en el dashboard, filtros web y reportes exportados (`PDF` y `Excel`), pero hasta ahora solo podía administrarse mediante Django Admin (`/admin/`).

Esta feature incorpora una sección dedicada en el panel de superadministración (`/superadmin/centros-costo/`) para listar, crear, editar y eliminar centros de costo asociados a cada organización (CRUD completo), manteniendo las restricciones de unicidad por organización y protegiendo la integridad de las transacciones existentes.

---

## 2. Usuarios y Actores
- **Superadministrador (`is_superuser=True`):** Único actor autorizado para consultar, crear, editar y eliminar centros de costo desde `/superadmin/centros-costo/`.
- **Usuario regular autenticado (`is_superuser=False`):** Recibe HTTP `403 Forbidden` al intentar acceder a cualquier ruta de gestión de centros de costo en `/superadmin/`; continúa seleccionando y filtrando centros de costo en transacciones/reportes según los permisos de sus organizaciones (`004`, `005`, `008`).
- **Visitante anónimo:** Redirigido al inicio de sesión por `@superadmin_required`.

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Exponer una pantalla dedicada `/superadmin/centros-costo/` accesible desde el menú lateral del superadmin, el panel de accesos rápidos en `/superadmin/` y un acceso directo por fila en `/superadmin/organizaciones/`.
- Agrupar los centros de costo por organización en acordeones buscables (por organización, código o nombre de centro de costo), con contadores globales (`organizaciones`, `centros de costo`, `organizaciones con centros de costo` y `transacciones asociadas`).
- Permitir crear, editar y eliminar (`CRUD`) centros de costo desde modales sin requerir acceso a `/admin/`.
- Validar unicidad del código por organización sin distinguir mayúsculas/minúsculas (`code__iexact`), normalizando espacios al inicio/fin y evitando cambiar la organización de un centro de costo que ya tenga transacciones asociadas.
- Mostrar en la confirmación de eliminación cuántas transacciones están vinculadas al centro de costo, advirtiendo que quedarán sin centro de costo asignado (`SET_NULL`) sin borrarse ninguna transacción.

### No-Objetivos
- Permitir que usuarios regulares (`Editor` o `Viewer`) creen, editen o eliminen centros de costo desde las vistas operativas de organización.
- Reasignar en masa transacciones desde un centro de costo eliminado hacia otro automáticamente.

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Consulta y búsqueda de centros de costo por organización
Como superadministrador, quiero visualizar todos los centros de costo agrupados por organización y buscar rápidamente por organización, código o nombre para auditar y mantener la estructura contable de cada empresa.

- **CA-1.1 (Acceso exclusivo de superadministrador y listado agrupado):**
  - **Given** un usuario autenticado con `is_superuser=True` (o un usuario regular con `is_superuser=False` / visitante anónimo),
  - **When** accede a `GET /superadmin/centros-costo/`,
  - **Then** el superadministrador obtiene HTTP `200` con las métricas globales y todas las organizaciones ordenadas alfabéticamente con sus respectivos centros de costo (`code`, `name`, conteo de transacciones); un usuario regular recibe HTTP `403 Forbidden` y un anónimo es redirigido al login.
- **CA-1.2 (Navegación desde sidebar, dashboard y listado de organizaciones):**
  - **Given** las pantallas de `superadmin_panel` (`dashboard.html`, `organizaciones.html` y `base.html`),
  - **When** se renderizan para un superadministrador,
  - **Then** muestran el enlace `Centros de Costo` en la barra lateral, una tarjeta en los accesos rápidos del dashboard y un botón por organización en `/superadmin/organizaciones/` hacia `/superadmin/centros-costo/#org-<id>` que abre automáticamente el acordeón de esa organización.
- **CA-1.3 (Filtrado en cliente y expansión/contracción):**
  - **Given** múltiples organizaciones y centros de costo en `/superadmin/centros-costo/`,
  - **When** el superadministrador escribe en el buscador o pulsa **Expandir todo** / **Contraer todo**,
  - **Then** filtra organizaciones y filas coincidentes abriendo automáticamente las secciones con resultados y ocultando las restantes.

### HU-2: Creación y edición de centros de costo
Como superadministrador, quiero crear y modificar centros de costo especificando organización, código y nombre para habilitarlos inmediatamente en el registro y análisis de transacciones.

- **CA-2.1 (Creación de centro de costo):**
  - **Given** una organización existente `O`,
  - **When** el superadministrador envía `POST /superadmin/centros-costo/guardar/` con `organization=O.id`, `code` y `name` válidos (no vacíos tras `strip()`),
  - **Then** crea el registro `CostCenter`, emite `debug_event('centro_costo.creado', ...)`, muestra mensaje de éxito y redirige a `/superadmin/centros-costo/#org-<O.id>`.
- **CA-2.2 (Validación de código único por organización y campos requeridos):**
  - **Given** un centro de costo existente en `O` con código `"CC-01"`,
  - **When** intenta crear o editar otro registro en `O` con código `"cc-01"` (diferente solo en mayúsculas/minúsculas o espacios) o deja `code`/`name` en blanco,
  - **Then** no guarda cambios, registra `debug_event('centro_costo.validacion_fallida', ...)` y muestra el error descriptivo vía `messages.error`.
- **CA-2.3 (Edición de centro de costo e integridad frente a transacciones asociadas):**
  - **Given** un centro de costo existente `CC`,
  - **When** el superadministrador envía `POST /superadmin/centros-costo/guardar/<CC.id>/` modificando `code` o `name`,
  - **Then** actualiza el registro en base de datos, emite `debug_event('centro_costo.actualizado', ...)` y redirige a `#org-<org_id>`; si intenta cambiar `organization` teniendo transacciones asociadas (`CC.transactions.exists()`), el formulario rechaza el cambio conservando la organización original.

### HU-3: Eliminación segura de centros de costo
Como superadministrador, quiero eliminar centros de costo obsoletos sabiendo cuántas transacciones quedarán desasociadas para no perder información financiera.

- **CA-3.1 (Eliminación preservando transacciones vía `SET_NULL`):**
  - **Given** un centro de costo existente `CC` asociado a `N` transacciones,
  - **When** el superadministrador envía `POST /superadmin/centros-costo/eliminar/<CC.id>/`,
  - **Then** el modal previo advierte el impacto sobre `N` transacciones (si `N > 0`), el servidor elimina `CC` en `transaction.atomic()`, las `N` transacciones permanecen intactas con `cost_center=None`, registra `debug_event('centro_costo.eliminado', ...)` y redirige a `#org-<org_id>` con mensaje de confirmación.

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** Los métodos HTTP `GET` sobre endpoints de mutación (`/guardar/`, `/guardar/<id>/`, `/eliminar/<id>/`) deben redirigir a `superadmin_centros_costo` sin alterar datos.
- **RF-02:** El listado dentro de cada organización ordena los centros de costo por `code` ascendente y luego por `name` ascendente.

### Requisitos No Funcionales
- **RNF-01:** La carga de centros de costo usa `select_related('organization')` y anotación `Count('transactions', distinct=True)` para evitar consultas N+1 al renderizar métricas y contadores por fila.
- **RNF-02:** Todas las plantillas y respuestas siguen el sistema visual `cf-*` / `sa-*` y la protección CSRF de Django, sin comentarios Django `{# #}` multilínea (`constitution.md` R4.4).

---

## 6. Casos Límite
- **Organización sin centros de costo:** Se muestra igualmente en el acordeón con contador `0 centros de costo`, estado vacío informativo y botón directo para agregar su primer centro de costo.
- **Mismo código en distintas organizaciones:** Permitido (`unique_together = ('organization', 'code')`), por lo que `"CC-01"` puede existir simultáneamente en `Org A` y `Org B`.
- **Centro de costo con 0 transacciones que cambia de organización en edición:** Permitido mientras `not instance.transactions.exists()` y el nuevo par `(organization, code)` no colisione.

---

## 7. Observaciones y Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (especificación completa conforme al alcance definido por el usuario para gestión en `superadmin_panel`).
