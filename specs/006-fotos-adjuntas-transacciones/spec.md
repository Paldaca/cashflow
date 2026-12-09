# Especificación: Fotos Adjuntas de Transacciones (`006-fotos-adjuntas-transacciones`)

## 1. Resumen y Problema que Resuelve
Permite adjuntar comprobantes, facturas o recibos fotográficos opcionales a cada transacción (tanto al crearla como al editarla desde `Transacciones`, `Detalle de Cuenta` o `Detalle de Proyecto`), visualizarlos en una galería de solo lectura y visor ampliado (`#photoModal`), y eliminarlos individualmente o en cascada.

Resuelve cuatro problemas críticos de seguridad, compatibilidad y almacenamiento:
1. **Compatibilidad móvil (iPhone):** Acepta formatos `JPG`, `PNG`, `WEBP` y `HEIC`/`HEIF`, incluso cuando el navegador reporta tipos MIME genéricos (`application/octet-stream`).
2. **Acotación de disco y sanitización:** Todo archivo aceptado se verifica estructuralmente, se rota según su orientación EXIF, se aplana cualquier canal alfa sobre fondo blanco y se recomprime íntegramente a `JPEG` optimizado hasta quedar por debajo del objetivo configurado (`40 KB` por defecto), descartando metadatos EXIF (geolocalización) y posibles payloads incrustados.
3. **Privacidad y aislamiento multi-organización:** Las fotos no se exponen por una ruta pública estática de `MEDIA_URL`, sino a través de una vista autenticada que devuelve `404` ante cualquier intento de acceso ajeno.
4. **Integridad archivo–base de datos:** Los archivos en disco se eliminan únicamente tras confirmar el commit en base de datos (`on_commit`), evitando pérdida de archivos si la transacción hace rollback.

---

## 2. Usuarios y Actores
- **Usuario `Editor`:** Puede adjuntar fotos al crear o editar transacciones accesibles (hasta el tope configurado), marcar fotos existentes para eliminarlas al guardar y eliminar una foto directamente por endpoint `POST`.
- **Usuario `Viewer`:** Puede visualizar la galería de solo lectura en el detalle de la transacción y abrir el visor ampliado, pero no ve el selector de archivos (`#fotosInput`) ni los botones de eliminación, y cualquier intento `POST` de subida o borrado es bloqueado por `@viewer_restricted`.
- **Visitante anónimo o usuario de otra organización sin acceso:** No puede acceder ni listar ni descargar ninguna foto; recibe redirección a login (si es anónimo) o HTTP `404` (si pertenece a otra organización sin proyecto compartido accesible).

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Validar cada archivo antes de procesar o guardar: peso máximo de subida (`15 MB`), extensión permitida (`.jpg`, `.jpeg`, `.png`, `.webp`, `.heic`, `.heif`), tipo MIME permitido o genérico, y decodificación estructural real con Pillow (`Image.verify()`).
- Recomprimir todas las imágenes válidas a JPEG progresivo optimizado buscando la mayor dimensión y calidad (`1600..480 px`, calidad `85..30`) que cumpla el objetivo de peso (`40 KB` por defecto).
- Garantizar el tope máximo por transacción (`10` fotos por defecto) contabilizando el saldo neto (`existentes - eliminadas_en_esta_petición + nuevas`), y volver a verificarlo dentro de `transaction.atomic()`.
- Mantener una UX consistente en los tres modales de transacción (`transacciones.html`, `detalle_cuenta.html`, `detalle_proyecto.html`) con `enctype="multipart/form-data"`, indicador de carga (`data-cf-loading`), galería editable y visor superpuesto (`z-index > 2000`).
- Eliminar archivos físicos del storage automáticamente (`post_delete` + `on_commit`) tanto al borrar fotos individuales como al eliminar una transacción completa en cascada.

