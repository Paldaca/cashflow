# Especificación: Gestión de Organizaciones, Alcance por Sesión y Configuración de Interfaz (`003-organizaciones-y-alcance-sesion`)

## 1. Resumen y Problema que Resuelve
CashFlow permite que un mismo usuario pertenezca y opere en múltiples organizaciones independientes sin exponer identificadores de organización en cada URL operativa.

Esta funcionalidad resuelve:
1. El descubrimiento y selección de la organización activa de trabajo por parte del usuario autenticado (`Mis Organizaciones`), almacenando el contexto activo en su sesión y permitiendo cambiar o salir de organización en cualquier momento.
2. La creación rápida de una nueva organización por usuarios con rol `Editor`, otorgándole acceso inmediato a su creador.
3. La protección guiada de organizaciones recién creadas (sin cuentas ni proyectos compartidos accesibles), bloqueando el acceso prematuro a secciones dependientes (`Transacciones`, `Reportes`, `Proyectos`) y redirigiendo a `Mis Cuentas` con un mensaje explicativo e indicadores visuales de candado en el menú lateral.
4. La pantalla de `Configuración` dentro de la organización activa para personalizar preferencias visuales del navegador (moneda principal `USD`/`BS`, apariencia `Claro`/`Oscuro`, visibilidad del gráfico de centros de costo) y enlazar a la administración de categorías.

---

## 2. Usuarios y Actores
- **Usuario `Editor`:** Puede listar sus organizaciones, crear nuevas organizaciones, seleccionar una organización activa, cambiar de organización y guardar preferencias en `Configuración`.
- **Usuario `Viewer`:** Puede listar y seleccionar las organizaciones a las que tiene acceso y navegar en modo lectura, pero no puede crear organizaciones ni dispone del botón `Guardar cambios` en la pantalla de `Configuración`.
- **Superadministrador (`is_superuser`):** No utiliza este flujo (es redirigido automáticamente a `/superadmin/`, donde también se limpia cualquier `org_id`/`org_name` de su sesión).

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Mostrar al usuario únicamente las organizaciones en las que posee membresía (`OrganizationAccess`), destacando cuál está actualmente seleccionada en sesión.
- Establecer y limpiar de forma explícita la organización activa en sesión (`org_id`, `org_name`).
- Permitir a usuarios `Editor` crear una organización asignándoles membresía automática.
- Bloquear la navegación a transacciones, exportaciones y proyectos mientras la organización activa no tenga ninguna cuenta propia ni ningún proyecto accesible al usuario, guiando hacia `Mis Cuentas`.
- Permitir configurar en el cliente preferencias de moneda por defecto, tema claro/oscuro y visualización del gráfico de gastos por centro de costo.

### No-Objetivos
- Invitar o revocar miembros de una organización desde la interfaz de usuario regular (la gestión de membresías `OrganizationAccess` se realiza desde `/superadmin/` o `/admin/`).
- Persistir las preferencias de apariencia/moneda en base de datos por usuario u organización (viven exclusivamente en `localStorage` del navegador).
- Editar o eliminar organizaciones desde el flujo regular (reservado a `/superadmin/organizaciones/`).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Selección y cambio de organización activa
Como usuario con acceso a una o varias organizaciones, quiero elegir con cuál organización trabajar y poder volver al selector cuando necesite cambiar de contexto.

- **CA-1.1 (Listado acotado por membresía en `Mis Organizaciones`):**
  - **Given** un usuario regular autenticado con accesos a determinadas organizaciones (o a ninguna),
  - **When** accede a `/` (`dashboard`),
  - **Then** visualiza sin barra lateral únicamente las tarjetas de las organizaciones vinculadas a su usuario (o un estado vacío invitando a crear su primera organización), marcando con distintivo `"Seleccionada"` aquella que coincida con su sesión actual.
- **CA-1.2 (Selección válida de organización):**
  - **Given** un usuario autenticado con acceso a una organización `X`,
  - **When** accede a `/seleccionar/<X.id>/`,
  - **Then** el sistema guarda `org_id` y `org_name` en su sesión y lo redirige al resumen financiero (`home_organizacion`, `/home/`).
- **CA-1.3 (Intento de seleccionar organización ajena o inexistente):**
  - **Given** un usuario autenticado que no posee acceso a la organización `Y` (o `Y` no existe),
  - **When** intenta acceder a `/seleccionar/<Y.id>/`,
  - **Then** el sistema responde HTTP `404` sin modificar la organización activa en sesión.
