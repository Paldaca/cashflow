# Especificación: Autenticación, Recuperación de Contraseña y Perfiles de Rol (`001-autenticacion-y-perfiles`)

## 1. Resumen y Problema que Resuelve
Proporciona la gestión de identidad, autenticación por sesión, autorregistro, cierre de sesión, recuperación autoservicio de contraseña iniciada por nombre de usuario y el modelo de autorización global por rol (`Editor` vs. `Viewer`, más distinción de `Superuser`) sobre el que operan todas las demás funcionalidades de CashFlow.

Resuelve tres necesidades operativas reales:
1. Autenticar usuarios locales redirigiendo según su tipo de cuenta (flujo organizacional vs. panel de superadministración) con mensajes claros en español.
2. Permitir que usuarios que conocen su `username` —pero no necesariamente recuerdan qué correo tienen asociado o cuya cuenta carece de correo— puedan recuperar su contraseña o recibir instrucciones explícitas de acudir al administrador.
3. Restringir de manera transversal las operaciones de escritura para cuentas de solo lectura (`Viewer`) tanto en servidor como en interfaz.

---

## 2. Usuarios y Actores
- **Visitante anónimo:** Usuario no autenticado que accede al formulario de inicio de sesión, al formulario de registro o al flujo de restablecimiento de contraseña.
- **Usuario regular `Editor`:** Usuario autenticado (`is_superuser=False`) cuyo perfil tiene rol `Editor` (valor por defecto al crearse la cuenta), habilitado para crear, editar y eliminar recursos dentro de sus organizaciones/proyectos.
- **Usuario regular `Viewer`:** Usuario autenticado (`is_superuser=False`) cuyo perfil tiene rol `Viewer`, con acceso de solo lectura.
- **Superadministrador (`is_superuser=True`):** Usuario autenticado con privilegios globales que al iniciar sesión es dirigido directamente al panel de superadministración y nunca es tratado como `Viewer`.

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Autenticar credenciales locales mediante sesión HTTP mostrando errores claros sin revelar en el login si el `username` existe cuando falla la contraseña.
- Permitir el cierre de sesión mediante petición `POST` redirigiendo al login.
- Permitir el registro de nuevas cuentas locales con inicio de sesión inmediato.
- Proveer un flujo de restablecimiento de contraseña por `username` con tres desenlaces explícitos (correo enviado con dirección enmascarada, cuenta sin correo registrado, usuario inexistente/inactivo), límite de intentos por sesión y enlace firmado de un solo uso con caducidad temporal.
- Garantizar que todo usuario posea un perfil con rol (`Editor` o `Viewer`) e impedir mutaciones de usuarios `Viewer`.

### No-Objetivos
- Autenticación federada / Single Sign-On (SSO) con el Portal Paldaca (documentada únicamente como playbook futuro, no activa en el sistema actual).
- Autenticación multifactor (2FA/MFA) o inicio de sesión con proveedores OAuth externos.
- Roles distintos por organización para un mismo usuario (el rol `Editor`/`Viewer` actual es global por usuario, no por organización).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Inicio y cierre de sesión
Como usuario del sistema, quiero iniciar y cerrar sesión de forma segura para acceder únicamente al espacio que corresponde a mi cuenta.

- **CA-1.1 (Login exitoso de usuario regular):**
  - **Given** un usuario activo no superusuario con credenciales válidas,
  - **When** envía el formulario de inicio de sesión,
  - **Then** el sistema inicia su sesión y lo redirige al selector de organizaciones (`dashboard`) o a la ruta interna válida indicada en `next`.
- **CA-1.2 (Login exitoso de superadministrador):**
  - **Given** un usuario activo con `is_superuser=True`,
  - **When** inicia sesión (o visita la pantalla de login estando ya autenticado),
  - **Then** el sistema lo redirige directamente al panel de superadministración (`superadmin_dashboard`).
- **CA-1.3 (Credenciales inválidas sin enumeración en login):**
  - **Given** un visitante anónimo en la pantalla de login,
  - **When** envía una contraseña incorrecta para un usuario existente o un nombre de usuario inexistente,
  - **Then** permanece no autenticado (HTTP `200`), visualiza el mismo mensaje `"Usuario o contraseña incorrectos. Verifica los datos e inténtalo de nuevo."` y mantiene visible el enlace para restablecer contraseña.
- **CA-1.4 (Bloqueo de usuario inactivo en login):**
  - **Given** una cuenta con `is_active=False`,
  - **When** intenta iniciar sesión con su contraseña correcta,
  - **Then** el sistema rechaza el acceso (HTTP `200`), mantiene la sesión anónima y muestra un error de formulario no asociado a campo.
- **CA-1.5 (Cierre de sesión):**
  - **Given** un usuario autenticado,
  - **When** envía la solicitud `POST` de cierre de sesión,
  - **Then** su sesión se invalida y es redirigido a la pantalla de inicio de sesión (`login`).

### HU-2: Registro de nueva cuenta
Como nuevo usuario, quiero registrar una cuenta con mi nombre, apellido, correo, usuario y contraseña para ingresar inmediatamente a la plataforma.