### No-Objetivos
- Servir archivos multimedia por URL pública sin autenticación o compartir fotos en el enlace público sin login (`proyecto_publico`).
- Adjuntar documentos no gráficos (PDF, Word, Excel) como comprobantes de transacción.
- Reordenar manualmente fotos mediante drag-and-drop en la UI (la columna `position` existe en el modelo y se incrementa secuencialmente al subir, sin UI de reordenamiento).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Subida, validación y recompresión de fotos al crear o editar transacciones
Como usuario `Editor`, quiero adjuntar fotografías desde PC o iPhone al crear o editar una transacción para conservar los comprobantes sin saturar el almacenamiento.

- **CA-1.1 (Subida exitosa y compresión bajo el objetivo):**
  - **Given** una transacción válida creada o editada por un usuario `Editor` con una o más imágenes válidas (`JPG`, `PNG`, `WEBP` o `HEIC`/`HEIF`, incluso con `Content-Type: application/octet-stream`),
  - **When** envía el formulario multipart (`crear_transaccion` o `editar_transaccion`),
  - **Then** cada foto queda almacenada como archivo `.jpg` válido bajo `transacciones/<org_id>/<trans_id>/<uuid>.jpg` con `size_bytes`, `width`, `height`, `original_filename` y `uploaded_by` registrados, y con peso menor o igual a `TRANSACTION_PHOTO_TARGET_BYTES` (`40 KB` por defecto, o dimensión/calidad mínima si la imagen es irreductible).
- **CA-1.2 (Rechazo de archivos no válidos o demasiado grandes con rollback atómico):**
  - **Given** un archivo que excede `TRANSACTION_PHOTO_MAX_UPLOAD_BYTES` (`15 MB`), tiene extensión no permitida, MIME inválido, está dañado o es un binario arbitrario renombrado (ej. `virus.jpg` o `falso.heic`),
  - **When** se envía junto al formulario de transacción,
  - **Then** `validar_foto` lo rechaza con mensaje descriptivo en español, no se crea ni modifica la transacción ni ninguna otra foto, y no quedan archivos huérfanos en el storage.
- **CA-1.3 (Atomicidad si falla el formulario principal de la transacción):**
  - **Given** archivos de imagen válidos enviados junto a un `TransactionForm` inválido (ej. sin `description`),
  - **When** se procesa `guardar_transaccion`,
  - **Then** no se guarda la transacción, no se crean registros `TransactionPhoto` ni archivos `.jpg` en disco, y el mensaje de error avisa al usuario que las fotos seleccionadas deben volver a adjuntarse.
- **CA-1.4 (Control del tope máximo y canje con eliminaciones en el mismo request):**
  - **Given** una transacción con `N` fotos existentes y un máximo `TRANSACTION_PHOTOS_MAX` (`10` por defecto),
  - **When** el usuario intenta editar superando `existentes - eliminadas_de_esta_transacción + nuevas > MAX`,
  - **Then** rechaza toda la edición sin alterar las fotos ni los campos de la transacción; si elimina `K` fotos propias en la misma petición de modo que el total neto no exceda `MAX`, la operación tiene éxito y borra las marcadas tras confirmar el commit.
- **CA-1.5 (Bloqueo a usuario `Viewer`):**
  - **Given** un usuario con rol `Viewer`,
  - **When** intenta subir fotos mediante `POST` o inspecciona el modal de carga,
  - **Then** la UI no muestra el input de archivos ni botones de eliminar, y el servidor rechaza cualquier `POST` sin crear transacciones ni fotos.

### HU-2: Consulta segura, listado parcial y visor ampliado
Como usuario autorizado de la organización, quiero ver las miniaturas y abrir las fotos en tamaño completo sin exponerlas a otras organizaciones.

- **CA-2.1 (Entrega autenticada y aislada de archivo binario):**
  - **Given** una foto asociada a una transacción de la organización `A`,
  - **When** un usuario con acceso (propio de `A` o vía proyecto compartido accesible) solicita `GET /transacciones/fotos/<foto_id>/`,
  - **Then** recibe el archivo con `Content-Type: image/jpeg`, `Content-Disposition: inline`, `Cache-Control: private, max-age=3600` y `X-Content-Type-Options: nosniff`; un usuario anónimo es redirigido a login (`302`), y un usuario autenticado de otra organización sin acceso recibe `404` (nunca `403`).
