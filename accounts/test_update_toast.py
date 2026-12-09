"""Pruebas del sistema de toast de actualizaciones (feature 011)."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from accounts.models import SystemUpdateDismissal, SystemUpdateNotice


INITIAL_MSG = "Novedad: Implementadas mejoras de estabilidad en CashFlow :)"


@pytest.fixture
def usuario_regular(db):
    return User.objects.create_user(username='editor_toast', password='pw')


@pytest.fixture
def superusuario(db):
    return User.objects.create_superuser(username='admin_toast', email='a@t.com', password='pw')


@pytest.mark.django_db
def test_migracion_semilla_crea_mensaje_inicial_activo():
    aviso = SystemUpdateNotice.objects.get(is_active=True)
    assert aviso.message == INITIAL_MSG


@pytest.mark.django_db
def test_visitante_anonimo_no_ve_toast_en_login(client):
    html = client.get(reverse('login')).content.decode()
    assert 'id="systemUpdateToast"' not in html
    assert INITIAL_MSG not in html


@pytest.mark.django_db
def test_usuario_autenticado_ve_el_toast_inicial_tras_iniciar_sesion(client, usuario_regular):
    client.force_login(usuario_regular)
    html = client.get(reverse('dashboard')).content.decode()

    assert 'id="systemUpdateToast"' in html
    assert INITIAL_MSG in html


@pytest.mark.django_db
def test_superusuario_no_ve_toast_en_su_panel(client, superusuario):
    client.force_login(superusuario)
    html = client.get(reverse('superadmin_dashboard')).content.decode()

    assert 'id="systemUpdateToast"' not in html


@pytest.mark.django_db
def test_cerrar_toast_persiste_y_no_reaparece_en_nuevos_inicios_de_sesion(client, usuario_regular):
    aviso = SystemUpdateNotice.objects.get(is_active=True)
    client.force_login(usuario_regular)

    r = client.post(reverse('cerrar_actualizacion', args=[aviso.id]))
    assert r.status_code == 200
    assert r.json() == {'ok': True}
    assert SystemUpdateDismissal.objects.filter(user=usuario_regular, notice=aviso).exists()

    # Idempotencia ante doble clic / petición repetida.
    r2 = client.post(reverse('cerrar_actualizacion', args=[aviso.id]))
    assert r2.status_code == 200
    assert SystemUpdateDismissal.objects.filter(user=usuario_regular, notice=aviso).count() == 1

    # Cierra sesión e inicia de nuevo: el toast no vuelve a aparecer.
    client.logout()
    client.force_login(usuario_regular)
    html = client.get(reverse('dashboard')).content.decode()
    assert 'id="systemUpdateToast"' not in html
    assert INITIAL_MSG not in html


@pytest.mark.django_db
def test_cerrar_actualizacion_exige_post_y_autenticacion(client, usuario_regular):
    aviso = SystemUpdateNotice.objects.get(is_active=True)

    r_anon = client.post(reverse('cerrar_actualizacion', args=[aviso.id]))
    assert r_anon.status_code == 302

    client.force_login(usuario_regular)
    r_get = client.get(reverse('cerrar_actualizacion', args=[aviso.id]))
    assert r_get.status_code == 405


@pytest.mark.django_db
def test_editar_mensaje_actual_no_reabre_para_quien_ya_cerro(client, usuario_regular, superusuario):
    aviso = SystemUpdateNotice.objects.get(is_active=True)
    SystemUpdateDismissal.objects.create(user=usuario_regular, notice=aviso)

    otro_usuario = User.objects.create_user(username='otro_editor', password='pw')

    client.force_login(superusuario)
    r = client.post(reverse('superadmin_editar_actualizacion', args=[aviso.id]), {
        'message': 'Novedad: Mensaje corregido sin re-notificar',
    })
    assert r.status_code == 302

    # Quien ya lo cerró sigue sin verlo.
    client.force_login(usuario_regular)
    assert 'id="systemUpdateToast"' not in client.get(reverse('dashboard')).content.decode()

    # Quien no lo había cerrado ve el mensaje editado.
    client.force_login(otro_usuario)
    html_otro = client.get(reverse('dashboard')).content.decode()
    assert 'id="systemUpdateToast"' in html_otro
    assert 'Novedad: Mensaje corregido sin re-notificar' in html_otro


@pytest.mark.django_db
def test_publicar_nueva_actualizacion_vuelve_a_mostrar_toast_con_nuevo_mensaje(client, usuario_regular, superusuario):
    aviso_anterior = SystemUpdateNotice.objects.get(is_active=True)
    SystemUpdateDismissal.objects.create(user=usuario_regular, notice=aviso_anterior)

    client.force_login(superusuario)
    r = client.post(reverse('superadmin_publicar_actualizacion'), {
        'message': 'Novedad: Exportación mejorada en CashFlow',
    })
    assert r.status_code == 302

    aviso_anterior.refresh_from_db()
    assert aviso_anterior.is_active is False

    client.force_login(usuario_regular)
    html = client.get(reverse('dashboard')).content.decode()
    assert 'id="systemUpdateToast"' in html
    assert 'Novedad: Exportación mejorada en CashFlow' in html


@pytest.mark.django_db
def test_desactivar_aviso_oculta_el_toast_para_todos(client, usuario_regular, superusuario):
    aviso = SystemUpdateNotice.objects.get(is_active=True)

    client.force_login(superusuario)
    r = client.post(reverse('superadmin_desactivar_actualizacion', args=[aviso.id]))
    assert r.status_code == 302

    client.force_login(usuario_regular)
    assert 'id="systemUpdateToast"' not in client.get(reverse('dashboard')).content.decode()


@pytest.mark.django_db
def test_usuario_normal_no_puede_acceder_a_superadmin_actualizaciones(client, usuario_regular):
    client.force_login(usuario_regular)
    assert client.get(reverse('superadmin_actualizaciones')).status_code == 403
    assert client.post(reverse('superadmin_publicar_actualizacion'), {'message': 'Hack'}).status_code == 403
