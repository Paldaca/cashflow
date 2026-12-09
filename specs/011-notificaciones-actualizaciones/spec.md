# Especificación: Toast de Notificación de Actualizaciones del Sistema (`011-notificaciones-actualizaciones`)

> **Estado:** Propuesta de diseño SDD pendiente de aprobación antes de implementar código.

## 1. Resumen y Problema que Resuelve
Cuando se despliegan mejoras, correcciones o nuevas funcionalidades en CashFlow, los usuarios finales no cuentan hoy con un mecanismo visible dentro de la aplicación que les informe brevemente de las novedades tras iniciar sesión.

Esta funcionalidad incorpora un sistema de notificaciones tipo **toast** en el tope de la pantalla para usuarios autenticados que anuncia la actualización vigente del sistema, permanece visible hasta que el usuario lo cierra explícitamente (`×`), no vuelve a mostrarse una vez cerrado hasta que se publique una nueva actualización con un mensaje diferente, y permite al administrador editar el texto o publicar nuevas actualizaciones sin tocar código ni redesplegar.

El primer mensaje inicial pre-cargado al desplegar esta feature será:
`"Novedad: Implementadas mejoras de estabilidad en CashFlow :)"`

---

## 2. Usuarios y Actores
- **Usuario autenticado (`Editor` / `Viewer`):** Visualiza el toast de actualización en el tope de la pantalla tras iniciar sesión si aún no ha cerrado la actualización activa; al cerrarlo (`×`), deja de verlo de forma persistente hasta que exista una actualización nueva.
- **Superadministrador (`is_superuser`):** Crea nuevas actualizaciones o edita el mensaje vigente desde el panel de administración, controlando qué mensaje está activo.
- **Visitante anónimo (login, registro, reset de contraseña o enlace público compartido):** No visualiza toasts de actualización del sistema.

---

## 3. Objetivos y No-Objetivos

### Objetivos
- Mostrar un toast flotante no intrusivo en la parte superior central de la pantalla cuando exista una actualización activa no descartada por el usuario actual.
- Garantizar la persistencia por usuario en base de datos: una vez cerrado (`×`) por el usuario, no reaparece al recargar, cambiar de navegador, cerrar sesión y volver a iniciar sesión, hasta que se publique una nueva actualización.
- Permitir al administrador editar el mensaje vigente (sin re-notificar por simples correcciones de texto si no se desea, o publicando una nueva actualización para volver a notificar a todos los usuarios).
- Incluir como estado inicial en migración de datos el primer aviso activo: `"Novedad: Implementadas mejoras de estabilidad en CashFlow :)"`.
- Funcionar coherentemente tanto en modo autónomo como embebido dentro del Portal Paldaca (`paldaca_embedded`).

### No-Objetivos
- Historial completo o bandeja de notificaciones por evento de negocio (ej. notificaciones de transacciones o menciones).
- Envío de correos electrónicos o notificaciones push del navegador.
- Segmentación por organización individual (las actualizaciones del sistema son globales de la plataforma CashFlow).

---

## 4. Historias de Usuario y Criterios de Aceptación

### HU-1: Visualización del toast de actualización tras iniciar sesión
Como usuario autenticado de CashFlow, quiero ver un aviso breve en el tope de la pantalla cuando haya una novedad reciente del sistema para enterarme de las mejoras sin interrumpir mi flujo de trabajo.

- **CA-1.1 (Toast visible para usuario autenticado sin descarte previo):**
  - **Given** una actualización del sistema activa y un usuario regular autenticado que aún no la ha cerrado,
  - **When** inicia sesión y carga cualquier vista autenticada del sistema (selector de organizaciones o vistas internas de organización),
  - **Then** se muestra un único toast en la parte superior de la pantalla con el mensaje de la actualización activa y un botón de cierre (`×`).
- **CA-1.2 (No visible para visitantes anónimos ni vistas sin sesión):**
  - **Given** un visitante no autenticado (ej. en `/accounts/login/`, `/accounts/password-reset/` o `/proyectos/compartido/<token>/`),
  - **When** carga la página,
  - **Then** no se consulta ni se renderiza ningún toast de actualización del sistema.

### HU-2: Cierre persistente por usuario hasta la próxima actualización
Como usuario, quiero poder cerrar el toast de actualización y que no vuelva a aparecerme hasta que se lance una nueva actualización con un mensaje nuevo.

