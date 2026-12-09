# Plan Técnico (Estado Actual): Autenticación, Recuperación de Contraseña y Perfiles de Rol (`001-autenticacion-y-perfiles`)

## 1. Enfoque Técnico y Arquitectura
La feature se implementa en la aplicación Django `accounts/` apoyándose en el subsistema nativo `django.contrib.auth` (sesiones en servidor, modelo `auth.User`, tokens firmados `default_token_generator` y envío de correo con `django.core.mail.send_mail`).

La arquitectura combina:
- **Modelo de extensión 1:1 (`Profile`):** Sincronizado automáticamente mediante señales `post_save` sobre `User` para almacenar el rol global `edit` (`Editor` / `Viewer`).
- **Vistas híbridas (CBVs de `django.contrib.auth` + FBVs propias):** `LoginView`, `ResetConfirmView` y `ResetCompleteView` extienden las vistas estándar de Django inyectando banderas de layout (`hide_navbar`, `hide_sidebar`) y redirección diferenciada para superusuarios; `registro` y `solicitar_reset` se implementan como Function-Based Views para controlar logging estructurado, throttling en sesión y bifurcación por existencia de correo.
- **Autorización transversal en dos capas:**
  1. Servidor: decorador `@viewer_restricted` aplicado sobre vistas mutantes en `organizations/`.
  2. Presentación: context processor `accounts.context_processors.user_permissions` que inyecta `user_is_viewer`, `user_is_editor` y `user_role` en todas las plantillas (y variables globales `window.userRole`, `window.userIsViewer`, `window.userIsEditor` en `templates/base.html`).

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `accounts/models.py` | Modelo `Profile` (`OneToOneField` a `User`, campo `edit`) y receptores `post_save` (`create_user_profile`, `save_user_profile`). |
| `accounts/migrations/0001_initial.py`, `0002_alter_profile_id.py` | Migraciones del esquema de `Profile` (`BigAutoField`). |
| `accounts/forms.py` | Formularios `LoginForm`, `RegistroForm`, `SolicitarResetForm` y `NuevaPasswordForm` con clases CSS `cf-input` y mensajes en español. |
| `accounts/views.py` | `LoginView`, `registro`, `solicitar_reset`, `_throttle_superado`, `_enmascarar_email`, `_enviar_correo_reset`, `PasswordResetSentView`, `PasswordResetNoEmailView`, `ResetConfirmView`, `ResetCompleteView`. |
| `accounts/urls.py` | Rutas bajo prefijo `/accounts/`: `registro/`, `login/`, `logout/` y las 5 rutas de `password-reset/`. |
| `accounts/decorators.py` | Decorador `@viewer_restricted` con validación segura de `HTTP_REFERER`. |
| `accounts/context_processors.py` | Context processor `user_permissions`. |
| `CashFlow/settings.py` | `AUTH_PASSWORD_VALIDATORS`, `LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL`, ajustes `EMAIL_*` y `PASSWORD_RESET_*`. |
| `templates/accounts/login.html` | Pantalla de login con renderizado explícito de `form.non_field_errors` (`.auth-form-error`) y enlace a `password_reset`. |
| `templates/accounts/registro.html` | Formulario de autorregistro de usuario. |
| `templates/accounts/password_reset_form.html` | Paso 1 de recuperación (ingreso de `username`). |
| `templates/accounts/password_reset_sent.html` | Confirmación de envío mostrando `email_enmascarado`. |
| `templates/accounts/password_reset_no_email.html` | Aviso para cuentas sin correo electrónico asociado. |
| `templates/accounts/password_reset_confirm.html` | Paso 2 de recuperación (definición de nueva contraseña o aviso de enlace inválido). |
| `templates/accounts/password_reset_complete.html` | Confirmación final de cambio de contraseña. |
| `templates/accounts/email/password_reset_subject.txt`, `password_reset_body.txt` | Plantillas en texto plano del correo SMTP de recuperación. |
| `static/css/accounts/auth.css` | Estilos del contenedor centrado (`auth-card`, `auth-form-error`, `auth-logo`). |
| `accounts/test_login.py` | Pruebas automatizadas del login y manejo de credenciales/estado inactivo. |
| `accounts/test_password_reset.py` | Pruebas automatizadas de los tres desenlaces de recuperación, consumo único de token y throttling. |
| `accounts/tests.py` | Archivo placeholder vacío generado por Django. |

