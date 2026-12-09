# Tareas: Autenticación, Recuperación de Contraseña y Perfiles de Rol (`001-autenticacion-y-perfiles`)

## Implementado

- [x] **TD1 — Resolver aclaración sobre vigencia del autorregistro público (`/accounts/registro/`)**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`
  - **Archivos:** `specs/001-autenticacion-y-perfiles/spec.md`
  - **Verificación documental:** Aclarado el 2026-12-09: el alta operativa y asignación de rol se realizan desde `/superadmin/usuarios/` (`009-panel-superadmin`); `/accounts/registro/` queda documentado como flujo legacy vigente en código.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest accounts/ -p no:cacheprovider`

- [x] **T1 — Modelo `Profile` y provisión automática por señales `post_save`**
  - **Criterios vinculados:** `CA-4.1`
  - **Archivos:** `accounts/models.py`, `accounts/migrations/0001_initial.py`, `accounts/migrations/0002_alter_profile_id.py`
  - **Verificación:** Al crear o guardar un `User`, existe `user.profile` con `edit='Editor'` por defecto.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "viewer" -p no:cacheprovider`

- [x] **T2 — Context processor `user_permissions` y exposición global de rol en plantillas**
  - **Criterios vinculados:** `CA-4.1`
  - **Archivos:** `accounts/context_processors.py`, `CashFlow/settings.py`, `templates/base.html`
  - **Verificación:** Toda vista renderizada expone `user_is_viewer`, `user_is_editor` y `user_role`, forzando `user_is_viewer=False` y `user_is_editor=True` para `is_superuser=True`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "test_valuation_visibility_for_viewer" -p no:cacheprovider`

- [x] **T3 — Decorador `@viewer_restricted` con redirección segura anti-open-redirect**
  - **Criterios vinculados:** `CA-4.2`
  - **Archivos:** `accounts/decorators.py`
  - **Verificación:** Un usuario con `Profile.edit` equivalente a `'viewer'` (incluso con espacios) recibe mensaje de error y redirección segura sin ejecutar la mutación.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest organizations/tests.py -k "test_viewer_restricted_with_whitespace or test_viewer_no_puede_subir_fotos" -p no:cacheprovider`

- [x] **T4 — Inicio de sesión personalizado (`LoginView` y `LoginForm`) y cierre de sesión (`LogoutView`)**
  - **Criterios vinculados:** `CA-1.1`, `CA-1.2`, `CA-1.3`, `CA-1.4`, `CA-1.5`
  - **Archivos:** `accounts/views.py`, `accounts/forms.py`, `accounts/urls.py`, `templates/accounts/login.html`, `static/css/accounts/auth.css`
  - **Verificación:** Autentica credenciales válidas redirigiendo a `dashboard` (o `superadmin_dashboard` si `is_superuser`), rechaza cuentas inactivas y muestra idéntico `.auth-form-error` ante clave errónea o usuario inexistente.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/test_login.py superadmin_panel/tests.py -k "login" -p no:cacheprovider`

- [x] **T5 — Autorregistro de usuarios (`registro` y `RegistroForm`)**
  - **Criterios vinculados:** `CA-2.1`, `CA-2.2`
  - **Archivos:** `accounts/views.py`, `accounts/forms.py`, `accounts/urls.py`, `templates/accounts/registro.html`
  - **Verificación:** `POST /accounts/registro/` valida campos y contraseñas, registra eventos `usuario.registro.*` / `usuario.creado`, inicia sesión y redirige a `dashboard`.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/ -p no:cacheprovider`

- [x] **T6 — Solicitud de restablecimiento por `username`, throttling en sesión y enmascaramiento de correo**
  - **Criterios vinculados:** `CA-3.1`, `CA-3.2`, `CA-3.3`, `CA-3.5`
  - **Archivos:** `accounts/views.py`, `accounts/forms.py`, `accounts/urls.py`, `CashFlow/settings.py`, `templates/accounts/password_reset_form.html`, `templates/accounts/password_reset_sent.html`, `templates/accounts/password_reset_no_email.html`, `templates/accounts/email/password_reset_subject.txt`, `templates/accounts/email/password_reset_body.txt`
  - **Verificación:** `POST /accounts/password-reset/` aplica `_throttle_superado`, discrimina cuenta activa con correo (envía enlace y muestra email enmascarado), cuenta activa sin correo (`password_reset_no_email`) y cuenta inexistente/inactiva (error en formulario).
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/test_password_reset.py -k "not flujo_completo and not dos_veces and not manipulado" -p no:cacheprovider`

- [x] **T7 — Confirmación y finalización de cambio de contraseña con token firmado de un solo uso**
  - **Criterios vinculados:** `CA-3.4`
  - **Archivos:** `accounts/views.py`, `accounts/forms.py`, `accounts/urls.py`, `templates/accounts/password_reset_confirm.html`, `templates/accounts/password_reset_complete.html`
  - **Verificación:** El enlace firmado permite definir nueva contraseña válida, registra `usuario.password_reset.completado` e invalida tokens ya consumidos o manipulados.
  - **Comando de test:** `.\venv\Scripts\python.exe -m pytest accounts/test_password_reset.py -k "flujo_completo or dos_veces or manipulado" -p no:cacheprovider`

---

## Pendiente (solo documentación)

- [ ] **TD2 — Registrar brecha de tests automatizados directos para `registro`, `logout` y fallo SMTP en `solicitar_reset`**
  - **Criterios vinculados:** `CA-1.5`, `CA-2.1`, `CA-2.2`, `CA-3.1` (`RF-03`)
  - **Verificación documental:** Mantener documentado en `plan.md` (Sección 6 y Sección 8) que `CA-1.5`, `CA-2.1`, `CA-2.2` y el manejo de excepción SMTP en `_enviar_correo_reset` están implementados en `accounts/views.py` pero carecen hoy de casos de prueba dedicados en `accounts/`.
  - **Comando de verificación:** `.\venv\Scripts\python.exe -m pytest accounts/test_login.py accounts/test_password_reset.py -p no:cacheprovider`

---

## Mejoras Futuras (fuera de alcance — no ejecutar en migración SDD)

- Añadir pruebas unitarias/integración en `accounts/` para `registro`, `logout` y simulación de excepción SMTP en `solicitar_reset`, eliminando o aprovechando el archivo vacío `accounts/tests.py`.
- Evaluar reducir el nivel o frecuencia del evento `context_processor.permissions` en `accounts/context_processors.py` para disminuir ruido en `logs/app.log`.
- Si el sistema evoluciona a SSO federado con el Portal Paldaca, seguir el playbook documentado en `docs/PALDACA_SSO.md` actualizando previamente esta especificación.
