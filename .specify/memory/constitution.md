# Constitución Técnica del Proyecto — CashFlow (Control de Gastos)

> Este documento establece las normas verificables que el código actual de **CashFlow** cumple de forma consistente, junto con una sección informativa (Sección 11) de observaciones, desviaciones y deuda técnica detectada. Solo las reglas con **"debe"** / **"no debe"** de las secciones normativas constituyen estándares obligatorios del proyecto.

---

## 1. Propósito y Alcance del Proyecto

- **R1.1 — Dominio multi-organización de flujo de caja:** El sistema **debe** operar como una aplicación web multi-organización para el control de ingresos, gastos, cuentas, proyectos, valuaciones, categorías y centros de costo, manteniendo aislados los datos financieros por organización salvo en proyectos explícitamente compartidos.
  - *Evidencia:* `organizations/models.py` (`Organization`, `OrganizationAccess`, `Account`, `Project`, `ProjectOrganizationAccess`, `Transaction`).
- **R1.2 — Contabilidad multimoneda por pistas aisladas:** El sistema **debe** registrar y agregar movimientos financieros separando cuatro pistas monetarias (`bs`, `usd` equivalente BCV, `real_usd` para cuentas en dólares y `eur` para cuentas en euros) y **no debe** mezclar montos de distintas monedas de cuenta sin conversión o separación explícita por pista.
  - *Evidencia:* `organizations/amounts.py` (`CURRENCY_FIELDS`, `zero_foreign_currency_fields`) y `organizations/views.py` (`CURRENCY_TRACKS`, líneas 138-143).
- **R1.3 — Separación entre operación organizacional y gobierno global:** Los superusuarios (`is_superuser=True`) **deben** operar exclusivamente en el panel administrativo `/superadmin/` (y `/admin/`) y **no deben** participar en el flujo operativo de organizaciones; inversamente, los usuarios regulares **no deben** acceder a `/superadmin/`.
  - *Evidencia:* `superadmin_panel/middleware.py` (`SuperuserPanelMiddleware`) y `superadmin_panel/decorators.py` (`superadmin_required`).
- **R1.4 — Funcionamiento dual autónomo y embebido en Portal Paldaca:** La aplicación **debe** funcionar tanto de manera autónoma en su propio dominio como embebida mediante `iframe` same-site dentro del Portal Paldaca (`/cashflow`), conservando autenticación y sesión propias (doble sesión, sin SSO en el corte actual).
  - *Evidencia:* `paldaca_embed/embed.py` (`PaldacaEmbedMiddleware`) y `docs/INTEGRACION_PORTAL.md` (líneas 3-21).

---

## 2. Stack Tecnológico y Versiones en Uso

- **R2.1 — Lenguaje y framework backend:** El backend **debe** ejecutarse sobre Python 3.13 en contenedor de producción y Django `5.2.5` como framework web MVT monolítico.
  - *Evidencia:* `Dockerfile` (`FROM python:3.13-slim`, línea 1) y `requirements.txt` (`Django==5.2.5`, línea 2).
- **R2.2 — Motores de base de datos por entorno:** El entorno de producción **debe** utilizar MariaDB `11.4` a través del backend `django.db.backends.mysql` con `utf8mb4` (`mysqlclient==2.2.8`), mientras que el desarrollo local **debe** poder ejecutarse con SQLite (`DJANGO_USE_SQLITE=1`) y la suite de tests **debe** ejecutarse sobre SQLite en memoria (`:memory:`).
  - *Evidencia:* `docker-compose.yml` (`image: mariadb:11.4`, línea 18), `CashFlow/db.py` (líneas 7-34), `requirements.txt` (`mysqlclient==2.2.8`, línea 35) y `conftest.py` (líneas 6-15).
- **R2.3 — Servidor de aplicaciones y plataforma de despliegue:** El despliegue productivo vigente **debe** empaquetarse con Docker y ejecutarse en **Coolify** detrás de proxy TLS (`SECURE_PROXY_SSL_HEADER`) mediante `gunicorn==23.0.0` expuesto en el puerto `8090`, sirviendo archivos estáticos con `whitenoise==6.12.0` y montando `MEDIA_ROOT` en un volumen persistente (`/app/media`).
  - *Evidencia:* `Dockerfile` (líneas 35-42), `docker-compose.yml` (líneas 1-16), `docker/entrypoint.sh` (líneas 10-19) y `.env.example` (líneas 1-35).
