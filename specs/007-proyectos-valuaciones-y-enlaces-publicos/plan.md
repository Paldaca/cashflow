# Plan Técnico (Estado Actual): Proyectos, Valuaciones y Enlaces Públicos Compartidos (`007-proyectos-valuaciones-y-enlaces-publicos`)

## 1. Enfoque Técnico y Arquitectura
La feature agrupa cuatro subcomponentes construidos en `organizations/`:
1. **Control de acceso dual (Organización + Usuario):** Un proyecto pertenece a `Project.organization` y puede compartirse con otras organizaciones mediante `ProjectOrganizationAccess`. Adicionalmente, cada usuario debe contar con `ProjectUserAccess` para verlo en `lista_proyectos` y entrar a `detalle_proyecto` o gestionar sus valuaciones y enlaces.
2. **Consolidación trans-organizacional:** En `detalle_proyecto` y `proyecto_publico`, el queryset parte de `Transaction.objects.filter(project=project)` (sin filtrar por `org`), calculando KPIs (`balance_aggregates`, `currency_totals`, `project_totals_context`), gráficos (`get_chart_data(transactions_list)`, modo BCV por omisión) y el diccionario `orgs_data` para habilitar la creación/edición de movimientos imputados a cualquiera de las organizaciones participantes.
3. **Valuaciones (`Valuation`):** Se anotan en consulta mediante `Sum` sobre `transactions__` filtrando ingresos positivos (`amount_usd > 0` o `real_dollars > 0` y `amount_bs > 0`), computando `val.progress` (tope `100%`) en Python.
4. **Enlaces públicos firmados, restringidos a `Editor` y protegidos con contraseña por enlace (`ProjectShareLink`):** Generados por usuarios `Editor` (`@viewer_restricted`) con `django.core.signing.dumps({'proj_id': project.id}, salt=PROJECT_SHARE_SALT)` y `password_hash = make_password(password)` persistidos en BD, servidos en `/proyectos/compartido/<token>/` tras validar firma + fila con `password_hash` + verificación de contraseña en sesión (`unlocked_share_links`).

---

## 2. Archivos y Módulos Involucrados

| Ruta | Rol en la feature |
|------|-------------------|
| `organizations/models.py` | `Project`, `ProjectOrganizationAccess`, `ProjectUserAccess`, `Valuation`, `ProjectShareLink` (líneas 65-113, 236-251). |
| `organizations/migrations/` | `0002_*`, `0004_*`, `0005_*`, `0007_projectorganizationaccess_projectuseraccess`, `0018_projectsharelink`, `0024_projectsharelink_password_hash` (entre otras de PKs). |
| `organizations/forms.py` | `ProjectForm` (líneas 292-299), `ValuationForm` (líneas 301-333) y rama `if project:` de `TransactionForm.__init__` (líneas 157-176). |
| `organizations/views.py` | `project_totals_context` (179), `lista_proyectos` (1819), `guardar_proyecto` (1859), `eliminar_proyecto` (1892), `detalle_proyecto` (1909), `PROJECT_SHARE_SALT`, `_get_project_for_share`, `compartir_proyecto`, `listar_enlaces_compartidos`, `eliminar_enlace_compartido`, `proyecto_publico`, `guardar_valuacion`, `eliminar_valuacion`. |
| `organizations/urls.py` | Rutas `/proyectos/...` y `/valuaciones/...`. |
| `organizations/admin.py` | Registro de `ProjectAdmin`, `ProjectOrganizationAccessAdmin`, `ProjectUserAccessAdmin`, `ValuationAdmin`. |
| `templates/organizations/proyectos.html` | Listado de tarjetas de proyectos y modales de crear/editar/eliminar. |
| `templates/organizations/detalle_proyecto.html` | KPIs, panel colapsable de valuaciones, gráficos ApexCharts (`partials/charts_grid.html`, incluyendo centro de costo según `show_costcenter_chart`), filtros, tabla de transacciones y modales (transacción, valuación, compartir proyecto solo para `Editor`). |
| `templates/organizations/proyecto_publico_acceso.html` | Puerta de entrada con formulario de contraseña para destinatarios del enlace compartido (`hide_navbar`, `hide_sidebar`, `wide_layout`). |
| `templates/organizations/proyecto_publico.html` | Vista pública sin chrome (`hide_navbar`, `hide_sidebar`, `wide_layout`) con KPIs, 3 gráficos y tabla filtrable. |
| `templates/organizations/enlace_publico_invalido.html` | Página `404` amigable para enlaces manipulados, revocados o sin `password_hash`. |
| `static/js/organizations/proyectos.js`, `detalle_proyecto.js`, `proyecto_publico.js` | Modales de proyecto, orquestación multi-org en detalle de proyecto y recarga AJAX en vista pública (con recarga automática si expiró el desbloqueo en sesión). |
| `static/css/organizations/proyectos.css`, `detalle_proyecto.css` | Estilos específicos de proyectos. |
| `organizations/tests.py`, `organizations/test_kpi_conversion_bs.py`, `organizations/test_requiere_cuenta.py`, `organizations/test_project_share.py` | Pruebas de visibilidad de valuaciones (`Editor`/`Viewer`), edición/detalle/eliminación de transacciones compartidas, KPIs de proyecto, desbloqueo de `@requiere_cuenta`, y flujo completo de enlaces compartidos por `Editor` + contraseña al receptor + endurecimiento de secretos/configuración. |

