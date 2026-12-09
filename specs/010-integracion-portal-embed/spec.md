# Especificación: Integración Embebida en Portal Paldaca (`010-integracion-portal-embed`)

## 1. Resumen y Problema que Resuelve
Permite que CashFlow funcione como aplicación satélite embebida mediante `iframe` same-site dentro del Portal Paldaca (`cpaldaca.com/cashflow/...`), manteniendo intacto su funcionamiento autónomo en su propio subdominio (`cashflow.cpaldaca.com`) y conservando su propia autenticación y cookie de sesión (`sessionid`, modelo de doble sesión sin SSO).

Resuelve cuatro problemas técnicos de integración:
1. **Permitir el framing autorizado sin exponer clickjacking abierto:** Reemplaza `X-Frame-Options: DENY` por la cabecera `Content-Security-Policy: frame-ancestors ...` configurable por entorno.
2. **Detección fiable del contexto (`iframe` vs. `top-level`):** Detecta peticiones dentro de iframe mediante `Sec-Fetch-Dest`, parámetro de consulta (`?paldaca_embed=1`) y cookie de respaldo (`paldaca_embed`), ofreciendo la válvula `?paldaca_standalone=1` para forzar la interfaz autónoma.
3. **Supresión de chrome duplicado:** Cuando está embebido, oculta el sidebar y navbar propios de CashFlow (`templates/base.html`) e inyecta los estilos y el cliente del protocolo `paldaca-embed` v1 (`postMessage` `ready` / `loading`) hacia el shell del Portal.
4. **Healthcheck liviano:** Expone `GET /healthz/` fuera de cualquier redirección de shell o autenticación.

---

## 2. Usuarios y Actores
- **Usuario dentro del Portal Paldaca (`cpaldaca.com/cashflow/...`):** Navega CashFlow dentro del `iframe` del shell del Portal, se autentica con sus credenciales locales de CashFlow en el formulario embebido y ve la interfaz sin sidebar/navbar duplicados.
- **Usuario por enlace directo (`cashflow.cpaldaca.com`):** Accede directamente al subdominio en pestaña nueva conservando el sidebar, navbar y flujo completo de CashFlow sin ser redirigido al shell (mientras `PALDACA_EMBED_REDIRECT_TO_SHELL=false`).
- **Usuario con válvula standalone (`?paldaca_standalone=1`):** Fuerza el renderizado autónomo completo aunque el navegador provenga de un entorno con cookie/referrer de embed.
- **Sistemas de monitoreo / pruebas:** Consultan `GET /healthz/` para verificar disponibilidad sin dependencias pesadas.

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Emitir `Content-Security-Policy: frame-ancestors ...` normalizando keywords CSP sueltos (como `self` → `'self'`) y eliminar `X-Frame-Options` cuando `PALDACA_FRAME_ANCESTORS` esté configurado.
- Detectar automáticamente si una petición se sirve embebida (`request.paldaca_embedded`), sincronizando cookies `paldaca_embed` y `paldaca_standalone` según `Sec-Fetch-Dest` y query params.
- Ocultar el navbar y sidebar propios en `templates/base.html` cuando `paldaca_embedded` sea verdadero, inyectando el CSS del Portal y el script emisor `paldaca-embed` v1 (`ready`, `loading`) hacia el origen real del padre.
- Soportar el flag `PALDACA_EMBED_REDIRECT_TO_SHELL` (apagado por defecto `false`) para redirigir opcionalmente peticiones GET top-level autenticadas fuera de prefijos excluidos hacia el shell del Portal.
- Mantener disponible `GET /healthz/` devolviendo `200 OK` (`"ok"`, `text/plain`) excluido de redirecciones.

### No-Objetivos
- Single Sign-On (SSO) federado, `CuentaPortal`, adopción automática de usuarios o emisión de `session-expired` en logout (el logout de Cashflow no debe cerrar la sesión del Portal en este corte de doble sesión; el playbook futuro vive en `docs/PALDACA_SSO.md`).
- Renombrar la cookie `sessionid` a `cashflow_sessionid` en este corte.

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Cabeceras de Framing (CSP `frame-ancestors`) y Control de Cookies
Como integrador del Portal Paldaca, quiero que CashFlow permita ser embebido exclusivamente por los orígenes autorizados y recuerde o limpie el estado embebido entre navegaciones.