- **CA-1.4 (Salida de la organización activa):**
  - **Given** un usuario con una organización activa en sesión,
  - **When** accede a `/salir/` (opción `"Mis Organizaciones"` del menú de usuario),
  - **Then** se eliminan `org_id` y `org_name` de la sesión y es redirigido a `/` (`dashboard`).
- **CA-1.5 (Redirección cuando falta organización en sesión):**
  - **Given** un usuario autenticado sin `org_id` en sesión,
  - **When** accede directamente a una vista que requiere contexto organizacional (como `/configuracion/`),
  - **Then** es redirigido al selector de organizaciones (`dashboard` o `home_organizacion` según la vista).

### HU-2: Creación de organización desde el selector
Como usuario `Editor`, quiero crear una nueva organización para comenzar a llevar su control de gastos.

- **CA-2.1 (Creación exitosa y auto-asignación de acceso):**
  - **Given** un usuario autenticado con rol `Editor`,
  - **When** envía `POST /nueva/` con un `nombre` no vacío,
  - **Then** se crea la organización, se registra automáticamente su acceso (`OrganizationAccess`), se muestra el mensaje `"Organización '<nombre>' creada con éxito."` y se redirige a `dashboard`.
- **CA-2.2 (Validación de nombre obligatorio y restricción `Viewer`):**
  - **Given** un usuario `Editor` que envía `nombre` vacío, o un usuario `Viewer` que intenta acceder a `/nueva/`,
  - **When** procesa la petición,
  - **Then** en el primer caso muestra el mensaje de error indicando que el nombre es obligatorio sin crear registro, y en el segundo caso `@viewer_restricted` bloquea el acceso con mensaje de solo lectura.

### HU-3: Bloqueo guiado de organizaciones sin cuentas ni proyectos accesibles
Como usuario que entra a una organización recién creada, quiero que el sistema me indique claramente que primero debo abrir una cuenta antes de entrar a secciones vacías que requieren cuentas para operar.

- **CA-3.1 (Redirección a `Mis Cuentas` con aviso e icono de candado en sidebar):**
  - **Given** una organización activa sin cuentas propias y sin proyectos accesibles para el usuario actual,
  - **When** el usuario intenta entrar a `Transacciones`, `Crear transacción`, `Exportar PDF/XLSX`, `Proyectos`, `Crear proyecto` o `Listar enlaces compartidos`,
  - **Then** el sistema bloquea el acceso redirigiendo (`302`) a `Mis Cuentas` (`/cuentas/`) con el aviso `"Primero debes abrir una cuenta. Crea una cuenta en Bolívares, Dólares o Euros y podrás empezar a registrar transacciones y proyectos."`, y el sidebar marca `Transacciones` y `Proyectos` con clase `is-locked` e icono de candado, manteniendo accesibles `Inicio`, `Mis Cuentas` y `Configuración`.
- **CA-3.2 (Desbloqueo al existir cuenta en cualquier moneda):**
  - **Given** una organización activa que posee al menos una cuenta propia en `BS`, `USD` o `EUR` (las cuentas de otras organizaciones no cuentan),
  - **When** el usuario navega a `Transacciones` o `Proyectos`,
  - **Then** las secciones responden HTTP `200` y desaparece la marca `is-locked` del menú lateral.
- **CA-3.3 (Excepción de desbloqueo por proyecto compartido con acceso del usuario):**
  - **Given** una organización sin cuentas propias pero que tiene un proyecto propio o compartido por otra organización **y** el usuario actual cuenta con acceso individual (`ProjectUserAccess`) a dicho proyecto,
  - **When** el usuario navega a `Proyectos` o `Transacciones`,
  - **Then** las secciones quedan desbloqueadas (HTTP `200`, sin `is-locked`); si el proyecto está compartido con la organización pero el usuario actual **no** tiene `ProjectUserAccess`, las secciones permanecen bloqueadas (`302` a `lista_cuentas`).

### HU-4: Preferencias de visualización en `Configuración`
Como usuario dentro de una organización activa, quiero ajustar la moneda preferida, el tema visual y el gráfico de centros de costo, o ir a la administración de categorías.

- **CA-4.1 (Portada de Configuración y preferencias en cliente):**
  - **Given** un usuario autenticado con organización activa en sesión,
  - **When** abre `/configuracion/`,
  - **Then** visualiza los selectores de `Preferencia de Moneda` (`USD`/`BS`), `Apariencia` (`light`/`dark`), `Gráficos del Dashboard` (`yes`/`no` para centro de costo) y la tarjeta `Categorías` con el conteo actual de categorías de la organización y enlace a `/configuracion/categorias/`.
