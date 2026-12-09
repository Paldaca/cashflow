# Plan Técnico (Estado Actual): Fotos Adjuntas de Transacciones (`006-fotos-adjuntas-transacciones`)

## 1. Enfoque Técnico y Arquitectura
La sub-feature desacopla el procesamiento de imágenes, el formulario de validación de adjuntos, las señales de limpieza y la UI compartida para operar sobre los tres flujos de edición de transacciones (`transacciones`, `detalle_cuenta`, `detalle_proyecto`):
- **Módulo de dominio `organizations/photos.py`:** Registra `pillow_heif.register_heif_opener()` al importarse y expone `validar_foto`, `comprimir_a_objetivo`, `procesar_foto`, `crear_fotos` y `eliminar_fotos`.
- **Formulario independiente `TransactionPhotosForm`:** Separado de `TransactionForm` porque `guardar_transaccion` sigue patrón PRG (siempre redirige) y la validación del tope requiere conocer `transaction.photos.count()` y la intersección segura de `delete_photo_ids` antes de abrir el bloque `atomic()`.
- **Entrega segura de medios:** `CashFlow/urls.py` no monta `MEDIA_URL`; todo acceso pasa por `ver_foto_transaccion` que delega en `_foto_accesible` (usa `_transacciones_accesibles`) y responde `FileResponse` con cabeceras restrictivas.
- **Limpieza transaccional en disco (`organizations/signals.py`):** Receptor `post_delete` sobre `TransactionPhoto` que agenda `storage.delete(nombre)` dentro de `db_transaction.on_commit()`.

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `organizations/models.py` | `transaction_photo_path` (líneas 170-177) y modelo `TransactionPhoto` (líneas 180-206). |
| `organizations/migrations/0023_transactionphoto.py` | Migración de creación de tabla e índice `(transaction, position)`. |
| `organizations/photos.py` | Validación multicapa (`validar_foto`), compresión adaptativa por búsqueda binaria (`comprimir_a_objetivo`), normalización EXIF/alfa (`procesar_foto`), `crear_fotos` y `eliminar_fotos`. |
| `organizations/signals.py` | Receptor `borrar_archivo_de_foto` (`post_delete` + `on_commit`). |
| `organizations/apps.py` | Importa `organizations.signals` en `ready()` para asegurar el registro del receptor. |
| `organizations/forms.py` | `TransactionPhotosForm` (líneas 193-235). |
| `organizations/views.py` | Integración atómica en `guardar_transaccion` (líneas 1267-1329) y vistas `_foto_accesible`, `ver_foto_transaccion`, `listar_fotos_transaccion`, `eliminar_foto_transaccion` (líneas 1385-1454). |
| `organizations/urls.py` | Rutas `transacciones/<trans_id>/fotos/`, `transacciones/fotos/<foto_id>/`, `transacciones/fotos/<foto_id>/eliminar/`. |
| `organizations/audit.py` | Incluye `photos_count` y lista `photos` (`id`, `filename`, `uploaded_at`) en el snapshot de auditoría. |
| `CashFlow/settings.py` | `MEDIA_URL`, `MEDIA_ROOT`, `STORAGES['default']`, `TRANSACTION_PHOTOS_MAX`, `TRANSACTION_PHOTO_TARGET_BYTES`, `TRANSACTION_PHOTO_MAX_UPLOAD_BYTES`. |
| `docker/entrypoint.sh`, `docker-compose.yml`, `README.md` | Verificación obligatoria de volumen persistente `media_data` en `/app/media` y advertencia de respaldos. |
| `templates/organizations/partials/form_fotos_transaccion.html` | Widget de carga y rejilla de edición incluido en los 3 modales. |
| `templates/organizations/partials/fotos_transaccion.html` | Fragmento devuelto por AJAX con fotos existentes. |
| `templates/organizations/partials/galeria_transaccion.html` | Galería de solo lectura en `detalle_transaccion.html`. |
| `templates/base.html` / plantillas de transacciones | Visor `#photoModal` y carga de `fotos_transaccion.js` y `photos.css`. |
| `static/js/organizations/fotos_transaccion.js` | Módulo `CFFotos` (gestión de `DataTransfer`, `ObjectURL`s, marcado `delete_photo_ids` y visor `#photoModal`). |
| `static/css/base/photos.css` | Estilos de rejilla y `z-index > 2000` para `#photoModal`. |
| `organizations/tests.py` | 17 pruebas funcionales y de regresión HTML/CSS (líneas 496-972). |