- **CA-2.2 (Fragmento HTML de fotos existentes para el modal de edición):**
  - **Given** una transacción accesible con fotos guardadas,
  - **When** el cliente solicita `GET /transacciones/<trans_id>/fotos/`,
  - **Then** recibe HTTP `200` con el parcial `fotos_transaccion.html` conteniendo los elementos `data-foto-id="<id>"` y botones de marcado solo si no es `Viewer`.
- **CA-2.3 (Visor ampliado sobre otros modales y soporte multipart en las 3 plantillas):**
  - **Given** los modales `#transactionForm` en `transacciones.html`, `detalle_cuenta.html` y `detalle_proyecto.html`, y el visor `#photoModal`,
  - **When** se renderizan en la interfaz,
  - **Then** los tres formularios declaran `enctype="multipart/form-data"` y `data-cf-loading`, y `#photoModal` tiene un `z-index` superior al de `.cf-modal` (`> 2000`) para mostrarse encima de los modales de detalle o edición.

### HU-3: Eliminación individual, protección contra IDs ajenos y cascada
Como usuario `Editor`, quiero eliminar fotos individuales o la transacción completa asegurándome de liberar el espacio en disco y no afectar fotos de otras transacciones.

- **CA-3.1 (Protección contra borrado de fotos de otra transacción):**
  - **Given** una foto perteneciente a la transacción `A`,
  - **When** en `POST /transacciones/guardar/<tx_B.id>/` se envía `delete_photo_ids=<foto_A.id>`,
  - **Then** `TransactionPhotosForm` y `eliminar_fotos` intersectan los IDs exclusivamente contra `tx_B.photos`, dejando intacta la foto de `tx_A`.
- **CA-3.2 (Eliminación directa vía endpoint y limpieza física en disco):**
  - **Given** una foto accesible para el usuario `Editor`,
  - **When** envía `POST /transacciones/fotos/<foto_id>/eliminar/`,
  - **Then** elimina la fila en BD, registra `transaccion.foto.eliminada`, responde `{"ok": true}` y la señal `post_delete` borra el archivo `.jpg` del storage al confirmarse la transacción (`on_commit`).
- **CA-3.3 (Borrado en cascada al eliminar una transacción):**
  - **Given** una transacción con fotos almacenadas en `MEDIA_ROOT`,
  - **When** se elimina la transacción mediante `POST /transacciones/eliminar/<trans_id>/`,
  - **Then** se eliminan en cascada todas sus filas `TransactionPhoto` y el receptor `post_delete` (al desactivar fast-delete de Django) borra todos los archivos `.jpg` del disco al hacer commit.

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** Los límites (`TRANSACTION_PHOTOS_MAX=10`, `TRANSACTION_PHOTO_TARGET_BYTES=40960`, `TRANSACTION_PHOTO_MAX_UPLOAD_BYTES=15728640`) deben ser configurables vía variables de entorno en `CashFlow/settings.py` y leídos dinámicamente por `photos.py` para permitir `override_settings` en pruebas.
- **RF-02:** `procesar_foto()` debe normalizar la rotación EXIF (`ImageOps.exif_transpose`), convertir imágenes con transparencia (`RGBA`, `LA`, `P`) sobre fondo blanco RGB `(255, 255, 255)` y guardar sin metadatos originales.
- **RF-03:** En el cliente (`CFFotos`), cuando el usuario elige archivos superando el cupo disponible, el módulo debe alertar y truncar la selección al cupo restante, manteniendo sincronizado el `<input type="file">` mediante `DataTransfer`.