---

## 3. Modelo de Datos y Contratos

### Esquema de Base de Datos (`accounts_profile`)
- `id`: `BigAutoField` (PK).
- `user_id`: `OneToOneField` → `auth_user.id` (`on_delete=CASCADE`, `related_name='profile'`).
- `edit`: `CharField(max_length=10, choices=[('Editor', 'Editor'), ('Viewer', 'Viewer')], default='Editor')`.

### Contratos HTTP (bajo `/accounts/`)
| Método y Ruta | Nombre URL | Entrada | Respuesta / Efecto |
|---------------|------------|---------|--------------------|
| `GET/POST /accounts/login/` | `login` | `username`, `password`, `next` opcional | `302` a `superadmin_dashboard` (si `is_superuser`) o `dashboard`/`next`; `200` con `non_field_errors` si falla. |
| `POST /accounts/logout/` | `logout` | `csrfmiddlewaretoken` | Cierra sesión y responde `302` a `login` (`LOGOUT_REDIRECT_URL`). |
| `GET/POST /accounts/registro/` | `registro` | `username`, `first_name`, `last_name`, `email`, `password1`, `password2` | Crea `User` + `Profile(edit='Editor')`, autentica sesión y redirige `302` a `dashboard`. |
| `GET/POST /accounts/password-reset/` | `password_reset` | `username` | `302` a `password_reset_sent` (si activo con email), `302` a `password_reset_no_email` (si activo sin email), o `200` con error/mensaje flash (inexistente, throttle o fallo SMTP). |
| `GET /accounts/password-reset/enviado/` | `password_reset_sent` | Sesión `password_reset_email` (consumida con `pop`) | `200` con plantilla de confirmación y correo enmascarado. |
| `GET /accounts/password-reset/sin-correo/` | `password_reset_no_email` | — | `200` indicando contactar al administrador. |
| `GET/POST /accounts/password-reset/<uidb64>/<token>/` | `password_reset_confirm` | `new_password1`, `new_password2` | Valida token (`PasswordResetConfirmView`), guarda contraseña y redirige `302` a `password_reset_complete`. |
| `GET /accounts/password-reset/completado/` | `password_reset_complete` | — | `200` confirmando restablecimiento completado. |

### Claves de Sesión Utilizadas
- `password_reset_intentos`: `list[float]` con marcas `time.time()` de solicitudes dentro de la ventana activa.
- `password_reset_email`: `str` temporal con el correo enmascarado para mostrar una sola vez en `PasswordResetSentView`.

### Eventos de Logging (`debug_event`)
- `usuario.registro.intento`, `usuario.creado`, `usuario.registro.error`
- `usuario.password_reset.solicitud`, `usuario.password_reset.throttle`, `usuario.password_reset.usuario_inexistente`, `usuario.password_reset.sin_correo`, `usuario.password_reset.error`, `usuario.password_reset.enviado`, `usuario.password_reset.completado`
- `context_processor.permissions`

---

## 4. Dependencias Internas y Externas
- **Internas:**
  - `CashFlow.debug.debug_event` para trazabilidad estructurada.
  - Rutas con nombre `'dashboard'` (`organizations/urls.py`) y `'superadmin_dashboard'` (`superadmin_panel/urls.py`) como destinos tras login/registro/bloqueo `Viewer`.
  - `superadmin_panel.middleware.SuperuserPanelMiddleware` permite explícitamente `/accounts/logout/` y `/accounts/password-reset/` para no interferir con superusuarios autenticados.
  - `paldaca_embed.embed.PaldacaEmbedMiddleware` excluye `/accounts/` de cualquier redirección al shell del Portal para preservar el login local dentro del iframe.
- **Externas:**
  - Ningún paquete de terceros fuera de Django (`django.contrib.auth`, `django.core.mail`) y un servidor SMTP estándar (ej. MXroute configurado por variables `EMAIL_*` en producción; consola en desarrollo).

---