---

## 3. Modelo de Datos y Contratos

### Esquema de Base de Datos (`organizations_transactionphoto`)
- `id`: `BigAutoField` (PK).
- `transaction_id`: `ForeignKey(Transaction, on_delete=CASCADE, related_name='photos')`.
- `image`: `ImageField(upload_to=transaction_photo_path, max_length=255)` → `transacciones/<org_id>/<tx_id>/<uuid4.hex>.jpg`.
- `original_filename`: `CharField(max_length=255, blank=True)`.
- `size_bytes`: `PositiveIntegerField(default=0)`.
- `width`, `height`: `PositiveIntegerField(default=0)`.
- `position`: `PositiveSmallIntegerField(default=0)`.
- `uploaded_by_id`: `ForeignKey(User, on_delete=SET_NULL, null=True, blank=True, related_name='transaction_photos')`.
- `uploaded_at`: `DateTimeField(auto_now_add=True)`.
- Índice y orden: `ordering = ['position', 'id']`, `Index(fields=['transaction', 'position'])`.

### Contratos HTTP
| Método y Ruta | Nombre URL | Decoradores | Respuesta / Efecto |
|---------------|------------|-------------|--------------------|
| `POST /transacciones/guardar/` (`/<trans_id>/`) | `crear_transaccion`, `editar_transaccion` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Procesa `photos` (`FILES`) y `delete_photo_ids` (`POST`) junto a `TransactionForm` en `atomic()`. |
| `GET /transacciones/<trans_id>/fotos/` | `listar_fotos_transaccion` | `@login_required`, `@requiere_cuenta` | `200` parcial HTML `fotos_transaccion.html` (`404` si no hay sesión o no es accesible). |
| `GET /transacciones/fotos/<foto_id>/` | `ver_foto_transaccion` | `@login_required` | `200` binario `image/jpeg` (`inline`, `Cache-Control: private, max-age=3600`, `X-Content-Type-Options: nosniff`); `404` si ajena. |
| `POST /transacciones/fotos/<foto_id>/eliminar/` | `eliminar_foto_transaccion` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Elimina foto (`404` si no es POST o es ajena); `200` `{"ok": true}`. |

### Eventos de Logging (`debug_event`)
- `transaccion.foto.objetivo_no_alcanzado` (`DEBUG`)
- `transaccion.foto.acceso_denegado` (`WARNING` → `cashflow.errors`)
- `transaccion.foto.eliminada` (`DEBUG`)
- `transaccion.fotos.error` (`ERROR` → `cashflow.errors`)

---

## 4. Dependencias Internas y Externas
- **Internas:** `001` (`@viewer_restricted`), `003` (`@requiere_cuenta`, `session['org_id']`), `005` (`Transaction`, `guardar_transaccion`, `_transacciones_accesibles`, `TransactionAuditLog`).
- **Externas:** `pillow==12.2.0` (`Image`, `ImageOps`, `UnidentifiedImageError`, `DecompressionBombError`) y `pillow-heif==1.5.0`.

---