- **R2.4 — Frontend Server-Side Rendered (SSR):** La interfaz de usuario **debe** renderizarse en servidor con Django Templates, hojas de estilo CSS propias modulares (`static/css/`) y JavaScript vanilla modular (`static/js/`), apoyándose únicamente en CDN para tipografía Inter, iconos Font Awesome `6.5.1` y gráficos interactivos ApexCharts; **no debe** requerir un pipeline de compilación Node.js/bundler en este repositorio.
  - *Evidencia:* `templates/base.html` (líneas 8-13, 165-178) y ausencia de `package.json` en la raíz del proyecto.
- **R2.5 — Procesamiento documental y multimedia en servidor:** La generación de reportes **debe** realizarse en servidor con `reportlab==4.5.1` (PDF) y `openpyxl==3.1.5` (XLSX), y el procesamiento de fotos adjuntas **debe** realizarse con `pillow==12.2.0` y `pillow-heif==1.5.0`.
  - *Evidencia:* `requirements.txt` (líneas 18-19, 34, 36), `organizations/views.py` (líneas 388-396) y `organizations/photos.py` (líneas 17-24).
- **R2.6 — Localización regional:** La aplicación **debe** operar configurada con `LANGUAGE_CODE = 'es-ve'`, `TIME_ZONE = 'America/Caracas'` y soporte de zonas horarias activo (`USE_TZ = True`), formateando importes en plantillas con separador de miles `.` y separador decimal `,`.
  - *Evidencia:* `CashFlow/settings.py` (líneas 135-141) y `organizations/templatetags/intcomma.py` (`intcomma`, `intcomma_rate`).

---

## 3. Arquitectura y Estructura de Carpetas

- **R3.1 — Ubicación raíz y configuración central:** `manage.py` **debe** permanecer en la raíz del repositorio y el paquete `CashFlow/` **debe** contener exclusivamente la configuración global (`settings.py`, `db.py`), el enrutamiento raíz (`urls.py`, incluyendo `/healthz/`), los puntos de entrada WSGI/ASGI y las utilidades transversales de observabilidad (`debug.py`).
  - *Evidencia:* `manage.py`, `CashFlow/settings.py`, `CashFlow/db.py`, `CashFlow/urls.py` y `CashFlow/debug.py`.
- **R3.2 — Separación de responsabilidades por aplicación Django:** Cada dominio funcional **debe** residir en su propia app registrada en `INSTALLED_APPS`:
  - `accounts/`: autenticación, registro, restablecimiento de contraseña, modelo `Profile`, decorador `viewer_restricted` y context processor de permisos.
  - `BCV/`: modelo `ExchangeRateHistory`, servicio de scraping/fallback/caché (`BCV/services/bcv_scrapper.py`), endpoint `/bcv/rates/` y comando `manage.py bcv`.
  - `organizations/`: entidades financieras y de proyectos multi-organización, lógica de montos (`amounts.py`), validación/compresión de fotos (`photos.py`), auditoría (`audit.py`), señales (`signals.py`) y vistas operativas.
  - `superadmin_panel/`: middleware de confinamiento, decorador `superadmin_required`, formularios y vistas exclusivas de administración global.
  - `paldaca_embed/`: middleware de framing/CSP, context processor y plantilla de protocolo `postMessage` para integración con el Portal Paldaca.
  - *Evidencia:* `CashFlow/settings.py` (`INSTALLED_APPS`, líneas 64-76) y `CashFlow/urls.py` (líneas 26-33).
- **R3.3 — Alcance organizacional mediante sesión:** Las rutas operativas de `organizations/` **no deben** recibir `org_id` en el path de las vistas de trabajo; toda vista acotada a una organización **debe** leer `request.session.get('org_id')`, redirigir al selector si no existe sesión activa y cargar la entidad con `get_object_or_404(Organization, id=org_id)`.
  - *Evidencia:* `organizations/views.py` (`seleccionar_organizacion`, líneas 127-132; `home_organizacion`, `lista_transacciones`, `lista_cuentas`, `lista_proyectos`) y `organizations/urls.py`.
- **R3.4 — Bloqueo operativo de organizaciones sin cuentas:** Las vistas de transacciones, reportes, proyectos y valuaciones **deben** decorarse con `@requiere_cuenta` (después de `@login_required`) para redirigir a `lista_cuentas` con aviso cuando la organización activa no posea cuentas propias ni proyectos accesibles al usuario.
  - *Evidencia:* `organizations/decorators.py` (`organizacion_bloqueada`, `requiere_cuenta`, líneas 21-59) y `organizations/test_requiere_cuenta.py`.
