# Plan Técnico (Estado Actual): Integración Embebida en Portal Paldaca (`010-integracion-portal-embed`)

## 1. Enfoque Técnico y Arquitectura
La funcionalidad está encapsulada en la app removible `paldaca_embed/` (sin modelos propios ni migraciones) e integrada transversalmente mediante middleware, context processor y plantilla base:
- **Middleware `PaldacaEmbedMiddleware` (`paldaca_embed/embed.py`):**
  - En la fase de entrada evalúa `_resolve_standalone` y `_resolve_embedded`, marca `request.paldaca_embedded` y opcionalmente ejecuta `_maybe_redirect_to_shell` usando `HttpResponseRedirect` absoluto (para no depender de la resolución de URLs internas).
  - En la fase de salida ejecuta `_apply_frame_headers` (elimina `X-Frame-Options` y escribe `Content-Security-Policy: frame-ancestors ...` si `PALDACA_FRAME_ANCESTORS` no está vacío) y `_apply_cookies` (`paldaca_embed` / `paldaca_standalone`).
- **Context processor `paldaca_embed` (`paldaca_embed/context_processors.py`):** Inyecta `paldaca_embedded`, `paldaca_embed_css`, `paldaca_portal_url`, `paldaca_modulo_codigo` y variables de navegación.
- **Adaptación de UI y protocolo JS (`templates/base.html` + `paldaca_embed.html`):** Omite navbar/sidebar propios cuando `paldaca_embedded=True` y envía mensajes `{v: 1, source: "paldaca-embed", type: "ready"|"loading", app}` al `window.parent`.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `paldaca_embed/__init__.py`, `apps.py` | Definición de la app Django removible. |
| `paldaca_embed/embed.py` | `PaldacaEmbedMiddleware`, `_normalizar_frame_ancestors`, `is_embedded`, `embed_signal_response` y constantes de cookies/prefijos. |
| `paldaca_embed/context_processors.py` | Context processor `paldaca_embed`. |
| `paldaca_embed/templates/includes/paldaca_embed.html` | Inclusión de `paldaca-embed.css` externo y script emisor del protocolo `paldaca-embed` v1. |
| `paldaca_embed/tests/test_embed.py` | Suite de 17 tests sobre normalización CSP, cabeceras, cookies, redirect al shell, válvula standalone y condiciones de chrome en `base.html`. |
| `CashFlow/settings.py` | `INSTALLED_APPS` (`paldaca_embed`), `MIDDLEWARE` (orden exacto sin `XFrameOptionsMiddleware`), `TEMPLATES` context processor, `CSRF_TRUSTED_ORIGINS` y variables `PALDACA_*`. |
| `CashFlow/urls.py` | Vista y ruta `GET /healthz/` (`healthz`). |
| `templates/base.html` | Condiciones `not paldaca_embedded` en `body`, `<aside>` y `<nav>`, más `{% if paldaca_embedded %}{% include "includes/paldaca_embed.html" %}{% endif %}`. |
| `docs/PALDACA_EMBED.md`, `docs/INTEGRACION_PORTAL.md`, `docs/PALDACA_SSO.md` | Documentación operativa, reporte de corte y playbook futuro de SSO. |

---

## 3. Modelo de Datos y Contratos

### Contratos HTTP, Cabeceras y Cookies
- **`GET /healthz/`:** `200 OK`, `Content-Type: text/plain`, cuerpo `"ok"`.
- **Cabeceras de respuesta (cuando `PALDACA_FRAME_ANCESTORS` está definido):**
  - `Content-Security-Policy: frame-ancestors <tokens normalizados>` (si no existe ya en la respuesta).
  - Ausencia de `X-Frame-Options`.
- **Cookies de control:**
  - `paldaca_embed=1` (`HttpOnly`, `SameSite=Lax`, `path="/"`): escrita en iframe, borrada al detectar `Sec-Fetch-Dest: document`.
  - `paldaca_standalone=1` (`HttpOnly`, `SameSite=Lax`, `path="/"`): escrita con `?paldaca_standalone=1`, borrada con `?paldaca_standalone=0|false|no|""`.

### Contrato `postMessage` (`paldaca-embed` v1)
- Emisor: `window.parent.postMessage(payload, portalOrigin())`
- Payloads:
  - Listo: `{ v: 1, source: "paldaca-embed", app: "<codigo>", type: "ready", path: "<ruta sin paldaca_embed>", title: "<document.title>" }`
  - Navegación/Envío: `{ v: 1, source: "paldaca-embed", app: "<codigo>", type: "loading" }` (con reversión automática a `ready` tras `8000 ms`).

