# Tareas: Fotos Adjuntas de Transacciones (`006-fotos-adjuntas-transacciones`)

## Implementado

- [x] **T1 — Modelo `TransactionPhoto`, ruta particionada UUID y señal `post_delete` con `on_commit`**
  - **Criterios vinculados:** `CA-1.1`, `CA-3.2`, `CA-3.3`
  - **Archivos:** `organizations/models.py`, `organizations/migrations/0023_transactionphoto.py`, `organizations/signals.py`, `organizations/apps.py`
  - **Verificación:** Almacenamiento en `transacciones/<org_id>/<tx_id>/<uuid>.jpg` y borrado diferido del archivo en disco tras eliminar `TransactionPhoto` o `Transaction`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "borra_el_archivo or borra_fotos_y_archivos" -p no:cacheprovider`

- [x] **T2 — Validación multicapa y compresión adaptativa JPEG/HEIC (`organizations/photos.py`)**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `RF-01`, `RF-02`
  - **Archivos:** `organizations/photos.py`, `CashFlow/settings.py`
  - **Verificación:** Rechaza archivos > `15 MB`, extensiones/MIMEs inválidos o falsos binarios (incluyendo falsos `.heic`); convierte JPG/PNG/WEBP/HEIC reales a JPEG optimizado `<= 40 KB` descartando EXIF y alfa.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "peso_menos or no_es_imagen or demasiado_grande or heic" -p no:cacheprovider`

- [x] **T3 — Validación neta de cupo en `TransactionPhotosForm` e integración atómica en `guardar_transaccion`**
  - **Criterios vinculados:** `CA-1.3`, `CA-1.4`, `CA-1.5`, `CA-3.1`
  - **Archivos:** `organizations/forms.py`, `organizations/views.py`, `organizations/audit.py`
  - **Verificación:** Descuenta solo `delete_photo_ids` propios de la transacción, bloquea exceso de tope antes y dentro de `atomic()`, impide guardado parcial si falla el formulario principal y bloquea a usuarios `Viewer`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "tope or eliminaciones or otra_transaccion or viewer_no_puede_subir or formulario_invalido" -p no:cacheprovider`

- [x] **T4 — Entrega autenticada aislada (`ver_foto_transaccion`), parcial AJAX (`listar_fotos_transaccion`) y eliminación directa (`eliminar_foto_transaccion`)**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`, `CA-3.2`
  - **Archivos:** `organizations/views.py`, `organizations/urls.py`, `templates/organizations/partials/fotos_transaccion.html`, `templates/organizations/partials/galeria_transaccion.html`
  - **Verificación:** Exige login (`302`), responde `404` a organizaciones ajenas, sirve JPEG con `nosniff` y `private, max-age=3600`, devuelve parcial HTML con `data-foto-id` y elimina foto vía `POST`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "ver_foto or listar_fotos or borrar_el_archivo" -p no:cacheprovider`

- [x] **T5 — Interfaz compartida `CFFotos`, visor `#photoModal` superpuesto y soporte `multipart` en las 3 plantillas**
  - **Criterios vinculados:** `CA-2.3`, `RF-03`
  - **Archivos:** `templates/organizations/partials/form_fotos_transaccion.html`, `templates/organizations/transacciones.html`, `templates/organizations/detalle_cuenta.html`, `templates/organizations/detalle_proyecto.html`, `static/js/organizations/fotos_transaccion.js`, `static/css/base/photos.css`
  - **Verificación:** Los tres modales tienen `enctype="multipart/form-data"` y `data-cf-loading`, y `#photoModal` fija `z-index > 2000`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "modales_de_transaccion or visor_de_fotos" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD1 — Registrar casos de borde sin test unitario aislado (`objetivo_no_alcanzado`, `eliminar_foto_transaccion` GET/Viewer)**
  - **Criterios vinculados:** `CA-1.1` (imagen irreductible), `CA-3.2` (`GET` → `404`, `Viewer` → bloqueado)
  - **Verificación documental:** Mantener documentada en `plan.md` (Sección 6) la falta de aserción automatizada sobre `transaccion.foto.objetivo_no_alcanzado` y sobre respuestas de `eliminar_foto_transaccion` ante `GET` o rol `Viewer`.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "foto or heic or modal" -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Evitar la doble ejecución de `validar_foto` en `crear_fotos()` cuando los archivos ya fueron validados por `TransactionPhotosForm.clean()`.
- Pasar `TRANSACTION_PHOTOS_MAX` desde el backend al parcial `form_fotos_transaccion.html` e `init` de `CFFotos` para evitar el literal `10` en plantilla y JS.
- Evaluar si `eliminar_foto_transaccion` debe emitir también un `TransactionAuditLog(action='updated')` y devolver `405` en lugar de `404` ante métodos distintos de `POST`.