- **CA-2.1 (Registro exitoso y auto-login):**
  - **Given** un visitante anónimo en `/accounts/registro/`,
  - **When** envía datos válidos (`username` único, `first_name`, `last_name`, `email` válido y contraseñas conformes a las reglas de seguridad),
  - **Then** se crea el usuario activo con perfil `Editor` por defecto, se inicia su sesión automáticamente, se muestra el mensaje `"Registro exitoso. ¡Bienvenido!"` y se redirige a `dashboard`.
- **CA-2.2 (Registro con datos inválidos):**
  - **Given** un visitante anónimo en `/accounts/registro/`,
  - **When** envía datos incompletos, contraseñas débiles/no coincidentes o un `username` ya existente,
  - **Then** no se crea la cuenta y se renderiza nuevamente el formulario mostrando los errores de validación por campo.

### HU-3: Recuperación de contraseña iniciada por nombre de usuario
Como usuario que olvidó su contraseña, quiero solicitar un enlace de recuperación indicando mi nombre de usuario para definir una nueva clave o saber si debo contactar al administrador.

- **CA-3.1 (Envío de enlace y correo enmascarado):**
  - **Given** una cuenta activa con correo electrónico registrado (ej. `ana@ejemplo.com`),
  - **When** solicita el restablecimiento ingresando su `username`,
  - **Then** el sistema envía un correo con un enlace firmado de recuperación (con asunto en una sola línea), redirige a la pantalla de confirmación y muestra el correo destino enmascarado (ej. `an***@ejemplo.com`) sin exponer la dirección completa.
- **CA-3.2 (Cuenta activa sin correo registrado):**
  - **Given** una cuenta activa cuyo campo `email` está vacío,
  - **When** solicita el restablecimiento ingresando su `username`,
  - **Then** no se envía ningún correo y el sistema redirige a la pantalla informativa que indica contactar al administrador.
- **CA-3.3 (Usuario inexistente o inactivo en solicitud de reset):**
  - **Given** un `username` que no existe o pertenece a una cuenta con `is_active=False`,
  - **When** se envía el formulario de solicitud de restablecimiento,
  - **Then** no se envía ningún correo y el formulario responde HTTP `200` con el error `"No existe una cuenta activa con ese nombre de usuario."` en el campo `username`.
- **CA-3.4 (Cambio efectivo de contraseña e invalidación de segundo uso):**
  - **Given** un enlace válido recibido por correo dentro de su ventana de vigencia,
  - **When** el usuario abre el enlace, define una nueva contraseña válida y confirma,
  - **Then** la contraseña se actualiza permitiendo iniciar sesión con la nueva clave, el sistema redirige a la pantalla de finalización y cualquier intento posterior de reutilizar ese mismo enlace (o un token alterado) es rechazado como enlace inválido.
- **CA-3.5 (Límite de solicitudes repetidas por sesión):**
  - **Given** un cliente que ya alcanzó el máximo de solicitudes permitidas en la ventana temporal de su sesión (`5` intentos en `3600` segundos por defecto),
  - **When** envía una nueva solicitud de restablecimiento,
  - **Then** el sistema bloquea el envío sin despachar correo, responde HTTP `200` y muestra el aviso `"Has hecho demasiadas solicitudes seguidas. Espera un momento antes de volver a intentarlo."`.

### HU-4: Control de permisos por perfil (`Editor` vs. `Viewer`)
Como administrador de negocio, quiero que los usuarios con rol `Viewer` puedan consultar información sin poder ejecutar acciones de creación, edición ni eliminación.

- **CA-4.1 (Provisión automática de perfil y contexto de permisos):**
  - **Given** cualquier cuenta de usuario creada (o preexistente sin fila de perfil),
  - **When** se guarda el usuario o accede autenticado a cualquier vista/plantilla,
  - **Then** existe un perfil asociado con rol `Editor` por defecto y el contexto de plantilla expone su rol efectivo (`user_is_viewer`, `user_is_editor`, `user_role`), tratando siempre a un superusuario como `Editor` (`user_is_viewer=False`).
- **CA-4.2 (Bloqueo de mutaciones para rol `Viewer`):**
  - **Given** un usuario autenticado no superusuario cuyo rol de perfil es `Viewer` (incluso con variaciones de mayúsculas o espacios laterales),
  - **When** intenta ejecutar una acción protegida de creación, edición o eliminación,
  - **Then** la operación no se ejecuta, se registra un mensaje de error explicando que su cuenta es de solo lectura y es redirigido de forma segura a la página de origen del mismo host (o a `dashboard` si el `Referer` falta o apunta a otro dominio).

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** Todas las pantallas de autenticación (`login`, `registro` y las cinco vistas de `password-reset`) deben renderizarse con layout centrado sin barra de navegación superior ni menú lateral (`hide_navbar=True`, `hide_sidebar=True`).
- **RF-02:** El enmascaramiento de correo en la confirmación de recuperación debe conservar los primeros 2 caracteres del nombre local cuando tenga más de 2 caracteres, o 1 carácter si tiene 1–2 caracteres, seguidos de `***@<dominio>`.
- **RF-03:** Si el envío SMTP del correo de recuperación lanza una excepción (timeout, credenciales o servidor caído), la vista debe capturar el fallo, registrar el evento de error y mostrar un mensaje amigable en español sin exponer trazas internas al usuario.
- **RF-04:** Las contraseñas definidas en registro y en restablecimiento deben validarse contra los cuatro validadores estándar configurados (similitud con atributos del usuario, longitud mínima, contraseñas comunes y contraseñas exclusivamente numéricas).