- **R3.5 — Organización centralizada de plantillas y estáticos:** Las plantillas HTML de las páginas y parciales **deben** ubicarse en `templates/<app>/` extendiendo `templates/base.html` (salvo includes autocontenidos de apps desacopladas como `paldaca_embed/templates/includes/`), y los recursos estáticos propios **deben** organizarse en `static/css/<app|base>/` y `static/js/<app|Base>/`.
  - *Evidencia:* `CashFlow/settings.py` (`TEMPLATES['DIRS']`, línea 99; `STATICFILES_DIRS`, línea 149), `templates/` y `static/`.
- **R3.6 — Orden obligatorio de middlewares:** En `MIDDLEWARE`, `PaldacaEmbedMiddleware` **debe** ejecutarse después de `AuthenticationMiddleware` y antes de `SuperuserPanelMiddleware`, y `XFrameOptionsMiddleware` **no debe** estar activo para no anular la política `Content-Security-Policy: frame-ancestors`.
  - *Evidencia:* `CashFlow/settings.py` (`MIDDLEWARE`, líneas 78-92) y `paldaca_embed/embed.py` (líneas 107-115).

---

## 4. Convenciones de Código y Nombres

- **R4.1 — Idioma de modelos frente a capa de aplicación e interfaz:** Los modelos y campos persistentes en base de datos **deben** nombrarse en inglés (`snake_case` para campos, `PascalCase` para clases) con `verbose_name` en español, mientras que los textos visibles al usuario, mensajes de validación y mensajes flash **deben** escribirse íntegramente en español.
  - *Evidencia:* `organizations/models.py` (líneas 6-251), `accounts/forms.py` (líneas 5-69) y `organizations/forms.py` (líneas 66-131, 224-230).
- **R4.2 — Nomenclatura de vistas, rutas y formularios:** Las vistas en `views.py` **deben** implementarse preferentemente como Function-Based Views en `snake_case` en español (ej. `guardar_transaccion`, `eliminar_cuenta`, `solicitar_reset`) —reservando Class-Based Views para extender vistas estándar de `django.contrib.auth`—, con helpers privados prefijados con `_` y nombres de rutas (`name=`) en `snake_case`.
  - *Evidencia:* `organizations/urls.py` (líneas 4-53), `superadmin_panel/urls.py` (líneas 5-25) y `accounts/views.py` (líneas 30-49, 99-145, 203-239).
- **R4.3 — Sistema de clases CSS y atributos de formulario:** Los controles de formulario de Django **deben** inyectar las clases del sistema de diseño propio (`cf-input`, `cf-select`) en sus widgets, y los componentes HTML/CSS **deben** seguir la convención con prefijo `cf-` y modificadores tipo BEM (`cf-card__body`, `cf-btn--primary`, `cf-alert--error`).
  - *Evidencia:* `organizations/forms.py` (líneas 18-39, 242-272), `accounts/forms.py` (líneas 6-7, 18-21) y `templates/base.html` (líneas 102-158).
- **R4.4 — Prohibición de comentarios Django multilínea en plantillas:** Las plantillas HTML **no deben** contener etiquetas de comentario `{# ... #}` que abarquen saltos de línea (porque el motor de Django no las interpreta como comentario y las filtra al HTML renderizado); todo comentario `{# ... #}` **debe** cerrarse en la misma línea.
  - *Evidencia:* `organizations/tests.py` (`test_no_hay_comentarios_django_multilinea`, línea 471) y `templates/base.html` (líneas 73-74).

---

## 5. Estándares de Testing

- **R5.1 — Runner y aislamiento en memoria:** Toda la suite automatizada **debe** poder ejecutarse con `pytest` (`pytest-django` sobre `CashFlow.settings`) utilizando forzosamente una base de datos SQLite `:memory:` con `ATOMIC_REQUESTS: True` para no tocar nunca bases de datos reales ni archivos persistentes del proyecto.
  - *Evidencia:* `pytest.ini` (líneas 1-4) y `conftest.py` (`django_db_modify_db_settings`, líneas 6-15).