- **CA-1.1 (Normalización de `frame-ancestors` y eliminación de `X-Frame-Options`):**
  - **Given** `PALDACA_FRAME_ANCESTORS` configurado (ej. `"self https://cpaldaca.test"` o `"'self' https://cpaldaca.com"`),
  - **When** el middleware procesa cualquier petición (`Sec-Fetch-Dest: iframe` o `document`),
  - **Then** elimina `X-Frame-Options` si estuviera presente y establece `Content-Security-Policy: frame-ancestors 'self' ...` envolviendo keywords CSP sueltos en comillas simples sin duplicarlas ni alterar orígenes.
- **CA-1.2 (Sin CSP cuando `PALDACA_FRAME_ANCESTORS` está vacío):**
  - **Given** `PALDACA_FRAME_ANCESTORS=""`,
  - **When** se procesa una petición,
  - **Then** el middleware no agrega `Content-Security-Policy` ni elimina `X-Frame-Options`.
- **CA-1.3 (Cookie de respaldo `paldaca_embed` y limpieza en navegación top-level):**
  - **Given** peticiones hacia la aplicación,
  - **When** llega `Sec-Fetch-Dest: iframe` (o `?paldaca_embed=1`), se marca `paldaca_embedded=True` y se escribe la cookie `paldaca_embed=1` (`HttpOnly`, `SameSite=Lax`); cuando llega `Sec-Fetch-Dest: document`, se marca `paldaca_embedded=False` y se borra la cookie `paldaca_embed` si existía.

### HU-2: Válvula `standalone` y Redirección Opcional al Shell
Como administrador de plataforma, quiero mantener el acceso directo al subdominio vivo por defecto, activar opcionalmente redirección al shell si se habilita el flag y conservar `?paldaca_standalone=1` como válvula de escape.

- **CA-2.1 (Enlace directo vivo por defecto):**
  - **Given** `PALDACA_EMBED_REDIRECT_TO_SHELL=False` (valor por defecto),
  - **When** un usuario autenticado abre directamente el subdominio (`Sec-Fetch-Dest: document`),
  - **Then** el middleware no redirige al shell y sirve la interfaz propia de CashFlow.
- **CA-2.2 (Redirección condicional al shell cuando el flag está activo):**
  - **Given** `PALDACA_EMBED_REDIRECT_TO_SHELL=True` con `PALDACA_PORTAL_URL` y `PALDACA_SHELL_PATH` configurados,
  - **When** un usuario **autenticado** hace `GET` con `Sec-Fetch-Dest: document` a una ruta no excluida (fuera de `/admin/`, `/static/`, `/media/`, `/accounts/`, `/superadmin/`, `/bcv/`, `/proyectos/compartido/`, `/healthz/`),
  - **Then** responde `302` hacia `<PALDACA_PORTAL_URL><PALDACA_SHELL_PATH><full_path>`; **no** redirige si el usuario es anónimo, si está dentro del iframe, si la ruta está en `PALDACA_EMBED_EXCLUDED_PREFIXES` (como `/healthz/`) o si está activa la válvula `?paldaca_standalone=1` (que fija cookie `paldaca_standalone=1`).

### HU-3: Adaptación Visual (Chrome) y Protocolo `paldaca-embed` v1
Como usuario que abre CashFlow desde el Portal, quiero que no se dupliquen la barra de navegación ni el menú lateral y que el Portal sepa cuándo la aplicación está lista o navegando.

- **CA-3.1 (Ocultación de chrome propio y carga de `paldaca_embed.html`):**
  - **Given** `templates/base.html` renderizado para una petición con `paldaca_embedded=True` vs. `False`,
  - **When** `paldaca_embedded=True`,
  - **Then** no se montan `#appSidebar` ni `.cf-navbar`, no se aplica la clase `has-sidebar`, y se incluye `includes/paldaca_embed.html` cargando `<PALDACA_PORTAL_URL>/static/paldaca-embed.css`; cuando es `False` (top-level), se montan sidebar y navbar propios y no se incluye el script de embed.
- **CA-3.2 (Emisión de mensajes `postMessage` v1 hacia el shell padre):**
  - **Given** la plantilla `includes/paldaca_embed.html` cargada dentro de un iframe (`window.self !== window.top`),
  - **When** termina de cargar el DOM, se hace clic en un enlace del mismo origen, se envía un formulario o descarga la página (`beforeunload`),
  - **Then** añade la clase `paldaca-embedded` a `<html>` y envía a `window.parent.postMessage` (al origen real detectado por `ancestorOrigins[0]`, `document.referrer` o `PALDACA_PORTAL_URL`) objetos `{v: 1, source: "paldaca-embed", app: PALDACA_MODULO_CODIGO, type: "ready"|"loading", ...}`, limpiando `?paldaca_embed` de `path` y con timeout de seguridad de `8000 ms` para cancelar estado `loading`.