---

## 3. Modelo de Datos y Contratos

### Esquema de Base de Datos
1. **`organizations_project`:** `id`, `organization_id` (FK `Organization`, CASCADE), `name` (`CharField(200)`), `description` (`TextField`, nullable).
2. **`organizations_projectorganizationaccess`:** `id`, `project_id` (FK), `organization_id` (FK), `unique_together = ('project', 'organization')`.
3. **`organizations_projectuseraccess`:** `id`, `user_id` (FK), `project_id` (FK), `unique_together = ('user', 'project')`.
4. **`organizations_valuation`:** `id`, `project_id` (FK CASCADE), `name` (`CharField(255)`), `amount_usd`, `amount_bs` (`DECIMAL(20, 2)`), `daily_rate` (`DECIMAL(20, 4)`).
5. **`organizations_projectsharelink`:** `id`, `project_id` (FK CASCADE), `token` (`CharField(255)`, `unique=True`), `password_hash` (`CharField(128)`, `blank=True`, `default=''`), `created_by_id` (FK `SET_NULL`, nullable), `created_at` (`auto_now_add=True`).

### Contratos HTTP
| Método y Ruta | Nombre URL | Decoradores / Acceso | Respuesta / Efecto |
|---------------|------------|----------------------|--------------------|
| `GET /proyectos/` | `lista_proyectos` | `@login_required`, `@requiere_cuenta` | `200` con proyectos accesibles anotados con `total_balance_*`. |
| `POST /proyectos/guardar/` (`/<proj_id>/`) | `crear_proyecto`, `editar_proyecto` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Crea (y añade `ProjectUserAccess`) o edita proyecto propio (`404` si compartido). |
| `POST /proyectos/eliminar/<proj_id>/` | `eliminar_proyecto` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Elimina proyecto propio (`404` si compartido). |
| `GET /proyectos/detalle/<proj_id>/` | `detalle_proyecto` | `@login_required`, `@requiere_cuenta` | `200` detalle consolidado (propio o compartido con `ProjectUserAccess`). |
| `POST /proyectos/<proj_id>/compartir/` | `compartir_proyecto` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Valida `password` no vacía y persiste `password_hash = make_password(password)`; `200` JSON `{'ok': True, 'url', 'link'}` o `400`/`405` (bloqueado para `Viewer`). |
| `GET /proyectos/enlaces/listar/` | `listar_enlaces_compartidos` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Devuelve `200` JSON `{'ok': True, 'links': [...]}` de proyectos con `ProjectUserAccess` sin pedir contraseña maestra (`405` si no es `GET`; bloqueado para `Viewer`). |
| `POST /proyectos/enlaces/<link_id>/eliminar/` | `eliminar_enlace_compartido` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Revoca `ProjectShareLink` accesible (`404` si no); `200` `{'ok': True}` o `405` (bloqueado para `Viewer`). |
| `GET / POST /proyectos/compartido/<token>/` | `proyecto_publico` | Público (sin login, exige clave del enlace) | `404` si firma inválida/revocado/sin `password_hash`; `200` `proyecto_publico_acceso.html` si falta desbloquear; `403` si clave errónea; `302` tras desbloqueo y `200` `proyecto_publico.html` una vez desbloqueado en sesión. |
| `POST /valuaciones/guardar/<proj_id>/` (`/<val_id>/`) | `crear_valuacion`, `editar_valuacion` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Crea o edita valuación en proyecto accesible; `302` a `detalle_proyecto`. |
| `POST /valuaciones/eliminar/<val_id>/` | `eliminar_valuacion` | `@login_required`, `@viewer_restricted`, `@requiere_cuenta` | Elimina valuación verificando org + `ProjectUserAccess`; `302`. |

### Eventos de Logging (`debug_event`)
- `proyecto.compartir.publico.acceso_denegado` (`WARNING`)
- `proyecto.compartir.generado` (`DEBUG`)
- `proyecto.compartir.eliminado` (`DEBUG`)

---

## 4. Dependencias Internas y Externas
- **Internas:** `001` (`@viewer_restricted`), `002` (`get_bcv_rate`), `003` (`@requiere_cuenta`, `session['org_id']`), `004` (`Account`, `Category`, `CostCenter`), `005` (`Transaction`, `TransactionForm`, `_transacciones_accesibles`), `008` (`get_chart_data`, enlaces a exportación PDF/XLSX). `paldaca_embed` excluye `/proyectos/compartido/`.
- **Externas:** `ApexCharts` (CDN en `templates/base.html`) y `django.core.signing`.