### Requisitos No Funcionales
- **RNF-01 (Seguridad y caducidad):** El enlace de restablecimiento caduca tras `PASSWORD_RESET_TIMEOUT` (`3600` s = 1 hora por defecto).
- **RNF-02 (Rate limiting ligero):** Máximo `PASSWORD_RESET_MAX_INTENTOS` (`5`) solicitudes por sesión cada `PASSWORD_RESET_VENTANA_SEGUNDOS` (`3600` s), sin requerir backend externo de caché.
- **RNF-03 (Timeouts externos):** El despacho de correo SMTP respeta un timeout máximo de `EMAIL_TIMEOUT` (`10` s por defecto).
- **RNF-04 (Seguridad de redirecciones):** El retorno tras bloqueo de `Viewer` valida estrictamente host y esquema HTTPS para impedir open redirects vía cabecera `Referer`.

---

## 6. Casos Límite
- **Usuario existente sin objeto `Profile` previo en BD:** Tanto `save_user_profile`, `viewer_restricted` como `user_permissions` crean el `Profile` al vuelo (`get_or_create`) con rol `'Editor'` en lugar de fallar con `RelatedObjectDoesNotExist`.
- **Recarga de la pantalla `password_reset_sent`:** El correo enmascarado se extrae de la sesión con `pop()`, por lo que al recargar la página ya no está en sesión y la plantilla muestra un texto genérico de respaldo sin fallar.
- **Nombre local de correo muy corto (1 o 2 letras, ej. `a@dominio.com` o `ab@dominio.com`):** El enmascarador muestra solo 1 carácter visible (`a***@dominio.com`), o `***` si la cadena careciera de dominio.
- **Valor de `Profile.edit` con espacios o distinta capitalización (ej. `" viewer "`):** Se normaliza con `.strip().lower()` antes de evaluar restricciones.
- **Superusuario abriendo enlace de `password-reset` con sesión activa:** Aunque los superusuarios son confinados a `/superadmin/`, el prefijo `/accounts/password-reset/` está explícitamente permitido para que no sean rebotados antes de cambiar su clave.

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Autorregistro público abierto pero oculto en el login:** La ruta `/accounts/registro/` está activa, no exige autenticación y crea usuarios con rol `'Editor'` e inicio de sesión inmediato, pero `templates/accounts/login.html` no muestra ningún enlace hacia `/accounts/registro/` (solo enlaza a `Restablecer contraseña`). Aunque un nuevo usuario registrado sin `OrganizationAccess` verá su tablero vacío, sí puede invocar `crear_organizacion` (`/nueva/`) porque recibe rol `Editor` por defecto.
2. **Enumeración intencional de usuarios en `solicitar_reset` vs. protección contra enumeración en `login`:** Mientras que el login devuelve idéntico mensaje para usuario inexistente y contraseña errónea, `solicitar_reset` informa explícitamente cuando un `username` no existe o está inactivo, y cuando no posee correo registrado. Además, en `login`, una cuenta inactiva (`is_active=False`) con contraseña correcta recibe el mensaje distinto `"Esta cuenta está desactivada. Contacta al administrador."` (comportamiento nativo de `AuthenticationForm` cuando `AllowAllUsersModelBackend` no se usa, aunque en Django 5 `ModelBackend` por defecto rechaza usuarios inactivos en `authenticate()` devolviendo `invalid_login` salvo configuración específica).
3. **Throttling basado en cookie de sesión:** Como advierte la propia documentación interna del código, el límite de intentos de restablecimiento vive en `request.session`, por lo que un cliente que descarte cookies entre peticiones puede eludirlo.
4. **Volumen de eventos de log en `user_permissions`:** El context processor `accounts.context_processors.user_permissions` invoca `debug_event("context_processor.permissions", ...)` en cada renderizado de plantilla de un usuario autenticado.
5. **Rol `Editor`/`Viewer` global:** `Profile` es `OneToOneField(User)`, por lo que un usuario que pertenezca a múltiples organizaciones tiene el mismo rol (`Editor` o `Viewer`) en todas ellas.
6. **Alta de usuarios en operación real (`registro` legacy vs. `superadmin_panel`):** El alta operativa de usuarios y la asignación de su rol (`Editor`/`Viewer`) se realizan desde `/superadmin/usuarios/` (feature `009-panel-superadmin`). La ruta pública `/accounts/registro/` permanece activa en el código pero sin enlace desde `login.html` y debe tratarse como flujo legacy no utilizado en producción.

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (aclarado por el usuario el 2026-12-09: el registro y la asignación de rol se realizan desde `superadmin_panel`).