- **R5.2 — Descubrimiento y ubicación de pruebas:** Los archivos de pruebas **deben** ubicarse dentro de su respectiva app siguiendo los patrones `tests.py`, `test_*.py` o `*_tests.py` (o en paquete `tests/test_*.py`), y cuando involucren escritura de archivos multimedia **deben** redirigir `settings.MEDIA_ROOT` a un directorio temporal (`tmp_path`).
  - *Evidencia:* `pytest.ini` (línea 3), `accounts/test_login.py`, `paldaca_embed/tests/test_embed.py` y `organizations/tests.py` (`test_subir_fotos_crea_registros_y_archivos`, línea 559).
- **R5.3 — Nomenclatura orientada a comportamiento y cobertura de permisos:** Los nuevos tests **deben** nombrar sus funciones en español describiendo explícitamente el escenario y resultado esperado (`test_<condicion>_<resultado>`), y toda operación protegida **debe** incluir casos de prueba para denegación de acceso (usuario anónimo, rol `Viewer`, otra organización o no-superusuario).
  - *Evidencia:* `accounts/test_password_reset.py` (líneas 37-145), `organizations/test_requiere_cuenta.py` (líneas 53-155), `organizations/tests.py` (líneas 759-810) y `superadmin_panel/tests.py` (líneas 30-58, 125-158).

---

## 6. Manejo de Errores, Logging y Observabilidad

- **R6.1 — Registro estructurado de eventos de dominio:** Los eventos relevantes de negocio, seguridad y errores controlados **deben** registrarse mediante `debug_event(event, **context)` en lugar de `print` o loggers arbitrarios, usando nombres jerárquicos separados por puntos (`<entidad>.<accion>[.error|.acceso_denegado]`).
  - *Evidencia:* `CashFlow/debug.py` (`debug_event`, `_logger_name_for_event`, `_level_for_event`, líneas 28-57).
- **R6.2 — Redacción automática de datos sensibles en logs:** Ningún evento registrado **debe** escribir secretos en texto plano; el contexto pasado a logging **debe** pasar por redacción recursiva que enmascare con `"***"` cualquier clave cuyo nombre contenga `password`, `csrf`, `token` o `secret`.
  - *Evidencia:* `CashFlow/debug.py` (`SENSITIVE_KEYS`, `_safe_context`, líneas 7-26).
- **R6.3 — Rotación de archivos de log por canal:** La configuración `LOGGING` **debe** utilizar `RotatingFileHandler` codificados en `utf-8` separando tráfico general (`app.log`), transacciones (`transactions.log`), advertencias/errores de aplicación (`application_errors.log`), errores de servidor (`server_errors.log`) y ejecuciones del cron BCV (`cron_bcv.log`), con `propagate: False` para evitar entradas duplicadas.
  - *Evidencia:* `CashFlow/settings.py` (`LOGGING`, líneas 247-357).
- **R6.4 — Contratos uniformes de error hacia el cliente:** Las vistas HTML que procesan formularios **deben** reportar fallos al usuario mediante `django.contrib.messages` en español (apoyándose en `first_form_error(form)` cuando aplique), mientras que los endpoints JSON **deben** responder con `JsonResponse({'ok': False, 'error': ...}, status=<4xx|5xx>)` y códigos HTTP semánticos (`400`, `403`, `404`, `405`, `502`).
  - *Evidencia:* `CashFlow/debug.py` (`first_form_error`, líneas 59-63), `BCV/views.py` (líneas 18, 36-42) y `organizations/views.py` (líneas 2180-2266).
- **R6.5 — Endpoint de salud sin dependencias pesadas:** El sistema **debe** mantener disponible `GET /healthz/` respondiendo `200 OK` con cuerpo `"ok"` en `text/plain`, excluido de redirecciones al shell del Portal.
  - *Evidencia:* `CashFlow/urls.py` (`healthz`, líneas 22-27) y `paldaca_embed/embed.py` (`DEFAULT_EXCLUDED_PREFIXES`, líneas 29-38).
- **R6.6 — Auditoría persistente de transacciones:** Toda creación, edición o eliminación de un registro `Transaction` realizada por un usuario **debe** generar un registro `TransactionAuditLog` con la acción (`created`, `updated`, `deleted`), el autor y una instantánea completa (`snapshot` JSON) del estado de la transacción.
  - *Evidencia:* `organizations/audit.py` (`serialize_transaction_snapshot`, `log_transaction_audit`, líneas 6-50) y `organizations/models.py` (`TransactionAuditLog`, líneas 209-233).

---

## 7. Seguridad (Secretos, Autenticación, Autorización y Validación)

