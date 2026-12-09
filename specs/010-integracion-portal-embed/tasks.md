# Tareas: Integración Embebida en Portal Paldaca (`010-integracion-portal-embed`)

## Implementado

- [x] **T1 — Normalización CSP `frame-ancestors` y eliminación de `X-Frame-Options` en `PaldacaEmbedMiddleware`**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`
  - **Archivos:** `paldaca_embed/embed.py`, `CashFlow/settings.py`
  - **Verificación:** Quita `X-Frame-Options`, normaliza keywords CSP (`self` → `'self'`) y omite CSP si `PALDACA_FRAME_ANCESTORS` está vacío.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest paldaca_embed/tests/test_embed.py -k "Normalizar or Headers or SinFrameAncestors" -p no:cacheprovider`

- [x] **T2 — Detección de contexto (`iframe`/`document`), cookies `paldaca_embed`/`paldaca_standalone` y redirección condicional al shell**
  - **Criterios vinculados:** `CA-1.3`, `CA-2.1`, `CA-2.2`, `RF-01`, `RF-03`, `RNF-01`, `RNF-02`
  - **Archivos:** `paldaca_embed/embed.py`, `CashFlow/settings.py`
  - **Verificación:** Gestiona cookies según `Sec-Fetch-Dest` y query params, mantiene acceso directo vivo cuando `PALDACA_EMBED_REDIRECT_TO_SHELL=False` y respeta exclusiones y `?paldaca_standalone=1` cuando está activo.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest paldaca_embed/tests/test_embed.py -k "cookie or RedirectToShell or DirectLink" -p no:cacheprovider`

- [x] **T3 — Context processor `paldaca_embed`, adaptación de chrome en `base.html` y emisor `paldaca-embed` v1 (`postMessage`)**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`, `RF-02`
  - **Archivos:** `paldaca_embed/context_processors.py`, `paldaca_embed/templates/includes/paldaca_embed.html`, `templates/base.html`, `CashFlow/settings.py`
  - **Verificación:** Oculta sidebar/navbar cuando `paldaca_embedded=True`, carga `paldaca-embed.css` y emite eventos `ready`/`loading` a `window.parent` detectando origen real.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest paldaca_embed/tests/test_embed.py -k "EmbedChromeTests" -p no:cacheprovider`

- [x] **T4 — Endpoint de salud `GET /healthz/` fuera de redirecciones y autenticación**
  - **Criterios vinculados:** `CA-4.1`
  - **Archivos:** `CashFlow/urls.py`, `paldaca_embed/embed.py`
  - **Verificación:** `GET /healthz/` devuelve `200 "ok"` (`text/plain`) y `/healthz/` permanece en `PALDACA_EMBED_EXCLUDED_PREFIXES`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest paldaca_embed/tests/test_embed.py -k "healthz" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD1 — Registrar criterios sin test de integración end-to-end directo (`GET /healthz/` vía `urls.py` y render completo de `base.html` + `paldaca_embed` context processor)**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`, `CA-4.1`
  - **Verificación documental:** Mantener documentado en `plan.md` (Sección 6 y Sección 8) que `EmbedChromeTests` usa un `Template` inline y los tests de middleware usan `RequestFactory` con vistas stub en lugar de resolver `CashFlow.urls`.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest paldaca_embed/tests/test_embed.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Añadir test de integración liviano contra `CashFlow/urls.py` para `GET /healthz/` y verificación del context processor `paldaca_embed.context_processors.paldaca_embed`.
- Cuando se decida activar SSO federado con el Portal Paldaca, seguir el playbook `docs/PALDACA_SSO.md` actualizando previamente esta especificación y la de `001-autenticacion-y-perfiles`.