## 5. Decisiones Clave Inferidas
1. **Recompresión forzosa a JPEG en vez de conservar el formato original:** Uniformiza el `Content-Type: image/jpeg` al servir, garantiza compatibilidad universal para HEIC de iOS en navegadores de escritorio, acota el peso a `~40 KB` por foto y neutraliza payloads o EXIF sensibles en un único paso.
2. **Módulo cliente autónomo `CFFotos` + fragmento AJAX `listar_fotos_transaccion`:** Evita modificar las firmas posicionales divergentes de `editTransaction(...)` en tres plantillas distintas y resuelve la inmutabilidad de `FileList` con `DataTransfer`.
3. **Diferir borrado en storage con `on_commit` y re-verificar tope dentro de `atomic()`:** Protege la consistencia ante rollbacks y evita condiciones de carrera si dos envíos simultáneos intentan superar `TRANSACTION_PHOTOS_MAX`.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- `validar_foto` se invoca dos veces por archivo en la misma petición (en `TransactionPhotosForm.clean()` y dentro de `crear_fotos()`).
- El tope `10` aparece literal en `form_fotos_transaccion.html` y `fotos_transaccion.js` sin leer `settings.TRANSACTION_PHOTOS_MAX`.
- `eliminar_foto_transaccion` no registra un `TransactionAuditLog(action='updated')` en BD y responde `404` (en lugar de `405`) si recibe `GET`.
- Falta prueba unitaria específica que verifique el caso de imagen irreductible (`transaccion.foto.objetivo_no_alcanzado`) o el borrado directo vía `eliminar_foto_transaccion` con retorno JSON para usuario autorizado vs. `Viewer`.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R2.3`, `R2.5`, `R8.1` (Volumen persistente, Pillow/pillow-heif, entrypoint) | Cumple | `entrypoint.sh` exige montaje en `/app/media`; `photos.py` usa `pillow` y `pillow-heif`. |
| `R3.5`, `R4.4` (Plantillas/estáticos modulares, sin `{# #}` multilínea) | Cumple | Parciales en `templates/organizations/partials/`, `CFFotos` en `static/js/organizations/` y `photos.css`. |
| `R5.1`–`R5.3` (Tests con `tmp_path` en `MEDIA_ROOT`, nombres en español y permisos) | Cumple | Todos los tests de fotos redirigen `settings.MEDIA_ROOT = str(tmp_path)` y prueban alcance, anónimo y `Viewer`. |
| `R6.1` (Eventos `debug_event`) | Cumple | Emite `transaccion.foto.*` y `transaccion.fotos.error` con enrutamiento por prefijo. |
| `R7.3`, `R7.4`, `R7.5` (`@viewer_restricted`, aislamiento y sanitización binaria) | Cumple | Validación completa con Pillow, `UUID`, `nosniff`, sin ruta pública de `MEDIA_URL` y `404` ante acceso ajeno. |
| `R8.6` (Atomicidad y limpieza `on_commit`) | Cumple | `guardar_transaccion` usa `atomic()` y `signals.py` usa `db_transaction.on_commit`. |

---

## 8. Estrategia de Tests Existente
- **`organizations/tests.py` (17 tests dedicados, líneas 558-972):**
  - Alta, metadatos y creación física en disco (`test_subir_fotos_crea_registros_y_archivos`).
  - Límite de peso objetivo frente a imagen de ruido puro de alta resolución (`test_toda_foto_guardada_pesa_menos_del_objetivo`).
  - Tope máximo y cálculo neto descontando eliminaciones (`test_rechaza_la_foto_que_supera_el_tope`, `test_el_tope_considera_las_eliminaciones`).
  - Rechazo atómico de archivos no-imagen, archivos pesados y formularios principales inválidos (`test_rechaza_archivo_que_no_es_imagen`, `test_rechaza_archivo_demasiado_grande`, `test_formulario_invalido_no_guarda_fotos`).
  - Borrado físico `on_commit` individual y en cascada al borrar transacción (`test_eliminar_foto_borra_el_archivo_del_disco`, `test_eliminar_transaccion_borra_fotos_y_archivos`).
  - Aislamiento de IDs entre transacciones, alcance por organización (`404`), anónimo (`302`), `Viewer` (`test_no_se_pueden_eliminar_fotos_de_otra_transaccion`, `test_ver_foto_respeta_el_alcance_de_organizacion`, `test_ver_foto_sin_login_redirige`, `test_viewer_no_puede_subir_fotos`).
  - Fragmento AJAX y regresiones HTML/CSS (`test_listar_fotos_devuelve_el_partial`, `test_modales_de_transaccion_tienen_enctype`, `test_el_visor_de_fotos_se_dibuja_sobre_los_demas_modales`).
  - Soporte HEIC de iPhone y rechazo de falso HEIC (`test_acepta_heic_y_lo_convierte_a_jpg`, `test_acepta_heic_con_content_type_generico`, `test_sigue_rechazando_un_no_imagen_con_extension_heic`).