- **R7.1 — Configuración sensible por variables de entorno:** En producción (`DJANGO_ENV=production`), `SECRET_KEY`, `DEBUG=0`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, credenciales `DB_*` y credenciales `EMAIL_*` **deben** inyectarse mediante variables de entorno, **no deben** existir contraseñas o credenciales literales por defecto en `CashFlow/settings.py`, `CashFlow/db.py`, `create_superuser.py` ni vistas de aplicación, y **no deben** versionarse archivos `.env` reales en el repositorio. El arranque en producción **debe** rechazar una `SECRET_KEY` vacía o con prefijo `django-insecure-` (usando clave efímera únicamente durante `collectstatic` en build de Docker).
  - *Evidencia:* `.env.example` (líneas 1-64), `CashFlow/settings.py` (`resolve_secret_key`), `CashFlow/db.py`, `create_superuser.py` y `Dockerfile` (línea 35).
- **R7.2 — Protección CSRF y validación de redirecciones abiertas:** Todo formulario o petición mutante `POST` **debe** exigir verificación CSRF activa (`CsrfViewMiddleware`), y toda redirección basada en `next` o `HTTP_REFERER` **debe** validarse con `url_has_allowed_host_and_scheme` restringido al host actual antes de redirigir.
  - *Evidencia:* `CashFlow/settings.py` (línea 83), `accounts/decorators.py` (líneas 24-28), `organizations/views.py` (`_safe_next_url`, línea 1189) y `organizations/test_categorias_configuracion.py` (`test_next_arbitrario_no_redirige_fuera`, línea 117).
- **R7.3 — Restricción estricta de escritura para rol `Viewer`:** Toda vista de creación, edición o eliminación en el espacio de organizaciones **debe** estar protegida con `@login_required` y `@viewer_restricted`, bloqueando a cualquier usuario autenticado no-superusuario cuyo `Profile.edit` sea `'Viewer'` (insensible a mayúsculas y espacios).
  - *Evidencia:* `accounts/decorators.py` (`viewer_restricted`, líneas 7-31) y `organizations/tests.py` (`test_viewer_restricted_with_whitespace`, línea 102; `test_viewer_no_puede_subir_fotos`, línea 795).
- **R7.4 — Validación de alcance por organización y proyecto antes de servir o mutar recursos:** Ninguna vista **debe** cargar, modificar, eliminar o servir un recurso (`Account`, `Category`, `Transaction`, `TransactionPhoto`, `Project`, `Valuation`, `ProjectShareLink`) únicamente por su clave primaria; siempre **debe** filtrar por la organización activa en sesión (o membresía en proyecto compartido + `ProjectUserAccess` cuando corresponda).
  - *Evidencia:* `organizations/views.py` (`_transacciones_accesibles`, línea 1198; `_foto_accesible`, línea 1385; `_get_project_for_share`, línea 2157) y `organizations/photos.py` (`eliminar_fotos`, líneas 218-227).
- **R7.5 — Entrega autenticada y sanitización binaria de archivos subidos:** Los archivos en `MEDIA_ROOT` **no deben** servirse mediante una ruta estática pública sin autenticación; toda foto subida **debe** superar validación de tamaño máximo, extensión, MIME, verificación estructural con Pillow (`Image.verify()`, incluyendo bloqueo de `DecompressionBombError`), renombrarse con `UUID` y recomprimirse íntegramente a JPEG eliminando metadatos EXIF.
  - *Evidencia:* `CashFlow/urls.py` (ausencia de `static(settings.MEDIA_URL, ...)`), `organizations/models.py` (`transaction_photo_path`, líneas 170-188), `organizations/photos.py` (`validar_foto`, `procesar_foto`, líneas 58-187) y `organizations/views.py` (`ver_foto_transaccion`, línea 1406).
- **R7.6 — Triple validación, contraseña por enlace y revocabilidad de enlaces públicos:** La creación, listado y revocación de `ProjectShareLink` **deben** restringirse a usuarios `Editor` con `@viewer_restricted`. El acceso sin login a `proyecto_publico` **debe** exigir simultáneamente: (1) firma criptográfica válida (`django.core.signing` con `PROJECT_SHARE_SALT`), (2) existencia del registro activo en `ProjectShareLink` con `password_hash` no vacío (devolviendo HTTP `404` si falla cualquiera de ambos) y (3) verificación de la contraseña específica del enlace con `check_password` persistida en la sesión del visitante (`unlocked_share_links`).
  - *Evidencia:* `organizations/models.py` (`ProjectShareLink`, líneas 236-254) y `organizations/views.py` (`compartir_proyecto`, `listar_enlaces_compartidos`, `eliminar_enlace_compartido`, `proyecto_publico`).