### HU-4: Healthcheck `/healthz/`
Como sistema de orquestación o prueba, quiero un endpoint liviano que confirme que la aplicación responde.

- **CA-4.1 (Respuesta `200 ok` de `/healthz/`):**
  - **Given** la aplicación en ejecución,
  - **When** se realiza `GET /healthz/`,
  - **Then** responde HTTP `200` con cuerpo `"ok"` (`text/plain`) sin requerir autenticación ni base de datos.

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** Todas las variables de configuración (`PALDACA_MODULO_CODIGO`, `PALDACA_PORTAL_URL`, `PALDACA_SHELL_PATH`, `PALDACA_FRAME_ANCESTORS`, `PALDACA_EMBED_REDIRECT_TO_SHELL`, `PALDACA_EMBED_EXCLUDED_PREFIXES`) deben leerse desde variables de entorno para convivir con la regla `merge=ours` de `CashFlow/settings.py`.
- **RF-02:** `embed_signal_response` existe como helper disponible en `paldaca_embed/embed.py` pero **no** debe invocarse en `logout` mientras no exista SSO.
- **RF-03:** Si `?paldaca_standalone=0` (o `false`/`no`/vacío) se pasa explícitamente por query string, el middleware debe borrar la cookie `paldaca_standalone`.

### Requisitos No Funcionales
- **RNF-01 (Orden de middlewares):** `PaldacaEmbedMiddleware` debe ubicarse después de `AuthenticationMiddleware` (para evaluar `request.user.is_authenticated` en el redirect opcional) y antes de `SuperuserPanelMiddleware`, asegurando en la fase de salida que `X-Frame-Options` no bloquee el iframe.
- **RNF-02 (Seguridad de cookies y orígenes):** Las cookies `paldaca_embed` y `paldaca_standalone` se establecen con `httponly=True`, `samesite="Lax"` y `secure=settings.SESSION_COOKIE_SECURE` (en desarrollo `False`, en producción `True`); `CSRF_TRUSTED_ORIGINS` en producción incluye `https://cpaldaca.com` y `https://www.cpaldaca.com`.

---

## 6. Casos Límite
- **Usuario abre la vista en ventana principal pese a tener `paldaca_embedded`:** El script `paldaca_embed.html` verifica `if (window.self === window.top) return;` antes de añadir la clase `paldaca-embedded` o emitir mensajes `postMessage`.
- **Portal abierto por dominio alias (`www.` vs apex o `127.0.0.1` vs `localhost`):** `portalOrigin()` prioriza `location.ancestorOrigins[0]` y luego `document.referrer` antes de usar `PALDACA_PORTAL_URL` para evitar que el navegador descarte el `postMessage` por discrepancia de `targetOrigin`.
- **Petición con `?paldaca_embed=1` sin cabecera `Sec-Fetch-Dest` (clientes HTTP/navegadores antiguos):** `_resolve_embedded` acepta `?paldaca_embed=1` y luego la cookie `paldaca_embed=1` si `Sec-Fetch-Dest` no está presente.

---

## 7. Observaciones sobre Comportamientos Actuales
1. **`embed_signal_response` definida pero sin llamadores en runtime:** En `paldaca_embed/embed.py` (líneas 82-104), la función `embed_signal_response` está implementada y lista para el futuro corte SSO, pero no tiene invocaciones activas en este corte de doble sesión.
2. **Cookies de embed en `paldaca_embed.py`:** `settings.py` define `SESSION_COOKIE_SECURE = False` solo cuando `IS_DEVELOPMENT=True`; en producción Django usa el default de `SESSION_COOKIE_SECURE` (`False` si no se configura aparte, aunque detrás de Traefik TLS `SECURE_PROXY_SSL_HEADER` está activo).
3. **`paldaca-embed.css` servido por el Portal externo:** Cuando `paldaca_embedded=True`, `base.html` inserta `<link rel="stylesheet" href="<PALDACA_PORTAL_URL>/static/paldaca-embed.css">`; si el servidor del Portal no está accesible, esa hoja CSS externa falla silenciosamente sin impedir el funcionamiento de CashFlow.

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (el alcance del corte actual iframe + doble sesión y la exclusión intencional del SSO están explícitamente documentados en código y en `docs/INTEGRACION_PORTAL.md` / `docs/PALDACA_EMBED.md`).