---

## 5. Decisiones Clave Inferidas
1. **Doble compuerta `ProjectOrganizationAccess` + `ProjectUserAccess`:** Permite que una organización comparta un proyecto con otra organización sin exponer automáticamente ese proyecto a todos los miembros de la organización receptora; un administrador decide qué miembros específicos acceden.
2. **Almacenar tokens firmados en `ProjectShareLink` además de usar `signing.dumps`:** La firma criptográfica impide enumerar o adivinar `proj_id` en la URL, y la tabla `ProjectShareLink` permite auditar quién generó cada enlace y revocarlo individualmente al instante.
3. **Contraseña individual por enlace hasheada en BD (`ProjectShareLink.password_hash`):** Sustituye la contraseña global única del servidor (`PROJECT_SHARE_PASSWORD`), eliminando secretos hardcodeados en el repositorio, restringiendo toda gestión de enlaces al rol `Editor` mediante `@viewer_restricted`, y permitiendo definir y rotar claves independientes por cada destinatario. Los enlaces previos sin `password_hash` pasan a rechazarse con `404` por seguridad.

---

## 6. Riesgos y Deuda Técnica (Informativo)
- Faltan tests automatizados directos para CRUD de `Project` y CRUD de `Valuation`.
- Duplicación de código de filtrado entre `detalle_proyecto` y `proyecto_publico`, y soporte incompleto de `EUR` en las plantillas `proyectos.html`, `detalle_proyecto.html` (menú de reportes) y `proyecto_publico.html` (tabla).
- `TransactionForm.clean()` vs. `ValuationForm.clean()`: `ValuationForm` duplica la conversión dual y conserva `if rate < 0:` inalcanzable tras `if rate <= 0:`.

---

## 7. Cumplimiento de `constitution.md`

| Regla | Estado | Detalle |
|-------|--------|---------|
| `R1.1`, `R3.3`, `R3.4` (Aislamiento, sesión, `@requiere_cuenta`) | Cumple | Respeta sesión y `@requiere_cuenta` (con excepción explícita de `proyecto_publico` sin sesión). |
| `R1.2` (Pistas monetarias aisladas) | Cumple parcial | El backend separa las 4 pistas, pero las plantillas `proyectos.html` y `proyecto_publico.html` omiten `EUR`. |
| `R4.1`–`R4.4` (Convenciones y plantillas) | Cumple | Modelos en inglés, FBVs/mensajes en español, sin comentarios `{# #}` multilínea. |
| `R5.3` (Tests en español y permisos) | Cumple parcial | Hay cobertura para valuaciones en `Viewer` y KPIs; faltan tests para enlaces públicos y CRUD de proyectos/valuaciones. |
| `R6.1`, `R6.4` (Logging y contratos JSON) | Cumple | Endpoints de compartir emiten `debug_event` y devuelven `JsonResponse({'ok': ...}, status=...)`. |
| `R7.1`, `R7.3`, `R7.6` (Secretos, `@viewer_restricted`, triple validación pública) | Cumple | Sin secretos hardcodeados; `compartir_proyecto`, `listar_enlaces_compartidos` y `eliminar_enlace_compartido` protegidos con `@viewer_restricted` y UI oculta para `Viewer`; `proyecto_publico` exige firma válida, fila con `password_hash` no vacío y desbloqueo previo por contraseña en sesión. |

---

## 8. Estrategia de Tests Existente
- **`organizations/tests.py::TransactionAccessTest`:** Verifica visibilidad de valuaciones para `Editor` y `Viewer` (y ocultación de botones `"Añadir Valuación"` / `"Nueva Transacción"` para `Viewer`), más edición/detalle/eliminación de transacciones de un proyecto compartido.
- **`organizations/test_kpi_conversion_bs.py`:** `test_kpi_de_proyecto_muestra_conversion` verifica las 3 líneas de conversión BCV en `detalle_proyecto`.
- **`organizations/test_requiere_cuenta.py`:** Verifica bloqueo de `lista_proyectos`, `crear_proyecto` y `listar_enlaces_compartidos` sin cuentas, y desbloqueo cuando hay un proyecto compartido con `ProjectUserAccess`.
- **`organizations/test_project_share.py`:** Verifica visibilidad y permisos `Editor` vs `Viewer`, creación con contraseña por enlace (y rechazo si vacía), listado sin contraseña maestra, revocación y flujo completo de `proyecto_publico` (acceso restringido por contraseña, rechazo `403`, desbloqueo en sesión y `404` ante firma alterada/revocado/heredado), además de validaciones de secretos/entorno en `CashFlow/settings.py`, `CashFlow/db.py` y `create_superuser.py`.