- **R7.7 — Control de framing mediante CSP `frame-ancestors`:** Cuando `PALDACA_FRAME_ANCESTORS` esté configurado, las respuestas HTTP **deben** incluir la cabecera `Content-Security-Policy: frame-ancestors ...` con keywords CSP normalizados entre comillas simples (`'self'`) restringiendo qué orígenes pueden embeber la aplicación.
  - *Evidencia:* `paldaca_embed/embed.py` (`_normalizar_frame_ancestors`, `_apply_frame_headers`, líneas 51-62, 182-194) y `paldaca_embed/tests/test_embed.py` (líneas 19-60).

---

## 8. Políticas de Resiliencia (Retry, Timeouts, Idempotencia y Atomicidad)

- **R8.1 — Espera con reintentos de base de datos y verificación de volumen en arranque:** En despliegues Docker, el entrypoint **debe** abortar el arranque si `MEDIA_ROOT` no es un punto de montaje persistente (salvo `DJANGO_ALLOW_EPHEMERAL_MEDIA=1`) y **debe** reintentar la conexión TCP a MySQL/MariaDB hasta 60 veces con pausas de 2 segundos (`timeout=2` s por intento, 120 s máximos) antes de ejecutar `migrate --noinput`.
  - *Evidencia:* `docker/entrypoint.sh` (líneas 10-45).
- **R8.2 — Timeouts explícitos en integraciones externas y workers:** Toda llamada de red saliente y proceso de servidor **debe** declarar un timeout explícito: `30` s al consultar `bcv.org.ve`, `20` s al consultar `ve.dolarapi.com`, `EMAIL_TIMEOUT` (`10` s por defecto) para SMTP y `--timeout 120` s en workers de Gunicorn.
  - *Evidencia:* `BCV/services/bcv_scrapper.py` (líneas 110, 139-140, 181-182), `CashFlow/settings.py` (línea 222) y `Dockerfile` (línea 42).
- **R8.3 — Fallback automático y caché de tasas cambiarias:** La obtención de tasas oficiales (`get_bcv_rates_cached`) **debe** intentar primero el scraping de `bcv.org.ve`, caer automáticamente a `ve.dolarapi.com` (`scrape_with_fallback`) si la fuente primaria falla, y cachear el resultado con TTL (`3600` s para tasas BCV y `1800` s para tasas paralelas).
  - *Evidencia:* `BCV/services/bcv_scrapper.py` (`scrape_with_fallback`, `get_bcv_rates_cached`, `get_dolarapi_parallel_rates_cached`, líneas 171-249).
- **R8.4 — Idempotencia en sincronización de tasas:** El guardado de tasas en `ExchangeRateHistory` **debe** ejecutarse de forma idempotente mediante `update_or_create` sobre la restricción única `(rate_date, source, currency)`, y las ejecuciones programadas del comando `manage.py bcv --strict-window` **deben** omitir la sincronización fuera de las horas permitidas (`--window-hours`, por defecto `09,15`).
  - *Evidencia:* `BCV/models.py` (`unique_together`, línea 35), `BCV/services/bcv_scrapper.py` (`_store_rates`, líneas 211-227) y `BCV/management/commands/bcv.py` (líneas 50-59).
- **R8.5 — Throttling en solicitudes de recuperación de contraseña:** El flujo `solicitar_reset` **debe** limitar en sesión la cantidad de intentos a `PASSWORD_RESET_MAX_INTENTOS` (`5`) dentro de `PASSWORD_RESET_VENTANA_SEGUNDOS` (`3600` s) antes de consultar o enviar correos SMTP.
  - *Evidencia:* `accounts/views.py` (`_throttle_superado`, `solicitar_reset`, líneas 99-117, 160-167) y `accounts/test_password_reset.py` (`test_throttle_corta_las_solicitudes_repetidas`, línea 133).
- **R8.6 — Atomicidad en escrituras compuestas y limpieza diferida en disco:** Las operaciones que modifican múltiples tablas relacionadas (guardado de transacción + fotos + auditoría, wizard de organización + cuentas + saldos iniciales, actualización masiva de accesos a proyectos) **deben** envolverse en `transaction.atomic()`, y el borrado físico de archivos de `TransactionPhoto` en storage **debe** diferirse con `transaction.on_commit()` para evitar pérdida de archivos ante un rollback.
  - *Evidencia:* `organizations/signals.py` (`borrar_archivo_de_foto`, líneas 10-28), `organizations/views.py` (`guardar_transaccion`) y `superadmin_panel/views.py` (`crear_organizacion_wizard`, `actualizar_matriz_accesos_proyectos`).