- **CA-2.1 (Persistencia del cierre en base de datos):**
  - **Given** un usuario autenticado visualizando el toast de la actualización `A`,
  - **When** hace clic en el botón cerrar (`×`),
  - **Then** el toast desaparece visualmente con animación suave, el navegador envía una petición `POST` autenticada con token CSRF para registrar el descarte `(usuario, actualización A)` en base de datos, y en recargas posteriores o nuevos inicios de sesión (incluso en otro navegador/dispositivo) el toast de `A` **no** vuelve a mostrarse.
- **CA-2.2 (Reaparición únicamente ante una nueva actualización):**
  - **Given** un usuario que ya cerró la actualización `A`,
  - **When** el administrador publica una nueva actualización `B` (con un mensaje diferente y marcada como activa),
  - **Then** al iniciar sesión o navegar autenticado, el usuario vuelve a ver el toast en el tope de la pantalla mostrando el mensaje de `B` una única vez hasta que lo cierre.

### HU-3: Gestión y edición del mensaje por el administrador
Como administrador del sistema, quiero poder editar el mensaje del toast y publicar nuevas actualizaciones sin modificar código.

- **CA-3.1 (Edición de mensaje y publicación de nueva actualización):**
  - **Given** un superadministrador autenticado en la sección de gestión de actualizaciones,
  - **When** edita el texto del aviso activo existente, o crea/publica una nueva actualización (desactivando la anterior),
  - **Then** la actualización activa refleja el nuevo texto de inmediato para quienes aún no la cierran (en edición) o se muestra nuevamente a todos los usuarios (al publicar una nueva actualización).
- **CA-3.2 (Mensaje inicial pre-cargado):**
  - **Given** la aplicación recién migrada,
  - **When** se ejecutan las migraciones de base de datos,
  - **Then** existe una actualización activa inicial con el texto exacto `"Novedad: Implementadas mejoras de estabilidad en CashFlow :)"`.

---

## 5. Requisitos Funcionales y No Funcionales

### Requisitos Funcionales
- **RF-01:** Solo debe haber una actualización activa mostrada por defecto (la más reciente con `is_active=True`).
- **RF-02:** El cierre del toast debe protegerse contra CSRF (`X-CSRFToken`) y devolver respuesta JSON estándar `{"ok": true}` (`status=200`).
- **RF-03:** La interfaz de usuario del toast debe respetar las variables CSS de tema claro y oscuro (`[data-theme="dark"]`) y ubicarse con `z-index` por encima de navbar y sidebar (`z-index: 2500`), sin desplazar bruscamente el layout de la página ni quedar oculta en modo embebido (`paldaca_embedded`).

### Requisitos No Funcionales
- **RNF-01 (Bajo impacto en consultas por request):** El context processor no debe consultar la base de datos si el usuario es anónimo; para usuarios autenticados debe resolver la existencia de aviso pendiente en una sola consulta indexada ligera.
- **RNF-02 (Idempotencia del cierre):** Múltiples clics o envíos `POST` repetidos para descartar la misma actualización deben ser idempotentes (`get_or_create`), sin errores ni duplicados (`unique_together`).

---

## 6. Casos Límite
- **Usuario hace clic en `×` y navega inmediatamente antes de que termine el fetch:** Usar `fetch(..., { keepalive: true })` para que el navegador complete la petición `POST` de descarte incluso si el usuario cambia de ruta justo después de cerrar el toast.
- **Mismo texto al publicar una actualización o edición con texto vacío:** Validar en el formulario administrativo que el mensaje no esté vacío tras `.strip()`; al publicar una nueva actualización es un nuevo registro con nuevo `id` para reiniciar el estado de visto por usuario.
- **Desactivación total de avisos:** Si el administrador desactiva la actualización vigente sin crear otra, ningún usuario ve toasts hasta que se active o cree uno nuevo.

---

## 7. Preguntas Abiertas (`[NEEDS CLARIFICATION]`)
- Ninguna (confirmado por el usuario el 2026-12-09: la gestión del mensaje se realiza desde `/superadmin/actualizaciones/`, el toast se muestra únicamente a usuarios regulares excluyendo superadministradores y permanece visible entre pantallas hasta que pulsen cerrar `×`).
