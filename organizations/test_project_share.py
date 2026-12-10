import pytest
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import User
from django.core import signing
from django.core.exceptions import ImproperlyConfigured
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from CashFlow.db import get_database_config
from CashFlow.settings import DEV_INSECURE_SECRET_KEY, resolve_secret_key
from create_superuser import crear_superusuario_desde_entorno
from .models import (
    Account,
    Organization,
    OrganizationAccess,
    Project,
    ProjectShareLink,
    ProjectUserAccess,
    Transaction,
)
from .views import PROJECT_SHARE_SALT


def _setup_proyecto_con_usuario(username='editor_share', rol='Editor'):
    user = User.objects.create_user(username=username, password='pw')
    user.profile.edit = rol
    user.profile.save()
    org = Organization.objects.create(name=f'Org {username}')
    OrganizationAccess.objects.create(user=user, organization=org)
    account = Account.objects.create(organization=org, name='Caja USD', currency='USD')
    project = Project.objects.create(organization=org, name='Proyecto Alfa')
    ProjectUserAccess.objects.create(user=user, project=project)
    Transaction.objects.create(
        date=timezone.localdate(),
        organization=org,
        account=account,
        project=project,
        description='Ingreso Inicial Proyecto Alfa',
        amount_bs=0,
        amount_usd=0,
        real_dollars=250,
        daily_rate=50,
    )
    client = Client()
    client.force_login(user)
    session = client.session
    session['org_id'] = org.id
    session['org_name'] = org.name
    session.save()
    return user, org, project, client


@pytest.mark.django_db
def test_viewer_no_ve_boton_ni_modal_compartir_proyecto():
    _, _, project_editor, client_editor = _setup_proyecto_con_usuario('ed_ui', 'Editor')
    _, _, project_viewer, client_viewer = _setup_proyecto_con_usuario('vw_ui', 'Viewer')

    r_editor = client_editor.get(reverse('detalle_proyecto', args=[project_editor.id]))
    assert r_editor.status_code == 200
    html_editor = r_editor.content.decode('utf-8')
    assert 'Compartir Proyecto' in html_editor
    assert 'id="shareProjectModal"' in html_editor

    r_viewer = client_viewer.get(reverse('detalle_proyecto', args=[project_viewer.id]))
    assert r_viewer.status_code == 200
    html_viewer = r_viewer.content.decode('utf-8')
    assert 'Compartir Proyecto' not in html_viewer
    assert 'id="shareProjectModal"' not in html_viewer


@pytest.mark.django_db
def test_viewer_bloqueado_en_endpoints_compartir_listar_y_eliminar():
    editor, _, project, _ = _setup_proyecto_con_usuario('ed_owner', 'Editor')
    token = signing.dumps({'proj_id': project.id}, salt=PROJECT_SHARE_SALT)
    link = ProjectShareLink.objects.create(
        project=project,
        token=token,
        password_hash='pbkdf2_sha256$1$salt$hash',
        created_by=editor,
    )

    viewer = User.objects.create_user(username='vw_shared', password='pw')
    viewer.profile.edit = 'Viewer'
    viewer.profile.save()
    OrganizationAccess.objects.create(user=viewer, organization=project.organization)
    ProjectUserAccess.objects.create(user=viewer, project=project)
    client_viewer = Client()
    client_viewer.force_login(viewer)
    session = client_viewer.session
    session['org_id'] = project.organization_id
    session['org_name'] = project.organization.name
    session.save()

    r_create = client_viewer.post(
        reverse('compartir_proyecto', args=[project.id]),
        {'password': 'ClaveViewer'},
    )
    assert r_create.status_code == 302
    assert ProjectShareLink.objects.count() == 1

    r_list = client_viewer.get(reverse('listar_enlaces_compartidos'))
    assert r_list.status_code == 302

    r_delete = client_viewer.post(reverse('eliminar_enlace_compartido', args=[link.id]))
    assert r_delete.status_code == 302
    assert ProjectShareLink.objects.filter(id=link.id).exists()


@pytest.mark.django_db
def test_editor_genera_y_lista_enlaces_sin_contrasena_maestra():
    _, _, project, client = _setup_proyecto_con_usuario('ed_links', 'Editor')

    # Listar no requiere contraseña previa.
    r_list_empty = client.get(reverse('listar_enlaces_compartidos'))
    assert r_list_empty.status_code == 200
    assert r_list_empty.json() == {'ok': True, 'links': []}

    # Generar exige contraseña no vacía.
    r_empty_pw = client.post(reverse('compartir_proyecto', args=[project.id]), {'password': '   '})
    assert r_empty_pw.status_code == 400
    assert r_empty_pw.json()['ok'] is False

    # Generar dos enlaces con contraseñas distintas.
    r_one = client.post(reverse('compartir_proyecto', args=[project.id]), {'password': 'ClaveUno2026'})
    assert r_one.status_code == 200
    assert r_one.json()['ok'] is True

    link_one = ProjectShareLink.objects.get(id=r_one.json()['link']['id'])
    assert link_one.password_hash != 'ClaveUno2026'
    assert check_password('ClaveUno2026', link_one.password_hash)

    r_list = client.get(reverse('listar_enlaces_compartidos'))
    assert r_list.status_code == 200
    assert len(r_list.json()['links']) == 1