- **CA-4.2 (Guardado de preferencias para `Editor` vs. ocultación en `Viewer`):**
  - **Given** un usuario `Editor` en `/configuracion/`,
  - **When** pulsa `Guardar cambios`,
  - **Then** se guardan `currency_pref`, `theme_pref` y `show_costcenter_chart` en `localStorage`, se aplica el tema sin parpadeo (`data-theme` en `<html>`) y tras `800 ms` redirige a `home_organizacion`; si el usuario es `Viewer`, el botón `Guardar cambios` no se renderiza.

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** La unicidad de membresía usuario-organización debe estar garantizada a nivel de modelo (`unique_together = ('user', 'organization')`).
- **RF-02:** El bloqueo de organización sin cuentas debe registrar el evento estructurado `organizacion.sin_cuentas.acceso_bloqueado` indicando `org_id`, `user_id` y nombre de la vista.
- **RF-03:** El tema visual guardado en `localStorage` (`theme_pref`) debe aplicarse mediante un script inline en `<head>` antes del pintado del `<body>` para evitar parpadeo (FOUC).

### Requisitos No Funcionales
- **RNF-01 (Eficiencia de consultas en context processor):** `organizations.context_processors.estado_cuentas` no debe ejecutar consultas SQL si el usuario es anónimo o no tiene `org_id` en sesión, y solo debe evaluar la subconsulta de proyectos compartidos cuando `Account.objects.filter(organization_id=org_id).exists()` sea `False`.

---

## 6. Casos Límite
- **Eliminación de la última cuenta de una organización:** Tan pronto como la organización vuelve a quedarse con 0 cuentas (y sin proyectos accesibles al usuario), `@requiere_cuenta` y `estado_cuentas` reactivan de inmediato el bloqueo y los candados del sidebar.
- **Organización eliminada mientras un usuario la tenía seleccionada en sesión:** Cualquier vista que ejecute `get_object_or_404(Organization, id=org_id)` responderá `404` hasta que el usuario visite `/salir/` o seleccione otra organización en `/`.
- **Preferencias en `localStorage` compartidas entre organizaciones en el mismo navegador:** Las claves `currency_pref`, `theme_pref` y `show_costcenter_chart` no están prefijadas por `org_id` ni `user_id`, por lo que aplican a nivel de navegador para cualquier organización que se abra en él.

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Validación de `OrganizationAccess` solo al seleccionar:** `seleccionar_organizacion` verifica `OrganizationAccess`, pero vistas posteriores como `home_organizacion` o `configuracion` leen `request.session['org_id']` y consultan `Organization(id=org_id)` sin revalidar en cada request que la fila `OrganizationAccess` siga existiendo si un superadministrador revoca el acceso mientras la sesión está viva.
2. **Nombre de organización cacheado en sesión (`org_name`):** Si un superadministrador renombra la organización, `request.session['org_name']` conserva el nombre anterior en navbar y subtítulos hasta que el usuario vuelva a ejecutar `seleccionar_organizacion`.
3. **Botón `"Crear Organización"` visible para `Viewer` en `dashboard.html`:** La plantilla `templates/organizations/dashboard.html` muestra el enlace a `crear_organizacion` también a usuarios `Viewer`, quienes al pulsarlo son rechazados por `@viewer_restricted` en servidor.
4. **Usuarios `Viewer` sin botón `Guardar cambios` para preferencias locales:** Aunque `configuracion.html` solo escribe en `localStorage` del navegador (incluyendo modo oscuro/claro), oculta `#save-config` bajo `{% if not user_is_viewer %}`, impidiendo que un `Viewer` guarde el modo oscuro desde la UI.
5. **Creación de organización sin `ModelForm`:** `crear_organizacion` lee `request.POST.get('nombre')` directamente sin hacer `.strip()`, por lo que una cadena de solo espacios (`"   "`) sería evaluada como truthy.
6. **Creación autoservicio `/nueva/` como flujo transitorio:** La creación de organizaciones desde `/nueva/` por usuarios `Editor` está activa hoy, pero la intención futura del producto es centralizar el alta de organizaciones exclusivamente en `/superadmin/` (cambio diferido).

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (aclarado por el usuario el 2026-12-09: la creación de organizaciones pasará preferiblemente a ser exclusiva del superadmin en un cambio futuro).