## 5. Decisiones Clave Inferidas
1. **Arranque del reset con `username` en lugar de `email`:** En organizaciones donde las cuentas son creadas por un superadministrador o varios usuarios desconocen si tienen correo cargado en su ficha, pedir el `username` evita el silencio ambiguo del flujo estándar de Django y permite redirigir de inmediato a `"Sin correo registrado — Contacta al administrador"`.
2. **Throttling en `request.session` en lugar de `django.core.cache`:** Documentado explícitamente en `_throttle_superado` (`accounts/views.py`, líneas 100-104): con múltiples workers de Gunicorn (`--workers 3`), `LocMemCache` no compartiría contadores entre procesos, por lo que usar la sesión evita requerir Redis/Memcached para frenar abuso casual.
3. **Reutilización de `PasswordResetConfirmView` para el paso 2:** Evita reimplementar criptografía de tokens, invalidación automática al cambiar hash de contraseña/último login y almacenamiento intermedio del token en sesión (`set-password`).

---

## 6. Riesgos y Deuda Técnica (Informativo)
- `accounts/tests.py` está vacío y no existen tests automatizados específicos para la vista `registro` ni para `logout`.
- `user_permissions` emite un evento `debug_event("context_processor.permissions", ...)` en cada petición HTML autenticada, incrementando el volumen de escritura en `logs/app.log` cuando `LOG_LEVEL=DEBUG`.
- El throttling en sesión no protege frente a ataques automatizados sin persistencia de cookies.
- La ruta `/accounts/registro/` permanece accesible sin enlace desde `login.html` (ver `NEEDS CLARIFICATION` en `spec.md`).

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R1.3` (Separación superadmin vs. organizaciones) | Cumple | `LoginView` envía superusuarios a `superadmin_dashboard` y `user_permissions`/`viewer_restricted` nunca tratan al superusuario como `Viewer`. |
| `R4.1`, `R4.2`, `R4.3`, `R4.4` (Idioma, FBVs/CBVs auth, `cf-input`, plantillas) | Cumple | Modelos en inglés (`Profile.edit`), formularios/mensajes en español, widgets con `cf-input` y sin comentarios `{# #}` multilínea. |
| `R5.1`, `R5.2`, `R5.3` (Tests en `pytest` en memoria y en español) | Cumple parcial | `test_login.py` y `test_password_reset.py` cumplen plenamente; falta cobertura directa de `registro` y `logout` (registrado en `tasks.md`). |
| `R6.1`, `R6.2`, `R6.4` (Logging estructurado y errores flash) | Cumple | Uso consistente de `debug_event` y `django.contrib.messages` sin registrar contraseñas ni tokens. |
| `R7.1`, `R7.2`, `R7.3` (Env vars SMTP, CSRF, open redirect, `Viewer`) | Cumple | `EMAIL_*` por entorno, CSRF en todos los formularios, `url_has_allowed_host_and_scheme` en `viewer_restricted`. |
| `R8.2`, `R8.5` (Timeout SMTP y throttling de reset) | Cumple | `EMAIL_TIMEOUT=10` y `_throttle_superado` activo. |
| `R9.1` (Capacidades nativas Django) | Cumple | Usa `django.contrib.auth` y SMTP nativo sin librerías externas de autenticación o correo. |

---

## 8. Estrategia de Tests Existente
- **`accounts/test_login.py` (5 tests):** Verifica fallo por contraseña incorrecta (`.auth-form-error`), mismo mensaje para usuario inexistente, rechazo de usuario inactivo, login exitoso (`302`) y presencia del enlace a `password_reset`.
- **`accounts/test_password_reset.py` (10 tests):** Verifica envío de enlace a usuario con correo (y ausencia de saltos de línea en `subject`), enmascaramiento del correo en pantalla de confirmación, redirección a `password_reset_no_email` para cuenta sin correo, error en formulario para usuario inexistente e inactivo, flujo completo de cambio de contraseña y login posterior, consumo único del enlace, rechazo de token manipulado, corte por throttling y presencia del enlace desde `login`.
- **Cobertura cruzada en otras suites:**
  - `organizations/tests.py::TransactionAccessTest` (`test_valuation_visibility_for_viewer`, `test_viewer_restricted_with_whitespace`) y `test_viewer_no_puede_subir_fotos` verifican `@viewer_restricted` y permisos `Viewer`.
  - `superadmin_panel/tests.py::SuperadminPanelTests::test_superuser_login_redirects_to_panel` verifica la redirección de superusuarios al iniciar sesión.