@pytest.mark.django_db
def test_proyecto_publico_exige_contrasena_y_desbloquea_en_sesion():
    _, _, project, client_editor = _setup_proyecto_con_usuario('ed_pub', 'Editor')
    r_create = client_editor.post(
        reverse('compartir_proyecto', args=[project.id]),
        {'password': 'SecretoCliente!'},
    )
    link = ProjectShareLink.objects.get(id=r_create.json()['link']['id'])
    public_url = reverse('proyecto_publico', args=[link.token])

    visitante = Client()

    # Primer acceso sin desbloqueo muestra pantalla de contraseña y oculta datos.
    r_gate = visitante.get(public_url)
    assert r_gate.status_code == 200
    gate_html = r_gate.content.decode('utf-8')
    assert 'Acceso a Proyecto Compartido' in gate_html
    assert 'Ingreso Inicial Proyecto Alfa' not in gate_html

    # Contraseña incorrecta devuelve 403 y no muestra el proyecto.
    r_bad = visitante.post(public_url, {'password': 'incorrecta'})
    assert r_bad.status_code == 403
    bad_html = r_bad.content.decode('utf-8')
    assert 'Contraseña incorrecta.' in bad_html
    assert 'Ingreso Inicial Proyecto Alfa' not in bad_html

    # Contraseña correcta desbloquea en sesión y redirige a la vista del proyecto.
    r_ok = visitante.post(public_url, {'password': 'SecretoCliente!'})
    assert r_ok.status_code == 302
    assert r_ok.url == public_url

    r_unlocked = visitante.get(public_url)
    assert r_unlocked.status_code == 200
    unlocked_html = r_unlocked.content.decode('utf-8')
    assert 'Proyecto Alfa' in unlocked_html
    assert 'Ingreso Inicial Proyecto Alfa' in unlocked_html


@pytest.mark.django_db
def test_editor_revoca_enlace_y_visitante_recibe_404():
    _, _, project, client_editor = _setup_proyecto_con_usuario('ed_revoke', 'Editor')
    r_create = client_editor.post(
        reverse('compartir_proyecto', args=[project.id]),
        {'password': 'ClaveTemporal'},
    )
    link = ProjectShareLink.objects.get(id=r_create.json()['link']['id'])
    public_url = reverse('proyecto_publico', args=[link.token])

    r_del = client_editor.post(reverse('eliminar_enlace_compartido', args=[link.id]))
    assert r_del.status_code == 200
    assert r_del.json() == {'ok': True}
    assert not ProjectShareLink.objects.filter(id=link.id).exists()

    visitante = Client()
    assert visitante.get(public_url).status_code == 404


@pytest.mark.django_db
def test_proyecto_publico_enlace_sin_password_hash_o_firma_alterada_da_404():
    editor, _, project, _ = _setup_proyecto_con_usuario('ed_legacy', 'Editor')
    token = signing.dumps({'proj_id': project.id}, salt=PROJECT_SHARE_SALT)
    ProjectShareLink.objects.create(project=project, token=token, password_hash='', created_by=editor)

    visitante = Client()
    assert visitante.get(reverse('proyecto_publico', args=[token])).status_code == 404
    assert visitante.get(reverse('proyecto_publico', args=[token + 'manipulado'])).status_code == 404


def test_secret_key_produccion_rechaza_vacia_o_insegura():
    with pytest.raises(ImproperlyConfigured):
        resolve_secret_key({}, is_development=False)

    with pytest.raises(ImproperlyConfigured):
        resolve_secret_key({'SECRET_KEY': 'django-insecure-abc'}, is_development=False)

    assert resolve_secret_key({'SECRET_KEY': 'clave-prod-segura'}, is_development=False) == 'clave-prod-segura'
    assert resolve_secret_key({}, is_development=True) == DEV_INSECURE_SECRET_KEY


def test_db_config_sin_credenciales_hardcodeadas():
    config = get_database_config({'DJANGO_USE_SQLITE': '0'})['default']
    assert config['ENGINE'] == 'django.db.backends.mysql'
    assert config['USER'] == ''
    assert config['PASSWORD'] == ''


@pytest.mark.django_db
def test_create_superuser_lee_entorno_y_rechaza_faltantes():
    with pytest.raises(RuntimeError):
        crear_superusuario_desde_entorno({})

    env = {
        'DJANGO_SUPERUSER_USERNAME': 'admin_env',
        'DJANGO_SUPERUSER_EMAIL': 'admin_env@example.com',
        'DJANGO_SUPERUSER_PASSWORD': 'SuperSecretPassword!2026',
    }
    assert crear_superusuario_desde_entorno(env) is True
    created = User.objects.get(username='admin_env')
    assert created.is_superuser is True
    assert created.check_password('SuperSecretPassword!2026')
    assert crear_superusuario_desde_entorno(env) is False