### Requisitos No Funcionales
- **RNF-01 (Seguridad de imágenes y anti-XSS):** Validación en 4 capas (peso, extensión, MIME + `TIPOS_DESCONOCIDOS`, `Image.verify()` con captura de `Image.DecompressionBombError`), recodificación completa a JPEG, nombres UUID no predecibles (`uuid4().hex`) y cabecera `X-Content-Type-Options: nosniff`.
- **RNF-02 (Eficiencia de compresión):** `comprimir_a_objetivo` sondea primero la calidad mínima (`30`) en cada dimensión (`1600, 1280, 1024, 800, 640, 480`) y aplica búsqueda binaria sobre `CALIDADES = (85, 75, 65, 55, 45, 38, 30)` para reducir el número de recodificaciones (~4 por foto).
- **RNF-03 (Persistencia en Docker/Coolify):** `MEDIA_ROOT` (`/app/media` en producción) debe residir en un volumen persistente; el contenedor aborta el arranque si detecta almacenamiento efímero.

---

## 6. Casos Límite
- **Imagen irreductible por debajo de `40 KB` (ej. ruido puro a `480px` con calidad `30`):** `comprimir_a_objetivo` no falla ni rechaza la foto; guarda la versión mínima (`480px`, calidad `30`) y emite el evento `transaccion.foto.objetivo_no_alcanzado` con tamaño y dimensiones reales.
- **Duplicación de transacción desde `detalle_proyecto.js`:** `duplicateTransaction()` llama a `editTransaction(0, ...)`; `CFFotos.cargarExistentes(id)` corta inmediatamente si `!id` para evitar un `GET /transacciones/0/fotos/` (`404`).
- **Transacción con `MEDIA_ROOT` configurado en una organización sin cuentas (`ver_foto_transaccion`):** `ver_foto_transaccion` está decorada con `@login_required` (sin `@requiere_cuenta`), mientras que `listar_fotos_transaccion` y `eliminar_foto_transaccion` sí exigen `@requiere_cuenta`.

---

## 7. Observaciones sobre Comportamientos Actuales
1. **Endpoint `eliminar_foto_transaccion` sin uso activo desde el modal de edición:** `eliminar_foto_transaccion` (`/transacciones/fotos/<foto_id>/eliminar/`) está implementado, funcional y cubierto por tests, aunque `CFFotos` en el frontend opta por marcar fotos con inputs ocultos `delete_photo_ids` y borrarlas atómicamente al enviar `guardar_transaccion` (de modo que cancelar el modal no borra fotos).
2. **Tope en frontend hardcodeado a `10`:** En `templates/organizations/partials/form_fotos_transaccion.html` (`0 / 10`, `"Hasta 10 fotos"`) y el default de `CFFotos` (`maxFotos: 10`), el valor `10` no se inyecta dinámicamente desde `settings.TRANSACTION_PHOTOS_MAX`. Si se cambia la variable de entorno en producción sin tocar la plantilla, la UI seguirá mostrando `10` mientras el backend aplicará el valor de entorno.
3. **`eliminar_foto_transaccion` devuelve `Http404` si el método HTTP no es `POST`:** A diferencia de `compartir_proyecto` o `eliminar_enlace_compartido` que devuelven `JsonResponse(..., status=405)`, `eliminar_foto_transaccion` lanza `raise Http404`.
4. **Doble apertura con Pillow por foto subida:** `validar_foto()` abre y verifica la imagen en `TransactionPhotosForm.clean()`, y luego `crear_fotos()` vuelve a llamar a `validar_foto(archivo)` y `procesar_foto(archivo)`, abriendo el archivo tres veces por cada foto subida.
5. **No hay `TransactionAuditLog` al llamar directamente a `eliminar_foto_transaccion`:** Borrar una foto por el endpoint AJAX elimina la fila y el archivo sin registrar un `TransactionAuditLog(action='updated')` (sí emite `debug_event("transaccion.foto.eliminada", ...)`), mientras que borrarla dentro de `guardar_transaccion` sí actualiza la auditoría con el nuevo `photos_count`.

---

## 8. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (el comportamiento de compresión, seguridad, límites y fallback está completamente especificado y cubierto por pruebas).