---

## 9. Dependencias: Criterios Observados para Añadir o Evitar Librerías

- **R9.1 — Preferencia por capacidades nativas de Django y librería estándar:** Se **debe** priorizar la librería estándar de Python y los subsistemas incluidos en Django (`django.contrib.auth`, `django.core.signing`, `django.core.mail` SMTP directo, `django.core.cache`, `JsonResponse`, regex/HTML parsing simple en `bcv_scrapper.py`) antes de incorporar frameworks adicionales como Django REST Framework, Celery, BeautifulSoup o proveedores SaaS de correo.
  - *Evidencia:* `BCV/services/bcv_scrapper.py` (parseo con `re` y `html` estándar, líneas 1-64), `CashFlow/settings.py` (comentario SMTP directo sin SendGrid/Mailgun, línea 200) y `organizations/views.py` (`django.core.signing`, línea 11).
- **R9.2 — Adición justificada de librerías especializadas con versión fijada:** Solo **deben** añadirse paquetes externos cuando resuelvan formatos binarios, protocolos de infraestructura o capacidades no cubiertas por Django (`Pillow` + `pillow-heif` para imágenes/HEIC, `reportlab` para PDF, `openpyxl` para XLSX, `requests`/`certifi` para HTTPS externo, `mysqlclient` para MariaDB, `gunicorn`/`whitenoise` para servidor WSGI), fijando su versión exacta con `==` en `requirements.txt`.
  - *Evidencia:* `requirements.txt` (líneas 1-37).

---

## 10. Flujo de Trabajo (Ramas, Commits, Revisión y Despliegue)

- **R10.1 — Mensajes de commit con Conventional Commits en español:** Los commits **deben** redactarse en español siguiendo el formato `<tipo>: <descripción en infinitivo o sustantivo>` utilizando los prefijos observados en el historial (`feat:`, `fix:`, `docs:`, `deploy:`).
  - *Evidencia:* Historial de Git (`feat: agregar accesos a proyectos para miembros en panel superadmin`, `docs: registrar el corte de embed, las pruebas y el playbook SSO`, `fix: cambiar de MySQL a MariaDB`, `deploy: dockerizar y preparar despliegue en Coolify`).
- **R10.2 — Estrategia de ramas e integración:** El desarrollo de nuevas capacidades o integraciones **debe** realizarse en ramas temáticas (`feat/<nombre>` o ramas de corte como `integracion-cashflow`, `coolify-deploy`) e integrarse mediante merge commits o Pull Requests, teniendo presente que `CashFlow/settings.py` y `CashFlow/db.py` tienen configurada la estrategia `merge=ours` en `.gitattributes` (por lo que cualquier nueva variable en esos dos archivos **debe** ser 100 % impulsada por entorno y replicarse explícitamente al fusionar ramas).
  - *Evidencia:* `.gitattributes` (líneas 1-6), `inicio.txt` (líneas 16-36) y `CashFlow/settings.py` (líneas 371-373).
- **R10.3 — Despliegue en Coolify y verificación previa con `pytest`:** Todo cambio candidato a despliegue **debe** mantener en verde la suite `pytest` y ser compatible con la construcción de imagen `Dockerfile` (`collectstatic --noinput` en build y `docker/entrypoint.sh` con `migrate --noinput` + Gunicorn en runtime para Coolify).
  - *Evidencia:* `Dockerfile` (líneas 25-42), `docker-compose.yml` (líneas 1-38) y `docker/entrypoint.sh` (líneas 43-46).

---

## 11. Observaciones y Desviaciones Detectadas (Informativa, No Normativa)

Esta sección documenta hallazgos reales del repositorio que representan inconsistencias, artefactos obsoletos o deuda técnica. **No son normas a imitar** y no se han modificado durante la migración documental SDD:

1. **Rastros obsoletos de Namecheap / cPanel / Passenger / Render pendientes de limpieza:**
   Aunque el entorno de producción vigente es **Coolify** (Docker + Gunicorn + MariaDB 11.4), permanecen en el repositorio artefactos del despliegue anterior en Namecheap/cPanel (y rastros de Render):
   - `.github/workflows/deploy.yml`: workflow `Deploy to Namecheap` que despliega por SSH en push a `main` y reinicia Passenger (`touch tmp/restart.txt`), además de no ejecutar `pytest`.
   - `.cpanel.yml`, `passenger_wsgi.py` y `.user.ini.example`: archivos exclusivos de cPanel / LiteSpeed / Passenger.
   - `scripts/run_cron_bcv.sh` y `logs/CRON.md`: rutas hardcodeadas `/home/ssapmcco/cashflow.cpaldaca.com` y referencias a Python 3.12 en cPanel.
   - `CLAUDE.md` (línea 88) e `inicio.txt` (líneas 52-74): documentación interna que aún cita Namecheap/cPanel como entorno productivo.
   - `CashFlow/settings.py` (línea 39) y `build.sh`: incluyen `.onrender.com` en el fallback de `ALLOWED_HOSTS` y un script de build estilo Render (`migrate --fake-initial`).
2. **Archivo `.gitignore` con delimitadores Markdown literales y base SQLite versionada:**
   `.gitignore` contiene literalmente ```` ``` ```` en las líneas 1 y 43, no incluye `.pytest_cache/` ni `.env`, y el archivo `test_db.sqlite3` se encuentra versionado en Git.
3. **Duplicación parcial de lógica de conversión cambiaria:**
   La conversión dual Bs./USD se implementa en `organizations/amounts.py::apply_dual_currency_amounts` (usada en `TransactionForm.clean`), pero se reimplementa con variaciones locales en `ValuationForm.clean` (`organizations/forms.py`, líneas 328-331) y en `superadmin_panel/views.py::_resolve_account_amounts` (líneas 112-121, usando `Decimal.quantize` en lugar de `round`).
4. **Dependencias sin versión fijada o potencialmente huérfanas en `requirements.txt`:**
   - `pytest` y `pytest-django` (líneas 38-39) son las únicas dependencias sin versión fijada (`==`), además de instalarse también en la imagen de producción (`Dockerfile`, línea 27).
   - Paquetes como `pyHanko`, `pyhanko-certvalidator`, `pypdf`, `arabic-reshaper`, `python-bidi`, `cssselect2`, `html5lib`, `tinycss2`, `lxml`, `oscrypto` y `PyMySQL` figuran en `requirements.txt` sin importaciones directas en el código actual de la aplicación (posibles dependencias transitivas congeladas con `pip freeze` de una librería previa como `xhtml2pdf`).
5. **Administración de `CostCenter` limitada actualmente a Django Admin:**
   El modelo `CostCenter` (`organizations/models.py`, líneas 115-126) se consume en transacciones, filtros, dashboard y reportes, pero hoy carece de vistas CRUD en `organizations` o `superadmin_panel` (solo está registrado en `organizations/admin.py`). Su gestión por organización en `superadmin_panel` está prevista como una feature nueva futura.
6. **Monolito de vistas en `organizations/views.py` e imports a mitad de archivo:**
   `organizations/views.py` supera las 2.570 líneas e incluye un bloque de `import` en la línea 386 (con `from reportlab.lib import colors` duplicado en las líneas 388 y 397), además de comprobaciones redundantes `if daily_rate <= 0` seguidas de `if daily_rate < 0` en `organizations/forms.py` (líneas 123-130 y 319-326).
7. **Playbook SSO pendiente de implementación:**
   `docs/PALDACA_SSO.md` documenta el diseño futuro de SSO federado (`paldaca_sso`), aún no implementado en código.

---

## 12. Principio de Preservación (Spec-Driven Development)

- **R12.1 — Primacía de las especificaciones sobre los cambios de código:** Todo cambio funcional, corrección de comportamiento o refactor con impacto externo que se realice en el futuro **debe** respetar estrictamente el comportamiento documentado en `specs/NNN-*/spec.md`, salvo que se actualice y apruebe primero la especificación (`spec.md`, `plan.md` y `tasks.md`) correspondiente.
  - *Evidencia:* Gobernanza SDD establecida en `.specify/memory/constitution.md` y `specs/_progress.md`.
- **R12.2 — Trazabilidad obligatoria criterio-tarea-evidencia:** Ninguna modificación de una feature especificada **debe** darse por completada sin mantener la correspondencia verificable entre criterios de aceptación (`spec.md`), diseño técnico (`plan.md`), tareas verificables (`tasks.md`) y pruebas automatizadas en `pytest`.
  - *Evidencia:* Estructura documental SDD en `.specify/memory/constitution.md` y suite de validación en `pytest.ini` / `conftest.py`.