---

## 4. Dependencias Internas y Externas
- **Internas:** `CashFlow/settings.py` (orden de `MIDDLEWARE` y `CSRF_TRUSTED_ORIGINS`), `templates/base.html`, `CashFlow/urls.py`. Excluye `/accounts/`, `/superadmin/`, `/admin/`, `/bcv/`, `/proyectos/compartido/`, `/static/`, `/media/`, `/healthz/` de redirecciones al shell.
- **Externas:** Portal Paldaca (`<PALDACA_PORTAL_URL>/static/paldaca-embed.css` y receptor `window` del protocolo `paldaca-embed` v1 en el shell del Portal).

---

## 5. Decisiones Clave Inferidas
1. **Corte incremental (iframe + doble sesión antes que SSO):** Desacopla el despliegue del iframe en el Portal de la migración de identidades, permitiendo rollback trivial en el Portal sin afectar el uso autónomo de CashFlow.
2. **Eliminación de `XFrameOptionsMiddleware` en favor de `Content-Security-Policy: frame-ancestors`:** `X-Frame-Options: DENY` impedía la carga en el iframe del Portal; `frame-ancestors` permite especificar múltiples orígenes permitidos con soporte moderno de navegadores.
3. **Detección prioritaria por `Sec-Fetch-Dest` combinada con cookie de respaldo:** Resuelve casos donde un fetch/navegación intermedia dentro del iframe podría perder query params, mientras que una apertura en pestaña nueva (`Sec-Fetch-Dest: document`) limpia inmediatamente la cookie `paldaca_embed`.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- `embed_signal_response` no tiene pruebas automatizadas al no estar conectada en este corte.
- `test_embed.py::EmbedChromeTests` prueba las condiciones exactas de `base.html` mediante un `Template` inline para evitar cargar `organizations.urls` (Pillow/reportlab), en lugar de renderizar `templates/base.html` directamente.
- No hay test automatizado directo en `test_embed.py` que llame a `CashFlow.urls.healthz` ni al context processor `paldaca_embed` mediante `client.get('/healthz/')`.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R1.4`, `R3.2`, `R3.6` (Funcionamiento dual, app `paldaca_embed/`, orden de middlewares) | Cumple | App desacoplada, sin `XFrameOptionsMiddleware`, ubicada entre `Authentication` y `SuperuserPanel`. |
| `R3.5` (Plantillas autocontenidas de apps desacopladas) | Cumple | `paldaca_embed/templates/includes/paldaca_embed.html` incluida condicionalmente en `templates/base.html`. |
| `R5.1`–`R5.3` (Tests en `pytest` y español) | Cumple | `paldaca_embed/tests/test_embed.py` contiene 17 tests descriptivos en español. |
| `R6.5` (Endpoint `/healthz/`) | Cumple | `GET /healthz/` devuelve `200 "ok"` y está en `DEFAULT_EXCLUDED_PREFIXES`. |
| `R7.1`, `R7.7` (Env-driven y CSP `frame-ancestors`) | Cumple | Todas las variables `PALDACA_*` son por entorno y `_normalizar_frame_ancestors` protege keywords CSP. |

---

## 8. Estrategia de Tests Existente
- **`paldaca_embed/tests/test_embed.py` (17 tests):**
  - `NormalizarFrameAncestorsTests` (4 tests): comillas en `self`, no duplicación, orígenes intactos y otros keywords (`none`).
  - `EmbedHeadersTests` (4 tests): emisión de CSP y ausencia de `X-Frame-Options` en iframe y top-level, escritura de cookie `paldaca_embed` y borrado en navegación `document`.
  - `EmbedSinFrameAncestorsTests` (1 test): no agrega CSP si `PALDACA_FRAME_ANCESTORS` está vacío.
  - `EmbedRedirectToShellTests` (5 tests): redirección al shell cuando el flag está activo, exclusión de `/healthz/`, no redirección dentro de iframe, válvula `?paldaca_standalone=1` y no redirección a anónimos.
  - `EmbedDirectLinkVivoTests` (1 test): con flag apagado no redirige acceso directo.
  - `EmbedChromeTests` (2 tests): montaje de sidebar/navbar en top-level vs. supresión e inyección `EMBED` dentro de iframe.
