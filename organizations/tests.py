from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.test import Client, TestCase
from django.urls import reverse

from .amounts import opening_balance_transaction_amounts
from .models import Organization, OrganizationAccess, Project, Transaction, Account, Category, ProjectOrganizationAccess, ProjectUserAccess, CostCenter

class TransactionAccessTest(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username='user_a', password='password')
        self.org_a = Organization.objects.create(name='Org A')
        OrganizationAccess.objects.create(user=self.user_a, organization=self.org_a)
        
        self.org_b = Organization.objects.create(name='Org B')
        
        self.project_p = Project.objects.create(name='Project P', organization=self.org_b)
        
        # Share project P with Org A
        ProjectOrganizationAccess.objects.create(project=self.project_p, organization=self.org_a)
        # Give User A access to project P
        ProjectUserAccess.objects.create(user=self.user_a, project=self.project_p)
        
        self.account_b = Account.objects.create(
            organization=self.org_b,
            currency=Account.CURRENCY_BS,
            name='Account B',
        )
        self.category_b = Category.objects.create(organization=self.org_b, name='Category B')
        
        self.transaction = Transaction.objects.create(
            date=date.today(),
            organization=self.org_b,
            account=self.account_b,
            description='Test Trans',
            amount_bs=100,
            amount_usd=10,
            daily_rate=10,
            project=self.project_p,
            status='completado'
        )
        self.transaction.categories.add(self.category_b)
        
        self.client = Client()
        self.client.login(username='user_a', password='password')
        
        # Set org_id in session
        session = self.client.session
        session['org_id'] = self.org_a.id
        session.save()

    def test_valuation_visibility_in_project_detail(self):
        """
        Verify that valuations are rendered in the project detail view.
        """
        from .models import Valuation
        valuation = Valuation.objects.create(
            project=self.project_p,
            name="Valuacion de Prueba",
            amount_usd=1000,
            amount_bs=36000,
            daily_rate=36
        )
        
        url = reverse('detalle_proyecto', kwargs={'proj_id': self.project_p.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Valuacion de Prueba")

    def test_valuation_visibility_for_viewer(self):
        """
        Verify that valuations are rendered in the project detail view for viewers.
        """
        from .models import Valuation
        # Change user role to Viewer in their Profile
        profile = self.user_a.profile
        profile.edit = 'Viewer'
        profile.save()
        
        valuation = Valuation.objects.create(
            project=self.project_p,
            name="Valuacion Viewer",
            amount_usd=500,
            amount_bs=18000,
            daily_rate=36
        )
        
        url = reverse('detalle_proyecto', kwargs={'proj_id': self.project_p.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Valuacion Viewer")
        # Ensure buttons are hidden for viewers
        self.assertNotContains(response, "Añadir Valuación")
        self.assertNotContains(response, "Nueva Transacción")
        # But toggle should be visible
        self.assertContains(response, "Gestionar Valuaciones")

    def test_viewer_restricted_with_whitespace(self):
        """
        Verify that viewer_restricted blocks users even if there's trailing whitespace in the role field.
        """
        profile = self.user_a.profile
        profile.edit = 'Viewer ' # Trailing space
        profile.save()
        
        self.client.login(username='user_a', password='password')
        
        # Try to create a category (restricted action)
        url = reverse('crear_categoria')
        data = {'name': 'Restricted Category', 'color': '#ff0000'}
        response = self.client.post(url, data)
        
        # Should be redirected (to dashboard by default if no referer)
        self.assertEqual(response.status_code, 302)
        
        # Check for error message
        messages = list(get_messages(response.wsgi_request))
        self.assertTrue(any("Su cuenta es de solo lectura" in str(m) for m in messages))

    def test_edit_shared_project_transaction_success(self):
        """
        Verify that editing a transaction from another organization
        works if it belongs to a shared project the user has access to.
        """
        url = reverse('editar_transaccion', kwargs={'trans_id': self.transaction.id})
        data = {
            'date': self.transaction.date,
            'organization': self.org_b.id,
            'account': self.account_b.id,
            'description': 'Updated Trans',
            'amount_bs': 200, # Revenue (positive)
            'amount_usd': 20,
            'daily_rate': 10,
            'project': self.project_p.id,
            'categories': [self.category_b.id],
            'status': 'completado',
            'bank_fee_bs': 0,
            'bank_fee_usd': 0,
            'bank_fee_real_usd': 0,
        }
        response = self.client.post(url, data, follow=True)
        self.assertEqual(response.status_code, 200)
        
        # Verify transaction was updated
        self.transaction.refresh_from_db()
        self.assertEqual(float(self.transaction.amount_bs), 200.0)
        self.assertEqual(self.transaction.description, 'Updated Trans')

    def test_detail_shared_project_transaction_success(self):
        """
        Verify that viewing details of a transaction from another organization
        works if it belongs to a shared project the user has access to.
        """
        url = reverse('detalle_transaccion', kwargs={'trans_id': self.transaction.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.transaction.description)

    def test_delete_shared_project_transaction_success(self):
        """
        Verify that deleting a transaction from another organization
        works if it belongs to a shared project the user has access to.
        """
        url = reverse('eliminar_transaccion', kwargs={'trans_id': self.transaction.id})
        # Use POST for delete
        response = self.client.post(url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Transaction.objects.filter(id=self.transaction.id).exists())


def test_saldo_inicial_cuenta_bs_calcula_usd():
    amount_bs, amount_usd = opening_balance_transaction_amounts(
        Decimal('36500'), Account.CURRENCY_BS, Decimal('36.5')
    )
    assert amount_bs == Decimal('36500')
    assert amount_usd == Decimal('1000.00')


def test_saldo_inicial_cuenta_usd_calcula_bs():
    amount_bs, amount_usd = opening_balance_transaction_amounts(
        Decimal('100'), Account.CURRENCY_USD, Decimal('36.5')
    )
    assert amount_usd == Decimal('100')
    assert amount_bs == Decimal('3650.00')


@pytest.mark.django_db
def test_crear_cuenta_bs_registra_equivalente_usd(client):
    user = User.objects.create_user(username='cuenta_bs', password='password')
    org = Organization.objects.create(name='Org BS')
    OrganizationAccess.objects.create(user=user, organization=org)

    client.force_login(user)
    session = client.session
    session['org_id'] = org.id
    session.save()

    response = client.post(reverse('crear_cuenta'), {
        'currency': Account.CURRENCY_BS,
        'name': 'Cuenta de Prueba BS',
        'initial_balance': '36500.00',
        'daily_rate': '36.5000',
    }, follow=True)

    assert response.status_code == 200
    tx = Transaction.objects.get(organization=org)
    assert float(tx.amount_bs) == 36500.0
    assert float(tx.amount_usd) == 1000.0
    assert float(tx.daily_rate) == 36.5


@pytest.mark.django_db
def test_get_report_data_aplica_filtros(client):
    from django.test import RequestFactory
    from organizations.views import _get_report_data
    from organizations.models import Category, Transaction, Account, CostCenter
    from datetime import date
    
    user = User.objects.create_user(username='report_user', password='password')
    org = Organization.objects.create(name='Org Report')
    OrganizationAccess.objects.create(user=user, organization=org)
    
    acc = Account.objects.create(
        organization=org,
        currency=Account.CURRENCY_BS,
        name='Cuenta Test',
    )
    
    cat1 = Category.objects.create(organization=org, name='Cat A', color='#111111')
    cat2 = Category.objects.create(organization=org, name='Cat B', color='#222222')

    cc1 = CostCenter.objects.create(organization=org, code='CC01', name='Cost Center One')
    cc2 = CostCenter.objects.create(organization=org, code='CC02', name='Cost Center Two')
    
    t1 = Transaction.objects.create(
        organization=org,
        account=acc,
        date=date(2026, 6, 1),
        description='Gastos de Oficina A',
        amount_usd=100.00,
        amount_bs=3600.00,
        daily_rate=36.00,
        cost_center=cc1,
    )
    t1.categories.add(cat1)
    t2 = Transaction.objects.create(
        organization=org,
        account=acc,
        date=date(2026, 6, 15),
        description='Gastos de Oficina B',
        amount_usd=200.00,
        amount_bs=7200.00,
        daily_rate=36.00,
        cost_center=cc2,
    )
    t2.categories.add(cat2)
    
    factory = RequestFactory()
    
    # 1. Sin filtros
    request = factory.get('/transacciones/exportar-pdf/', {'report_type': 'bcv'})
    request.user = user
    request.session = {'org_id': org.id}
    _, transactions, _, _, _ = _get_report_data(request)
    assert transactions.count() == 2
    
    # 2. Filtrar por categoría Cat A
    request = factory.get('/transacciones/exportar-pdf/', {'report_type': 'bcv', 'category': cat1.id})
    request.user = user
    request.session = {'org_id': org.id}
    _, transactions, _, _, label = _get_report_data(request)
    assert transactions.count() == 1
    assert transactions[0].id == t1.id
    assert "Cat A" in label

    # 3. Filtrar por búsqueda
    request = factory.get('/transacciones/exportar-pdf/', {'report_type': 'bcv', 'search': 'Oficina B'})
    request.user = user
    request.session = {'org_id': org.id}
    _, transactions, _, _, _ = _get_report_data(request)
    assert transactions.count() == 1
    assert transactions[0].id == t2.id

    # 4. Filtrar por rango de fechas
    request = factory.get('/transacciones/exportar-pdf/', {
        'report_type': 'bcv',
        'date_from': '2026-06-01',
        'date_to': '2026-06-10'
    })
    request.user = user
    request.session = {'org_id': org.id}
    _, transactions, _, _, _ = _get_report_data(request)
    assert transactions.count() == 1
    assert transactions[0].id == t1.id

    # 5. Filtrar por centro de costo
    request = factory.get('/transacciones/exportar-pdf/', {
        'report_type': 'bcv',
        'cost_center': cc1.id
    })
    request.user = user
    request.session = {'org_id': org.id}
    _, transactions, _, _, label = _get_report_data(request)
    assert transactions.count() == 1
    assert transactions[0].id == t1.id
    assert "Centro de Costo: CC01 - Cost Center One" in label

    # 6. Filtrar por búsqueda de código de centro de costo
    request = factory.get('/transacciones/exportar-pdf/', {
        'report_type': 'bcv',
        'search': 'CC02'
    })
    request.user = user
    request.session = {'org_id': org.id}
    _, transactions, _, _, _ = _get_report_data(request)
    assert transactions.count() == 1
    assert transactions[0].id == t2.id


@pytest.mark.django_db
def test_transaction_form_cost_center():
    from organizations.forms import TransactionForm
    from organizations.models import CostCenter, Organization
    org = Organization.objects.create(name='Org Form Test')
    org2 = Organization.objects.create(name='Other Org')
    cc = CostCenter.objects.create(organization=org, code='CC01', name='CC 01')
    cc_other = CostCenter.objects.create(organization=org2, code='CC02', name='CC 02')
    
    # Check form queryset filtering
    form = TransactionForm(organization=org)
    assert cc in form.fields['cost_center'].queryset
    assert cc_other not in form.fields['cost_center'].queryset




# --- Cuentas y transacciones en euros ---


def _eur_account(org, name='Cuenta EUR'):
    return Account.objects.create(
        organization=org,
        currency=Account.CURRENCY_EUR,
        name=name,
    )


@pytest.mark.django_db
def test_saldo_inicial_cuenta_eur_solo_mueve_euros():
    """El saldo inicial de una cuenta en euros va a amount_eur, sin tocar el
    resto de las columnas ni convertir por la tasa BCV."""
    from organizations.amounts import create_initial_balance_transaction

    org = Organization.objects.create(name='Org EUR')
    account = _eur_account(org)

    tx = create_initial_balance_transaction(
        organization=org, account=account, balance=Decimal('250.00'), daily_rate=Decimal('40'),
    )

    assert tx.amount_eur == Decimal('250.00')
    assert tx.amount_bs == 0
    assert tx.amount_usd == 0
    assert tx.real_dollars == 0


@pytest.mark.django_db
def test_transaction_form_rechaza_bolivares_en_cuenta_eur():
    from organizations.forms import TransactionForm

    org = Organization.objects.create(name='Org EUR Form')
    account = _eur_account(org)

    form = TransactionForm(data={
        'date': date.today(), 'organization': org.id, 'account': account.id,
        'description': 'Gasto', 'status': 'completado',
        'amount_bs': 100, 'amount_usd': 0, 'daily_rate': 40,
        'bank_fee_bs': 0, 'bank_fee_usd': 0, 'bank_fee_real_usd': 0,
        'amount_eur': 0, 'bank_fee_eur': 0,
    }, organization=org)

    assert not form.is_valid()
    assert 'euros' in ' '.join(form.errors['__all__']).lower()


@pytest.mark.django_db
def test_transaction_form_rechaza_euros_en_cuenta_bs():
    from organizations.forms import TransactionForm

    org = Organization.objects.create(name='Org BS Form')
    account = Account.objects.create(
        organization=org, currency=Account.CURRENCY_BS, name='Cuenta Bs',
    )

    form = TransactionForm(data={
        'date': date.today(), 'organization': org.id, 'account': account.id,
        'description': 'Gasto', 'status': 'completado',
        'amount_bs': 100, 'amount_usd': 0, 'daily_rate': 40,
        'bank_fee_bs': 0, 'bank_fee_usd': 0, 'bank_fee_real_usd': 0,
        'amount_eur': 50, 'bank_fee_eur': 0,
    }, organization=org)

    assert not form.is_valid()
    assert "'Euros'" in ' '.join(form.errors['__all__'])


@pytest.mark.django_db
def test_transaction_form_acepta_euros_en_cuenta_eur():
    from organizations.forms import TransactionForm

    org = Organization.objects.create(name='Org EUR OK')
    account = _eur_account(org)

    form = TransactionForm(data={
        'date': date.today(), 'organization': org.id, 'account': account.id,
        'description': 'Gasto en euros', 'status': 'completado',
        'amount_bs': 0, 'amount_usd': 0, 'daily_rate': 40,
        'bank_fee_bs': 0, 'bank_fee_usd': 0, 'bank_fee_real_usd': 0,
        'amount_eur': -75, 'bank_fee_eur': 2,
    }, organization=org)

    assert form.is_valid(), form.errors
    tx = form.save()
    assert tx.amount_eur == Decimal('-75')
    assert tx.bank_fee_eur == Decimal('2')
    # Las demás pistas de moneda quedan en cero
    assert tx.amount_bs == 0 and tx.amount_usd == 0 and tx.real_dollars == 0


@pytest.mark.django_db
def test_balances_por_moneda_en_organizacion_mixta():
    """Los saldos de cada moneda se agregan por separado, sin mezclarse."""
    from organizations.views import balance_aggregates, currency_totals, organization_currencies

    org = Organization.objects.create(name='Org Mixta')
    acc_bs = Account.objects.create(
        organization=org, currency=Account.CURRENCY_BS, name='Bs',
    )
    acc_usd = Account.objects.create(
        organization=org, currency=Account.CURRENCY_USD, name='Usd',
    )
    acc_eur = _eur_account(org, name='Eur')

    common = dict(organization=org, date=date.today(), daily_rate=40, status='completado')
    Transaction.objects.create(account=acc_bs, description='bs', amount_bs=400, amount_usd=10, **common)
    Transaction.objects.create(account=acc_usd, description='usd', amount_bs=0, amount_usd=0, real_dollars=30, **common)
    Transaction.objects.create(account=acc_eur, description='eur', amount_bs=0, amount_usd=0, amount_eur=20, **common)
    Transaction.objects.create(account=acc_eur, description='eur gasto', amount_bs=0, amount_usd=0, amount_eur=-5, **common)

    qs = Transaction.objects.filter(organization=org)
    balances = qs.aggregate(**balance_aggregates())
    assert balances['balance_bs'] == 400
    assert balances['balance_usd'] == 10
    assert balances['balance_real_usd'] == 30
    assert balances['balance_eur'] == 15

    totals = currency_totals(qs)
    assert totals['income_eur'] == 20
    assert totals['expense_eur'] == 5

    assert organization_currencies(org.id) == {'BS', 'USD', 'EUR'}


# --- Higiene de plantillas ---


def test_no_hay_comentarios_django_multilinea():
    """Django solo reconoce {# ... #} dentro de una misma línea.

    Si un comentario abarca varias líneas, el lexer no lo detecta y el texto se
    renderiza tal cual en la página. Este test evita que vuelva a colarse.
    """
    import glob
    from pathlib import Path

    base = Path(__file__).resolve().parent.parent / 'templates'
    ofensores = []
    for ruta in glob.glob(str(base / '**' / '*.html'), recursive=True):
        for numero, linea in enumerate(Path(ruta).read_text(encoding='utf-8').splitlines(), 1):
            if '{#' in linea and '#}' not in linea:
                ofensores.append(f'{Path(ruta).relative_to(base)}:{numero}')

    assert not ofensores, (
        'Comentarios {# #} multilínea: Django los renderiza como texto visible. '
        'Deben caber en una sola línea. Encontrados en: ' + ', '.join(ofensores)
    )


# --- Fotos adjuntas de transacciones ---


def _imagen_subida(nombre='foto.jpg', size=(60, 40), fmt='JPEG', color='red'):
    """Archivo de imagen válido en memoria, listo para subir."""
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    buf = io.BytesIO()
    Image.new('RGB', size, color).save(buf, fmt)
    tipos = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp'}
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type=tipos[fmt])


def _org_con_cuenta(client, sufijo, media_root):
    """Usuario editor con organización activa y una cuenta en Bs."""
    user = User.objects.create_user(username=f'fotos_{sufijo}', password='password')
    org = Organization.objects.create(name=f'Org Fotos {sufijo}')
    OrganizationAccess.objects.create(user=user, organization=org)
    cuenta = Account.objects.create(
        organization=org, currency=Account.CURRENCY_BS, name='Cuenta Fotos'
    )
    client.force_login(user)
    session = client.session
    session['org_id'] = org.id
    session.save()
    return user, org, cuenta


def _datos_transaccion(org, cuenta, **extra):
    datos = {
        'date': '2026-01-15',
        'organization': org.id,
        'account': cuenta.id,
        'description': 'Compra con comprobante',
        'status': 'completado',
        'amount_bs': '100.00',
        'amount_usd': '0',
        'daily_rate': '36.5000',
        'bank_fee_bs': '0',
        'bank_fee_usd': '0',
        'bank_fee_real_usd': '0',
    }
    datos.update(extra)
    return datos


def _crear_transaccion_con_fotos(client, org, cuenta, n_fotos):
    from .models import TransactionPhoto

    client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(
            org, cuenta,
            photos=[_imagen_subida(f'f{i}.jpg') for i in range(n_fotos)],
        ),
        follow=True,
    )
    tx = Transaction.objects.get(organization=org)
    assert tx.photos.count() == n_fotos, TransactionPhoto.objects.count()
    return tx


@pytest.mark.django_db
def test_subir_fotos_crea_registros_y_archivos(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'crear', tmp_path)

    tx = _crear_transaccion_con_fotos(client, org, cuenta, 2)

    import os
    for foto in tx.photos.all():
        assert foto.size_bytes > 0
        assert foto.width > 0 and foto.height > 0
        assert os.path.exists(os.path.join(str(tmp_path), foto.image.name))


@pytest.mark.django_db
def test_toda_foto_guardada_pesa_menos_del_objetivo(client, tmp_path, settings):
    """El requisito central: nada superior al objetivo llega al almacenamiento."""
    import random

    from PIL import Image

    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'peso', tmp_path)

    # Ruido puro a alta resolución: el peor caso posible para JPEG.
    rnd = random.Random(0)
    grande = Image.new('RGB', (1800, 1400))
    grande.putdata([
        (rnd.randrange(256), rnd.randrange(256), rnd.randrange(256))
        for _ in range(1800 * 1400)
    ])
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    buf = io.BytesIO()
    grande.save(buf, 'JPEG', quality=95)
    pesada = SimpleUploadedFile('pesada.jpg', buf.getvalue(), content_type='image/jpeg')
    assert pesada.size > settings.TRANSACTION_PHOTO_TARGET_BYTES

    client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(org, cuenta, photos=[pesada]),
        follow=True,
    )

    foto = Transaction.objects.get(organization=org).photos.get()
    assert foto.size_bytes <= settings.TRANSACTION_PHOTO_TARGET_BYTES
    assert foto.image.size <= settings.TRANSACTION_PHOTO_TARGET_BYTES


@pytest.mark.django_db
def test_rechaza_la_foto_que_supera_el_tope(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    settings.TRANSACTION_PHOTOS_MAX = 3
    _, org, cuenta = _org_con_cuenta(client, 'tope', tmp_path)

    tx = _crear_transaccion_con_fotos(client, org, cuenta, 3)

    response = client.post(
        reverse('editar_transaccion', args=[tx.id]),
        _datos_transaccion(org, cuenta, description='Editada', photos=[_imagen_subida('extra.jpg')]),
        follow=True,
    )
    assert response.status_code == 200
    tx.refresh_from_db()
    assert tx.photos.count() == 3
    # La transacción tampoco debe haberse modificado.
    assert tx.description == 'Compra con comprobante'


@pytest.mark.django_db
def test_el_tope_considera_las_eliminaciones(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    settings.TRANSACTION_PHOTOS_MAX = 3
    _, org, cuenta = _org_con_cuenta(client, 'canje', tmp_path)

    tx = _crear_transaccion_con_fotos(client, org, cuenta, 3)
    a_borrar = list(tx.photos.values_list('id', flat=True))[:2]

    client.post(
        reverse('editar_transaccion', args=[tx.id]),
        _datos_transaccion(
            org, cuenta,
            delete_photo_ids=a_borrar,
            photos=[_imagen_subida('n1.jpg'), _imagen_subida('n2.jpg')],
        ),
        follow=True,
    )

    tx.refresh_from_db()
    assert tx.photos.count() == 3
    assert not tx.photos.filter(id__in=a_borrar).exists()


@pytest.mark.django_db
def test_rechaza_archivo_que_no_es_imagen(client, tmp_path, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from .models import TransactionPhoto

    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'noimg', tmp_path)

    falsa = SimpleUploadedFile('virus.jpg', b'esto no es una imagen', content_type='image/jpeg')
    response = client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(org, cuenta, photos=[falsa]),
        follow=True,
    )

    assert response.status_code == 200
    # Atomicidad: ni la transacción ni las fotos deben existir.
    assert not Transaction.objects.filter(organization=org).exists()
    assert TransactionPhoto.objects.count() == 0


@pytest.mark.django_db
def test_rechaza_archivo_demasiado_grande(client, tmp_path, settings):
    from .models import TransactionPhoto

    settings.MEDIA_ROOT = str(tmp_path)
    settings.TRANSACTION_PHOTO_MAX_UPLOAD_BYTES = 100  # 100 bytes
    _, org, cuenta = _org_con_cuenta(client, 'grande', tmp_path)

    client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(org, cuenta, photos=[_imagen_subida('g.jpg', size=(400, 400))]),
        follow=True,
    )

    assert not Transaction.objects.filter(organization=org).exists()
    assert TransactionPhoto.objects.count() == 0


@pytest.mark.django_db
def test_eliminar_foto_borra_el_archivo_del_disco(client, tmp_path, settings, django_capture_on_commit_callbacks):
    import os

    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'borrar', tmp_path)

    tx = _crear_transaccion_con_fotos(client, org, cuenta, 1)
    foto = tx.photos.get()
    ruta = os.path.join(str(tmp_path), foto.image.name)
    assert os.path.exists(ruta)

    # on_commit no corre dentro de la transacción envolvente del test.
    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse('eliminar_foto_transaccion', args=[foto.id]))

    assert not tx.photos.exists()
    assert not os.path.exists(ruta)


@pytest.mark.django_db
def test_eliminar_transaccion_borra_fotos_y_archivos(client, tmp_path, settings, django_capture_on_commit_callbacks):
    import os

    from .models import TransactionPhoto

    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'cascada', tmp_path)

    tx = _crear_transaccion_con_fotos(client, org, cuenta, 2)
    rutas = [os.path.join(str(tmp_path), f.image.name) for f in tx.photos.all()]

    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse('eliminar_transaccion', args=[tx.id]), follow=True)

    assert not Transaction.objects.filter(id=tx.id).exists()
    assert TransactionPhoto.objects.count() == 0
    for ruta in rutas:
        assert not os.path.exists(ruta)


@pytest.mark.django_db
def test_no_se_pueden_eliminar_fotos_de_otra_transaccion(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'ajena', tmp_path)

    tx_a = _crear_transaccion_con_fotos(client, org, cuenta, 1)
    foto_ajena = tx_a.photos.get()

    tx_b = Transaction.objects.create(
        date=date(2026, 1, 20), organization=org, account=cuenta,
        description='Otra', amount_bs=Decimal('50'), amount_usd=Decimal('0'),
        daily_rate=Decimal('36.5'),
    )

    client.post(
        reverse('editar_transaccion', args=[tx_b.id]),
        _datos_transaccion(org, cuenta, description='Otra', delete_photo_ids=[foto_ajena.id]),
        follow=True,
    )

    # La foto ajena sigue intacta.
    tx_a.refresh_from_db()
    assert tx_a.photos.filter(id=foto_ajena.id).exists()


@pytest.mark.django_db
def test_ver_foto_respeta_el_alcance_de_organizacion(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    _, org_a, cuenta_a = _org_con_cuenta(client, 'orga', tmp_path)
    tx = _crear_transaccion_con_fotos(client, org_a, cuenta_a, 1)
    foto = tx.photos.get()

    # El dueño la ve.
    assert client.get(reverse('ver_foto_transaccion', args=[foto.id])).status_code == 200

    # Un usuario de otra organización recibe 404, no 403.
    intruso = User.objects.create_user(username='intruso', password='password')
    org_b = Organization.objects.create(name='Org Intrusa')
    OrganizationAccess.objects.create(user=intruso, organization=org_b)
    otro = Client()
    otro.force_login(intruso)
    sesion = otro.session
    sesion['org_id'] = org_b.id
    sesion.save()

    assert otro.get(reverse('ver_foto_transaccion', args=[foto.id])).status_code == 404


@pytest.mark.django_db
def test_ver_foto_sin_login_redirige(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'anon', tmp_path)
    tx = _crear_transaccion_con_fotos(client, org, cuenta, 1)
    foto = tx.photos.get()

    anonimo = Client()
    response = anonimo.get(reverse('ver_foto_transaccion', args=[foto.id]))
    assert response.status_code == 302
    assert '/login' in response.url or 'login' in response.url


@pytest.mark.django_db
def test_viewer_no_puede_subir_fotos(client, tmp_path, settings):
    from .models import TransactionPhoto

    settings.MEDIA_ROOT = str(tmp_path)
    user, org, cuenta = _org_con_cuenta(client, 'viewer', tmp_path)
    user.profile.edit = 'viewer'
    user.profile.save()

    client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(org, cuenta, photos=[_imagen_subida()]),
        follow=True,
    )

    assert not Transaction.objects.filter(organization=org).exists()
    assert TransactionPhoto.objects.count() == 0


@pytest.mark.django_db
def test_formulario_invalido_no_guarda_fotos(client, tmp_path, settings):
    from .models import TransactionPhoto

    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'invalido', tmp_path)

    # description es obligatoria: el formulario no valida.
    client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(org, cuenta, description='', photos=[_imagen_subida()]),
        follow=True,
    )

    assert not Transaction.objects.filter(organization=org).exists()
    assert TransactionPhoto.objects.count() == 0
    # Sin archivos huérfanos en el almacenamiento.
    assert not list(tmp_path.rglob('*.jpg'))


@pytest.mark.django_db
def test_listar_fotos_devuelve_el_partial(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'listar', tmp_path)
    tx = _crear_transaccion_con_fotos(client, org, cuenta, 2)

    response = client.get(reverse('listar_fotos_transaccion', args=[tx.id]))
    assert response.status_code == 200
    contenido = response.content.decode()
    for foto in tx.photos.all():
        assert f'data-foto-id="{foto.id}"' in contenido


def test_modales_de_transaccion_tienen_enctype():
    """El modal #transactionForm está duplicado en tres plantillas.

    Sin enctype="multipart/form-data" el navegador no envía los archivos y
    request.FILES llega vacío sin ningún error visible: las fotos simplemente
    desaparecen. Este test evita que se olvide en alguna de las tres copias.
    """
    from pathlib import Path

    base = Path(__file__).resolve().parent.parent / 'templates' / 'organizations'
    plantillas = ['transacciones.html', 'detalle_cuenta.html', 'detalle_proyecto.html']

    sin_enctype = []
    sin_loading = []
    for nombre in plantillas:
        contenido = (base / nombre).read_text(encoding='utf-8')
        for linea in contenido.splitlines():
            if 'id="transactionForm"' not in linea:
                continue
            if 'multipart/form-data' not in linea:
                sin_enctype.append(nombre)
            # Recomprimir las fotos tarda: sin estado de carga el usuario cree
            # que no pasó nada y vuelve a pulsar Guardar.
            if 'data-cf-loading' not in linea:
                sin_loading.append(nombre)

    assert not sin_enctype, f"Falta enctype multipart en: {', '.join(sin_enctype)}"
    assert not sin_loading, f"Falta data-cf-loading en: {', '.join(sin_loading)}"


def test_el_visor_de_fotos_se_dibuja_sobre_los_demas_modales():
    """#photoModal se abre encima del modal de detalle o del de edición.

    Todos los .cf-modal comparten z-index 2000, así que sin una regla explícita
    ganaría el que aparezca después en el DOM y la foto quedaría por detrás.
    """
    import re
    from pathlib import Path

    css = (Path(__file__).resolve().parent.parent
           / 'static' / 'css' / 'base' / 'photos.css').read_text(encoding='utf-8')

    bloque = re.search(r'#photoModal\s*\{([^}]*)\}', css)
    assert bloque, "photos.css no define una regla para #photoModal"

    z = re.search(r'z-index:\s*(\d+)', bloque.group(1))
    assert z, "#photoModal no fija z-index"
    assert int(z.group(1)) > 2000, f"z-index {z.group(1)} no supera el de .cf-modal (2000)"


def _heic_subido(nombre='IMG_0001.HEIC', size=(1600, 1200), content_type='image/heic'):
    """HEIC real, como el que sube un iPhone con la cámara en 'Alta eficiencia'."""
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image
    import pillow_heif

    pillow_heif.register_heif_opener()
    buf = io.BytesIO()
    Image.new('RGB', size, 'darkgreen').save(buf, format='HEIF', quality=90)
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type=content_type)


@pytest.mark.django_db
def test_acepta_heic_y_lo_convierte_a_jpg(client, tmp_path, settings):
    """Los iPhone graban HEIC: debe aceptarse y quedar guardado como JPEG."""
    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'heic', tmp_path)

    client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(org, cuenta, photos=[_heic_subido()]),
        follow=True,
    )

    tx = Transaction.objects.get(organization=org)
    foto = tx.photos.get()

    assert foto.original_filename == 'IMG_0001.HEIC'
    assert foto.image.name.endswith('.jpg')
    assert foto.size_bytes <= settings.TRANSACTION_PHOTO_TARGET_BYTES

    # El archivo en disco es realmente un JPEG, no un HEIC renombrado.
    from PIL import Image
    with foto.image.open('rb') as fh:
        assert Image.open(fh).format == 'JPEG'


@pytest.mark.django_db
def test_acepta_heic_con_content_type_generico(client, tmp_path, settings):
    """Algunos navegadores envían application/octet-stream para HEIC: la
    comprobación real es Pillow, no la cabecera declarada por el cliente."""
    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'heicgen', tmp_path)

    client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(
            org, cuenta,
            photos=[_heic_subido(content_type='application/octet-stream')],
        ),
        follow=True,
    )

    assert Transaction.objects.get(organization=org).photos.count() == 1


@pytest.mark.django_db
def test_sigue_rechazando_un_no_imagen_con_extension_heic(client, tmp_path, settings):
    """Ampliar los formatos no debe abrir la puerta a archivos arbitrarios."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from .models import TransactionPhoto

    settings.MEDIA_ROOT = str(tmp_path)
    _, org, cuenta = _org_con_cuenta(client, 'falsoheic', tmp_path)

    falso = SimpleUploadedFile('falso.heic', b'no soy un HEIC', content_type='image/heic')
    client.post(
        reverse('crear_transaccion'),
        _datos_transaccion(org, cuenta, photos=[falso]),
        follow=True,
    )

    assert not Transaction.objects.filter(organization=org).exists()
    assert TransactionPhoto.objects.count() == 0


@pytest.mark.django_db
def test_exportar_reportes_usan_hora_local_caracas(client, tmp_path, settings):
    """Los exportadores PDF y XLSX deben formatear la fecha/hora en America/Caracas (UTC-4), no en UTC."""
    from datetime import datetime, timezone as dt_timezone
    from io import BytesIO
    from unittest.mock import patch

    import openpyxl
    from django.utils import timezone as dj_timezone

    settings.MEDIA_ROOT = str(tmp_path)
    _, org, _ = _org_con_cuenta(client, 'reportetz', tmp_path)

    # 02:30 UTC del 11/12/2026 equivale a 22:30 del 10/12/2026 en America/Caracas (UTC-4).
    instante_utc = datetime(2026, 12, 11, 2, 30, tzinfo=dt_timezone.utc)
    with patch.object(dj_timezone, 'now', return_value=instante_utc):
        resp_xlsx = client.get(reverse('exportar_xlsx_transacciones'))
        resp_pdf = client.get(reverse('exportar_pdf_transacciones'))

    assert resp_xlsx.status_code == 200
    assert '20261210.xlsx' in resp_xlsx['Content-Disposition']
    wb = openpyxl.load_workbook(BytesIO(resp_xlsx.content))
    ws = wb.active
    assert ws.cell(row=3, column=1).value == 'Generado el: 10/12/2026 22:30'

    assert resp_pdf.status_code == 200
    assert resp_pdf['Content-Type'] == 'application/pdf'
    assert '20261210.pdf' in resp_pdf['Content-Disposition']


@pytest.mark.django_db
def test_get_report_data_etiqueta_filtros_aplicados_con_precision():
    """filter_label debe reflejar todos y únicamente los filtros efectivamente aplicados."""
    from datetime import date
    from django.test import RequestFactory
    from organizations.views import _get_report_data
    from organizations.models import (
        Account, Category, CostCenter, Project, ProjectUserAccess, Transaction,
    )

    user = User.objects.create_user(username='filter_label_user', password='password')
    org = Organization.objects.create(name='Org Principal')
    otra_org = Organization.objects.create(name='Org Ajena')
    OrganizationAccess.objects.create(user=user, organization=org)

    acc_bs = Account.objects.create(organization=org, currency=Account.CURRENCY_BS, name='Banco Local')
    acc_ajena = Account.objects.create(organization=otra_org, currency=Account.CURRENCY_BS, name='Cuenta Secreta')
    cat = Category.objects.create(organization=org, name='Servicios', color='#111111')
    cc = CostCenter.objects.create(organization=org, code='CC10', name='Operaciones')
    proj = Project.objects.create(organization=org, name='Obra Norte')
    ProjectUserAccess.objects.create(project=proj, user=user)

    tx = Transaction.objects.create(
        organization=org,
        account=acc_bs,
        project=proj,
        cost_center=cc,
        date=date(2026, 6, 5),
        description='Factura Internet',
        status='completado',
        amount_usd=50.00,
        amount_bs=1800.00,
        daily_rate=36.00,
    )
    tx.categories.add(cat)

    factory = RequestFactory()

    # 1. Sin filtros -> "Todas"
    req = factory.get('/transacciones/exportar-pdf/', {'report_type': 'bcv'})
    req.user = user
    req.session = {'org_id': org.id}
    _, _, _, _, label = _get_report_data(req)
    assert label == 'Todas'

    # 2. Parámetro ?organization sin ?project no filtra ni debe aparecer en filter_label
    req = factory.get('/transacciones/exportar-pdf/', {
        'report_type': 'bcv',
        'organization': otra_org.id,
        'account': acc_ajena.id,
    })
    req.user = user
    req.session = {'org_id': org.id}
    _, qs, _, _, label = _get_report_data(req)
    assert qs.count() == 0
    assert 'Org Ajena' not in label
    assert 'Cuenta Secreta' not in label

    # 3. Combinación completa con project, organization, account, tx_filter, category, cost_center, status, search y rango
    req = factory.get('/transacciones/exportar-pdf/', {
        'report_type': 'bcv',
        'project': proj.id,
        'organization': org.id,
        'account': acc_bs.id,
        'tx_filter': 'bcv',
        'category': cat.id,
        'cost_center': cc.id,
        'status': 'completado',
        'search': 'Internet',
        'date_from': '2026-06-01',
        'date_to': '2026-06-10',
    })
    req.user = user
    req.session = {'org_id': org.id}
    _, qs, _, _, label = _get_report_data(req)
    assert qs.count() == 1
    assert 'Proyecto: Obra Norte' in label
    assert 'Organización: Org Principal' in label
    assert 'Cuenta: Banco Local' in label
    assert 'Tipo: Transacciones BCV' in label
    assert 'Categorías: Servicios' in label
    assert 'Centro de Costo: CC10 - Operaciones' in label
    assert 'Estado: Completado' in label
    assert 'Búsqueda: Internet' in label
    assert 'Rango: 01/06/2026 a 10/06/2026' in label

    # 4. Período predefinido y valor desconocido de filter_type sin errores
    req = factory.get('/transacciones/exportar-pdf/', {'report_type': 'bcv', 'filter_type': 'quarter'})
    req.user = user
    req.session = {'org_id': org.id}
    _, _, _, _, label = _get_report_data(req)
    assert label == 'Período: Último trimestre'

    req = factory.get('/transacciones/exportar-pdf/', {'report_type': 'bcv', 'filter_type': 'invalido'})
    req.user = user
    req.session = {'org_id': org.id}
    _, _, _, _, label = _get_report_data(req)
    assert label == 'Todas'


@pytest.mark.django_db
def test_exportar_reportes_sin_referencia_ni_notas(client, tmp_path, settings):
    """PDF y Excel no deben incluir Referencia ni Notas y deben mostrar los filtros aplicados."""
    from datetime import date
    from io import BytesIO
    import openpyxl
    from pypdf import PdfReader
    from organizations.models import Account, Category, Transaction

    settings.MEDIA_ROOT = str(tmp_path)
    _, org, acc_bs = _org_con_cuenta(client, 'repcols', tmp_path)
    org.name = 'Empresa A & B'
    org.save()

    acc_usd = Account.objects.create(organization=org, currency=Account.CURRENCY_USD, name='Caja USD')
    acc_eur = Account.objects.create(organization=org, currency=Account.CURRENCY_EUR, name='Caja EUR')
    cat = Category.objects.create(organization=org, name='Insumos', color='#333333')

    t_bcv = Transaction.objects.create(
        organization=org,
        account=acc_bs,
        date=date(2026, 6, 1),
        description='Pago servicio & mantenimiento',
        reference_number='REF-999',
        notes='Nota secreta BCV',
        status='completado',
        amount_usd=100.00,
        amount_bs=3600.00,
        daily_rate=36.00,
    )
    t_bcv.categories.add(cat)

    Transaction.objects.create(
        organization=org,
        account=acc_usd,
        date=date(2026, 6, 2),
        description='Compra USD',
        reference_number='REF-USD-1',
        notes='Nota USD',
        status='completado',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        real_dollars=250.00,
    )
    Transaction.objects.create(
        organization=org,
        account=acc_eur,
        date=date(2026, 6, 3),
        description='Compra EUR',
        reference_number='REF-EUR-1',
        notes='Nota EUR',
        status='pendiente',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        amount_eur=180.00,
    )

    # Excel BCV sin columnas adicionales: 4 columnas obligatorias, total en C y D
    resp_xlsx_bcv = client.get(
        reverse('exportar_xlsx_transacciones'),
        {'report_type': 'bcv', 'search': 'servicio &', 'account': acc_bs.id},
    )
    assert resp_xlsx_bcv.status_code == 200
    ws_bcv = openpyxl.load_workbook(BytesIO(resp_xlsx_bcv.content)).active
    headers_bcv = [ws_bcv.cell(row=6, column=c).value for c in range(1, ws_bcv.max_column + 1)]
    assert headers_bcv == ['Fecha', 'Descripción', 'Monto (BS)', 'Monto (USD)']
    assert 'Número de referencia' not in headers_bcv
    assert 'Notas adicionales' not in headers_bcv
    assert f'Cuenta: {acc_bs.name}' in ws_bcv.cell(row=4, column=1).value
    assert 'Búsqueda: servicio &' in ws_bcv.cell(row=4, column=1).value
    assert ws_bcv.cell(row=8, column=2).value == 'BALANCE TOTAL:'
    assert ws_bcv.cell(row=8, column=3).value == 3600.0
    assert ws_bcv.cell(row=8, column=4).value == 100.0

    # Excel Real y Euros sin columnas adicionales: 3 columnas obligatorias, total en C
    for rtype, expected_header, expected_total in [
        ('real', 'Monto (Dólares)', 250.0),
        ('eur', 'Monto (Euros)', 180.0),
    ]:
        resp_xlsx_single = client.get(reverse('exportar_xlsx_transacciones'), {'report_type': rtype})
        assert resp_xlsx_single.status_code == 200
        ws = openpyxl.load_workbook(BytesIO(resp_xlsx_single.content)).active
        headers = [ws.cell(row=6, column=c).value for c in range(1, ws.max_column + 1)]
        assert headers == ['Fecha', 'Descripción', expected_header]
        assert ws.cell(row=8, column=2).value == 'BALANCE TOTAL:'
        assert ws.cell(row=8, column=3).value == expected_total

    # PDF BCV, Real y Euros: válidos, muestran filtros y omiten Referencia y Notas
    for rtype, params, expected_fragments in [
        (
            'bcv',
            {'report_type': 'bcv', 'search': 'servicio &', 'status': 'completado'},
            ['Monto (BS)', 'Monto (USD)', 'Búsqueda: servicio &', 'Estado: Completado'],
        ),
        (
            'real',
            {'report_type': 'real', 'account': acc_usd.id},
            ['Monto (Dólares)', 'Cuenta: Caja USD'],
        ),
        (
            'eur',
            {'report_type': 'eur', 'account': acc_eur.id},
            ['Monto (Euros)', 'Cuenta: Caja EUR'],
        ),
    ]:
        resp_pdf = client.get(reverse('exportar_pdf_transacciones'), params)
        assert resp_pdf.status_code == 200
        assert resp_pdf.content.startswith(b'%PDF')
        texto_pdf = '\n'.join(page.extract_text() or '' for page in PdfReader(BytesIO(resp_pdf.content)).pages)
        assert 'Referencia' not in texto_pdf
        assert 'Notas' not in texto_pdf
        assert 'REF-' not in texto_pdf
        assert 'Nota secreta' not in texto_pdf
        for fragment in expected_fragments:
            assert fragment in texto_pdf


@pytest.mark.django_db
def test_exportar_reportes_columnas_y_filtros_opcionales(client, tmp_path, settings):
    """PDF y Excel deben respetar include_rate, include_status e include_filters sin alterar obligatorias."""
    from datetime import date
    from io import BytesIO
    import openpyxl
    from pypdf import PdfReader
    from organizations.models import Account, Project, ProjectUserAccess, Transaction

    settings.MEDIA_ROOT = str(tmp_path)
    user, org, acc_bs = _org_con_cuenta(client, 'repopts', tmp_path)
    acc_usd = Account.objects.create(organization=org, currency=Account.CURRENCY_USD, name='Caja USD')
    acc_eur = Account.objects.create(organization=org, currency=Account.CURRENCY_EUR, name='Caja EUR')
    proj = Project.objects.create(organization=org, name='Proyecto Modal')
    ProjectUserAccess.objects.create(project=proj, user=user)

    Transaction.objects.create(
        organization=org,
        account=acc_bs,
        project=proj,
        date=date(2026, 6, 1),
        description='Ingreso BCV prueba',
        status='completado',
        amount_usd=100.00,
        amount_bs=3600.00,
        daily_rate=36.1234,
    )
    Transaction.objects.create(
        organization=org,
        account=acc_usd,
        project=proj,
        date=date(2026, 6, 2),
        description='Ingreso USD prueba',
        status='pendiente',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        real_dollars=220.00,
    )
    Transaction.objects.create(
        organization=org,
        account=acc_eur,
        project=proj,
        date=date(2026, 6, 3),
        description='Ingreso EUR prueba',
        status='completado',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        amount_eur=190.00,
    )

    # 1. Excel BCV sin columnas adicionales y sin texto de filtros aplicados
    resp_xlsx_bcv = client.get(
        reverse('exportar_xlsx_transacciones'),
        {
            'report_type': 'bcv',
            'search': 'Ingreso',
            'include_filters': '0',
        },
    )
    assert resp_xlsx_bcv.status_code == 200
    ws_bcv = openpyxl.load_workbook(BytesIO(resp_xlsx_bcv.content)).active
    assert ws_bcv.cell(row=4, column=1).value is None  # No muestra Filtro aplicado
    headers_bcv = [ws_bcv.cell(row=5, column=c).value for c in range(1, ws_bcv.max_column + 1)]
    assert headers_bcv == ['Fecha', 'Descripción', 'Monto (BS)', 'Monto (USD)']
    assert ws_bcv.cell(row=7, column=2).value == 'BALANCE TOTAL:'
    assert ws_bcv.cell(row=7, column=3).value == 3600.0
    assert ws_bcv.cell(row=7, column=4).value == 100.0

    # 2. Excel Real y Euros sin columnas adicionales (con y sin filtros aplicados)
    for rtype, expected_col_header, include_filters, expected_filter_cell in [
        ('real', 'Monto (Dólares)', '1', True),
        ('eur', 'Monto (Euros)', '0', False),
    ]:
        resp_xlsx_single = client.get(
            reverse('exportar_xlsx_transacciones'),
            {
                'report_type': rtype,
                'include_filters': include_filters,
            },
        )
        assert resp_xlsx_single.status_code == 200
        ws_single = openpyxl.load_workbook(BytesIO(resp_xlsx_single.content)).active
        if expected_filter_cell:
            assert 'Filtro aplicado:' in ws_single.cell(row=4, column=1).value
            h_row = 6
        else:
            assert ws_single.cell(row=4, column=1).value is None
            h_row = 5
        headers_single = [ws_single.cell(row=h_row, column=c).value for c in range(1, ws_single.max_column + 1)]
        assert headers_single == ['Fecha', 'Descripción', expected_col_header]

    # 3. PDF BCV sin Tasa, sin Estado y sin filtros aplicados
    resp_pdf_bcv = client.get(
        reverse('exportar_pdf_transacciones'),
        {
            'report_type': 'bcv',
            'search': 'Ingreso',
            'include_rate': '0',
            'include_status': '0',
            'include_filters': '0',
        },
    )
    assert resp_pdf_bcv.status_code == 200
    texto_bcv = '\n'.join(p.extract_text() or '' for p in PdfReader(BytesIO(resp_pdf_bcv.content)).pages)
    assert 'Fecha' in texto_bcv
    assert 'Descripción' in texto_bcv
    assert 'Monto (BS)' in texto_bcv
    assert 'Monto (USD)' in texto_bcv
    assert 'Tasa' not in texto_bcv
    assert 'Estado' not in texto_bcv
    assert 'Filtro aplicado' not in texto_bcv

    # 4. PDF Real y Euros sin Estado y sin filtros aplicados
    for rtype, expected_col_header in [
        ('real', 'Monto (Dólares)'),
        ('eur', 'Monto (Euros)'),
    ]:
        resp_pdf_single = client.get(
            reverse('exportar_pdf_transacciones'),
            {
                'report_type': rtype,
                'include_status': '0',
                'include_filters': '0',
            },
        )
        assert resp_pdf_single.status_code == 200
        texto_single = '\n'.join(
            p.extract_text() or '' for p in PdfReader(BytesIO(resp_pdf_single.content)).pages
        )
        assert expected_col_header in texto_single
        assert 'Estado' not in texto_single
        assert 'Filtro aplicado' not in texto_single

    # 5. Las vistas que ofrecen reportes incluyen el modal de opciones y su script
    for url in [
        reverse('lista_transacciones'),
        reverse('detalle_cuenta', args=[acc_bs.id]),
        reverse('detalle_proyecto', args=[proj.id]),
    ]:
        html = client.get(url).content.decode('utf-8')
        assert 'id="reportOptionsModal"' in html
        assert 'id="reportOptRate"' in html
        assert 'id="reportOptStatus"' in html
        assert 'id="reportOptCostCenter"' in html
        assert 'id="reportOptOrganization"' in html
        assert 'id="reportOptFilters"' in html
        assert 'id="reportOptDate" class="cf-checkbox" checked disabled' in html
        assert 'report_modal.js' in html

    # 6. El script del modal persiste las preferencias confirmadas en localStorage
    from pathlib import Path
    modal_js = Path(settings.BASE_DIR, 'static/js/organizations/report_modal.js').read_text(encoding='utf-8')
    assert 'report_column_prefs' in modal_js
    assert 'include_cost_center' in modal_js
    assert 'include_organization' in modal_js
    assert 'localStorage.getItem' in modal_js
    assert 'localStorage.setItem' in modal_js

    # 7. Columna opcional Centro de Costo en todos los reportes (BCV, Real, Euros) en PDF y Excel
    from organizations.models import CostCenter
    cc = CostCenter.objects.create(organization=org, code='CC-90', name='Logística & Transporte')
    Transaction.objects.filter(account=acc_bs).update(cost_center=cc)
    Transaction.objects.filter(account=acc_usd).update(cost_center=cc)
    # Transacción EUR queda sin centro de costo: en PDF muestra '---' y en Excel muestra 'N/A'

    for rtype, extra_cols in [
        ('bcv', ['Fecha', 'Descripción', 'Monto (BS)', 'Monto (USD)', 'Centro de costo']),
        ('real', ['Fecha', 'Descripción', 'Monto (Dólares)', 'Centro de costo']),
        ('eur', ['Fecha', 'Descripción', 'Monto (Euros)', 'Centro de costo']),
    ]:
        resp_xlsx_cc = client.get(
            reverse('exportar_xlsx_transacciones'),
            {'report_type': rtype, 'columns': ['cost_center']},
        )
        assert resp_xlsx_cc.status_code == 200
        ws_cc = openpyxl.load_workbook(BytesIO(resp_xlsx_cc.content)).active
        headers_cc = [ws_cc.cell(row=6, column=c).value for c in range(1, ws_cc.max_column + 1)]
        assert headers_cc == extra_cols
        cc_col = extra_cols.index('Centro de costo') + 1
        expected_xlsx_val = 'N/A' if rtype == 'eur' else 'CC-90 - Logística & Transporte'
        assert ws_cc.cell(row=7, column=cc_col).value == expected_xlsx_val

        resp_pdf_cc = client.get(
            reverse('exportar_pdf_transacciones'),
            {'report_type': rtype, 'include_cost_center': '1'},
        )
        assert resp_pdf_cc.status_code == 200
        texto_pdf_cc = ' '.join(
            ' '.join(
                (p.extract_text() or '').split()
            ) for p in PdfReader(BytesIO(resp_pdf_cc.content)).pages
        )
        assert 'Centro de Costo' in texto_pdf_cc
        expected_pdf_val = '---' if rtype == 'eur' else 'CC-90 - Logística & Transporte'
        assert expected_pdf_val in texto_pdf_cc

    # 8. Encabezado sin texto de organización (include_organization=0) en PDF y Excel (con y sin filtros)
    for rtype in ('bcv', 'real', 'eur'):
        resp_xlsx_no_org = client.get(
            reverse('exportar_xlsx_transacciones'),
            {
                'report_type': rtype,
                'include_organization': '0',
                'include_filters': '0',
            },
        )
        assert resp_xlsx_no_org.status_code == 200
        ws_no_org = openpyxl.load_workbook(BytesIO(resp_xlsx_no_org.content)).active
        assert ws_no_org.cell(row=2, column=1).value.startswith('Generado el:')
        assert ws_no_org.cell(row=3, column=1).value is None
        assert ws_no_org.cell(row=4, column=1).value == 'Fecha'

        resp_pdf_no_org = client.get(
            reverse('exportar_pdf_transacciones'),
            {
                'report_type': rtype,
                'include_organization': '0',
            },
        )
        assert resp_pdf_no_org.status_code == 200
        texto_pdf_no_org = '\n'.join(
            p.extract_text() or '' for p in PdfReader(BytesIO(resp_pdf_no_org.content)).pages
        )
        assert 'Organización:' not in texto_pdf_no_org
        assert org.name not in texto_pdf_no_org
        assert 'Generado el:' in texto_pdf_no_org


@pytest.mark.django_db
def test_reportes_visibles_segun_monedas_de_cuentas(client):
    """Solo deben mostrarse opciones de reporte (BCV, Dólares, Euros) para las monedas presentes."""
    from datetime import date
    from organizations.models import Account, Project, ProjectUserAccess, Transaction

    user = User.objects.create_user(username='monedas_rep', password='password')
    org = Organization.objects.create(name='Org Monedas Reportes')
    OrganizationAccess.objects.create(user=user, organization=org)
    client.force_login(user)
    session = client.session
    session['org_id'] = org.id
    session.save()

    acc_eur = Account.objects.create(organization=org, currency=Account.CURRENCY_EUR, name='Caja EUR')
    proj = Project.objects.create(organization=org, name='Proyecto Monedas')
    ProjectUserAccess.objects.create(project=proj, user=user)
    Transaction.objects.create(
        organization=org,
        account=acc_eur,
        project=proj,
        date=date(2026, 6, 1),
        description='Solo EUR',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        amount_eur=100.00,
    )

    # Solo Euros: oculta BCV y Dólares en Transacciones y en Detalle de Proyecto
    for url in [reverse('lista_transacciones'), reverse('detalle_proyecto', args=[proj.id])]:
        html = client.get(url).content.decode('utf-8')
        assert html.count('report_type=eur') == 2  # PDF y Excel
        assert 'report_type=bcv' not in html
        assert 'report_type=real' not in html

    # Agregar Bolívares (BS + EUR, sin USD): muestra BCV y Euros, oculta Dólares
    acc_bs = Account.objects.create(organization=org, currency=Account.CURRENCY_BS, name='Banco BS')
    Transaction.objects.create(
        organization=org,
        account=acc_bs,
        project=proj,
        date=date(2026, 6, 2),
        description='Movimiento BCV',
        amount_bs=3600.00,
        amount_usd=100.00,
        daily_rate=36.00,
    )
    for url in [reverse('lista_transacciones'), reverse('detalle_proyecto', args=[proj.id])]:
        html = client.get(url).content.decode('utf-8')
        assert html.count('report_type=bcv') == 2
        assert html.count('report_type=eur') == 2
        assert 'report_type=real' not in html

    # Agregar Dólares (BS + USD + EUR): muestra las 3 opciones en PDF y Excel
    acc_usd = Account.objects.create(organization=org, currency=Account.CURRENCY_USD, name='Caja USD')
    Transaction.objects.create(
        organization=org,
        account=acc_usd,
        project=proj,
        date=date(2026, 6, 3),
        description='Movimiento USD',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        real_dollars=50.00,
    )
    for url in [reverse('lista_transacciones'), reverse('detalle_proyecto', args=[proj.id])]:
        html = client.get(url).content.decode('utf-8')
        assert html.count('report_type=bcv') == 2
        assert html.count('report_type=real') == 2
        assert html.count('report_type=eur') == 2


@pytest.mark.django_db
def test_graficos_en_inicio_transacciones_cuentas_y_proyectos(client):
    """Verifica gráficos compartidos, centro de costo y botón colapsable con persistencia."""
    import json
    import re
    from datetime import date
    from organizations.models import Account, Category, CostCenter, Project, ProjectUserAccess, Transaction

    user = User.objects.create_user(username='charts_user', password='password')
    org = Organization.objects.create(name='Org Gráficos')
    OrganizationAccess.objects.create(user=user, organization=org)
    client.force_login(user)
    session = client.session
    session['org_id'] = org.id
    session.save()

    acc_bs = Account.objects.create(organization=org, currency=Account.CURRENCY_BS, name='Banco BS')
    acc_usd = Account.objects.create(organization=org, currency=Account.CURRENCY_USD, name='Caja USD')
    acc_eur = Account.objects.create(organization=org, currency=Account.CURRENCY_EUR, name='Caja EUR')
    cat = Category.objects.create(organization=org, name='Materiales', color='#ff5500')
    cc = CostCenter.objects.create(organization=org, code='CC-OPS', name='Operaciones')
    proj = Project.objects.create(organization=org, name='Proyecto Gráficos')
    ProjectUserAccess.objects.create(project=proj, user=user)

    tx_bs_in = Transaction.objects.create(
        organization=org, account=acc_bs, project=proj,
        date=date(2026, 7, 1), description='Ingreso BCV',
        amount_bs=7200.00, amount_usd=200.00, daily_rate=36.00,
    )
    tx_bs_out = Transaction.objects.create(
        organization=org, account=acc_bs, project=proj, cost_center=cc,
        date=date(2026, 7, 2), description='Gasto BCV',
        amount_bs=-1800.00, amount_usd=-50.00, daily_rate=36.00,
    )
    tx_bs_out.categories.add(cat)

    tx_usd_out = Transaction.objects.create(
        organization=org, account=acc_usd, project=proj, cost_center=cc,
        date=date(2026, 7, 3), description='Gasto USD',
        amount_bs=0, amount_usd=0, daily_rate=0, real_dollars=-80.00,
    )
    tx_usd_out.categories.add(cat)

    tx_eur_out = Transaction.objects.create(
        organization=org, account=acc_eur, project=proj, cost_center=cc,
        date=date(2026, 7, 4), description='Gasto EUR',
        amount_bs=0, amount_usd=0, daily_rate=0, amount_eur=-45.00,
    )
    tx_eur_out.categories.add(cat)

    def extract_chart_json(html):
        match = re.search(
            r'<script type="application/json" id="chartDataJson">(.*?)</script>',
            html,
            re.DOTALL,
        )
        assert match is not None
        return json.loads(match.group(1))

    # 1. Inicio: siempre visible con los 4 contenedores (incluyendo Centro de Costo)
    home_html = client.get(reverse('home_organizacion')).content.decode('utf-8')
    assert home_html.count('<div') == home_html.count('</div>')
    assert '<div id="chartsSection">' in home_html
    assert 'id="toggleChartsBtn"' not in home_html
    for elem_id in ('evolutionChart', 'totalsChart', 'categoryChart', 'costCenterChartCard', 'costCenterChart'):
        assert f'id="{elem_id}"' in home_html
    assert 'charts_panel.js' in home_html
    home_data = extract_chart_json(home_html)
    assert home_data['total_income'] == pytest.approx(200.0)
    assert home_data['total_expense'] == pytest.approx(50.0)
    assert home_data['cc_labels'] == ['Operaciones']
    assert home_data['cc_percentages'] == [pytest.approx(100.0)]

    # 2. Proyectos (detalle_proyecto): siempre visible + incluye Centro de Costo + filtros arriba de gráficos
    proj_html = client.get(reverse('detalle_proyecto', args=[proj.id])).content.decode('utf-8')
    assert proj_html.count('<div') == proj_html.count('</div>')
    assert '<div id="chartsSection">' in proj_html
    assert proj_html.index('class="cf-filter-bar"') < proj_html.index('id="chartsSection"')
    assert 'id="toggleChartsBtn"' not in proj_html
    for elem_id in ('evolutionChart', 'totalsChart', 'categoryChart', 'costCenterChartCard', 'costCenterChart'):
        assert f'id="{elem_id}"' in proj_html
    proj_data = extract_chart_json(proj_html)
    assert proj_data['total_income'] == pytest.approx(200.0)
    assert proj_data['total_expense'] == pytest.approx(50.0)
    assert proj_data['cc_labels'] == ['Operaciones']

    # 3. Transacciones: inicialmente oculto + botón toggle junto a reportes + filtros arriba de gráficos
    tx_html = client.get(reverse('lista_transacciones')).content.decode('utf-8')
    assert tx_html.count('<div') == tx_html.count('</div>')
    assert '<div id="chartsSection" class="cf-hidden">' in tx_html
    assert tx_html.index('class="cf-filter-bar"') < tx_html.index('id="chartsSection"')
    assert 'id="toggleChartsBtn"' in tx_html
    assert 'Visualizar gráficos' in tx_html
    assert f"cf_show_charts_transacciones_{user.id}" in tx_html
    for elem_id in ('evolutionChart', 'totalsChart', 'categoryChart', 'costCenterChartCard', 'costCenterChart'):
        assert f'id="{elem_id}"' in tx_html
    tx_data = extract_chart_json(tx_html)
    assert tx_data['total_income'] == pytest.approx(200.0)
    assert tx_data['total_expense'] == pytest.approx(50.0)
    assert tx_data['cc_labels'] == ['Operaciones']

    # Transacciones filtradas por pista USD real y por cuenta EUR reflejan su moneda
    tx_real_data = extract_chart_json(client.get(reverse('lista_transacciones'), {'tx_filter': 'real'}).content.decode('utf-8'))
    assert tx_real_data['view_mode'] == 'real'
    assert tx_real_data['total_expense'] == pytest.approx(80.0)
    assert tx_real_data['cc_labels'] == ['Operaciones']

    tx_eur_data = extract_chart_json(client.get(reverse('lista_transacciones'), {'account': acc_eur.id}).content.decode('utf-8'))
    assert tx_eur_data['view_mode'] == 'eur'
    assert tx_eur_data['currency_label'] == 'EUR'
    assert tx_eur_data['currency_symbol'] == '€'
    assert tx_eur_data['total_expense'] == pytest.approx(45.0)

    # 4. Mis Cuentas (detalle_cuenta): inicialmente oculto + botón toggle + moneda propia de la cuenta
    for acc, expected_mode, expected_label, expected_symbol, expected_expense in [
        (acc_bs, 'bcv', 'USD', '$', 50.0),
        (acc_usd, 'real', 'USD', '$', 80.0),
        (acc_eur, 'eur', 'EUR', '€', 45.0),
    ]:
        acc_html = client.get(reverse('detalle_cuenta', args=[acc.id])).content.decode('utf-8')
        assert acc_html.count('<div') == acc_html.count('</div>')
        assert '<div id="chartsSection" class="cf-hidden">' in acc_html
        assert acc_html.index('class="cf-filter-bar"') < acc_html.index('id="chartsSection"')
        assert 'id="toggleChartsBtn"' in acc_html
        assert 'Visualizar gráficos' in acc_html
        assert f"cf_show_charts_detalle_cuenta_{user.id}" in acc_html
        for elem_id in ('evolutionChart', 'totalsChart', 'categoryChart', 'costCenterChartCard', 'costCenterChart'):
            assert f'id="{elem_id}"' in acc_html
        acc_data = extract_chart_json(acc_html)
        assert acc_data['view_mode'] == expected_mode
        assert acc_data['currency_label'] == expected_label
        assert acc_data['currency_symbol'] == expected_symbol
        assert acc_data['total_expense'] == pytest.approx(expected_expense)
        assert acc_data['cc_labels'] == ['Operaciones']


def test_charts_panel_js_colapsable_persistencia_y_centro_costo():
    """Valida el controlador compartido JS de gráficos, toggle, persistencia y AJAX."""
    from pathlib import Path
    from django.conf import settings

    base_dir = Path(settings.BASE_DIR)
    charts_js = (base_dir / 'static' / 'js' / 'organizations' / 'charts_panel.js').read_text(encoding='utf-8')
    tx_js = (base_dir / 'static' / 'js' / 'organizations' / 'transacciones.js').read_text(encoding='utf-8')
    proj_js = (base_dir / 'static' / 'js' / 'organizations' / 'detalle_proyecto.js').read_text(encoding='utf-8')
    base_js = (base_dir / 'static' / 'js' / 'Base' / 'base.js').read_text(encoding='utf-8')

    assert 'show_costcenter_chart' in charts_js
    assert 'Visualizar gráficos' in charts_js
    assert 'Ocultar gráficos' in charts_js
    assert 'localStorage.getItem(key)' in charts_js
    assert 'localStorage.setItem(key' in charts_js
    assert 'CFCharts.updateFromDocument(doc)' in tx_js
    assert 'CFCharts.updateFromDocument(doc)' in proj_js
    assert 'CFCharts.updateFromDocument(doc)' in base_js


@pytest.mark.django_db
def test_modal_excel_columnas_adicionales_estructura_y_js(client, tmp_path, settings):
    """El modal de Excel expone exactamente las 9 columnas adicionales colapsadas y desmarcadas por defecto."""
    import re
    from pathlib import Path
    from organizations.models import Project, ProjectUserAccess

    settings.MEDIA_ROOT = str(tmp_path)
    user, org, acc_bs = _org_con_cuenta(client, 'xlsxmodal', tmp_path)
    proj = Project.objects.create(organization=org, name='Proyecto Excel Modal')
    ProjectUserAccess.objects.create(project=proj, user=user)

    expected_modal_cols = [
        ('status', 'Estado'),
        ('account', 'Cuenta'),
        ('daily_rate', 'Tasa del día'),
        ('reference_number', 'Número de referencia'),
        ('categories', 'Categorías'),
        ('cost_center', 'Centro de costo'),
        ('project', 'Proyecto'),
        ('notes', 'Notas adicionales'),
        ('has_photos', 'Fotos anexadas (indica si existen, no se anexan en el reporte)'),
    ]

    for url in [
        reverse('lista_transacciones'),
        reverse('detalle_cuenta', args=[acc_bs.id]),
        reverse('detalle_proyecto', args=[proj.id]),
    ]:
        html = client.get(url).content.decode('utf-8')
        assert 'id="reportPdfOptionalColumns"' in html
        assert 'id="reportExcelExtraColumns"' in html
        assert 'id="reportExcelExtraToggle"' in html
        assert 'aria-expanded="false"' in html
        assert 'id="reportExcelExtraPanel" class="cf-report-accordion__panel" hidden' in html
        assert 'Columnas adicionales' in html
        assert 'Seleccionar todas' in html
        assert 'Limpiar selección' in html

        # Extraer todos los inputs data-excel-col y verificar orden exacto, cantidad (9) y desmarcados
        matches = re.findall(
            r'<input[^>]*data-excel-col="([^"]+)"[^>]*>\s*<span[^>]*>(.*?)</span>\s*</label>',
            html,
            flags=re.DOTALL,
        )
        normalized_matches = [
            (col_key, ' '.join(re.sub(r'<[^>]+>', ' ', label_html).split()))
            for col_key, label_html in matches
        ]
        assert normalized_matches == expected_modal_cols

        input_tags = re.findall(r'<input[^>]*data-excel-col="[^"]+"[^>]*>', html)
        assert len(input_tags) == 9
        for tag in input_tags:
            assert 'checked' not in tag

    modal_js = Path(settings.BASE_DIR, 'static/js/organizations/report_modal.js').read_text(encoding='utf-8')
    assert 'reportExcelExtraColumns' in modal_js
    assert 'reportExcelSelectAllBtn' in modal_js
    assert 'reportExcelClearAllBtn' in modal_js
    assert 'isRateApplicable' in modal_js
    assert 'isExcelCheckboxVisible' in modal_js
    assert "pendingUrl.searchParams.append('columns'" in modal_js


@pytest.mark.django_db
def test_exportar_xlsx_columnas_adicionales_cuenta_y_fotos(client, tmp_path, settings):
    """Al marcar solo Cuenta y Fotos anexadas, Excel incluye 5 cols (USD/EUR) o 6 (BCV) con Sí/No sin imágenes."""
    from datetime import date
    from io import BytesIO
    import openpyxl
    from django.core.files.uploadedfile import SimpleUploadedFile
    from organizations.models import Account, Transaction, TransactionPhoto

    settings.MEDIA_ROOT = str(tmp_path)
    user, org, acc_bs = _org_con_cuenta(client, 'xlsxfotos', tmp_path)
    acc_usd = Account.objects.create(organization=org, currency=Account.CURRENCY_USD, name='Banco USD')
    acc_eur = Account.objects.create(organization=org, currency=Account.CURRENCY_EUR, name='Banco EUR')

    tx_usd_con_foto = Transaction.objects.create(
        organization=org,
        account=acc_usd,
        date=date(2026, 7, 1),
        description='Factura con soporte',
        status='completado',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        real_dollars=150.00,
    )
    TransactionPhoto.objects.create(
        transaction=tx_usd_con_foto,
        image=SimpleUploadedFile('soporte.jpg', b'\xff\xd8\xff\xe0fakejpg', content_type='image/jpeg'),
        original_filename='soporte.jpg',
        size_bytes=11,
        uploaded_by=user,
    )
    Transaction.objects.create(
        organization=org,
        account=acc_usd,
        date=date(2026, 7, 2),
        description='Movimiento sin soporte',
        status='pendiente',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        real_dollars=-40.00,
    )
    Transaction.objects.create(
        organization=org,
        account=acc_eur,
        date=date(2026, 7, 3),
        description='Pago EUR sin soporte',
        status='completado',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        amount_eur=95.00,
    )
    tx_bcv = Transaction.objects.create(
        organization=org,
        account=acc_bs,
        date=date(2026, 7, 4),
        description='Pago BCV con soporte',
        status='completado',
        amount_bs=1800.00,
        amount_usd=50.00,
        daily_rate=36.00,
    )
    TransactionPhoto.objects.create(
        transaction=tx_bcv,
        image=SimpleUploadedFile('bcv.jpg', b'\xff\xd8\xff\xe0fakejpg', content_type='image/jpeg'),
        original_filename='bcv.jpg',
        size_bytes=11,
        uploaded_by=user,
    )

    # Real (USD): exactamente 5 columnas: Fecha, Descripción, Monto (Dólares), Cuenta, Fotos anexadas
    resp_real = client.get(
        reverse('exportar_xlsx_transacciones'),
        {'report_type': 'real', 'columns': ['account', 'has_photos']},
    )
    assert resp_real.status_code == 200
    ws_real = openpyxl.load_workbook(BytesIO(resp_real.content)).active
    assert ws_real.max_column == 5
    headers_real = [ws_real.cell(row=6, column=c).value for c in range(1, 6)]
    assert headers_real == ['Fecha', 'Descripción', 'Monto (Dólares)', 'Cuenta', 'Fotos anexadas']
    assert ws_real.cell(row=7, column=4).value == 'Banco USD'
    assert ws_real.cell(row=7, column=5).value == 'Sí'
    assert ws_real.cell(row=7, column=5).hyperlink is None
    assert ws_real.cell(row=8, column=4).value == 'Banco USD'
    assert ws_real.cell(row=8, column=5).value == 'No'
    assert ws_real._images == []

    # Euros: exactamente 5 columnas y transacción sin foto muestra 'No'
    resp_eur = client.get(
        reverse('exportar_xlsx_transacciones'),
        {'report_type': 'eur', 'columns': ['account', 'has_photos']},
    )
    assert resp_eur.status_code == 200
    ws_eur = openpyxl.load_workbook(BytesIO(resp_eur.content)).active
    assert ws_eur.max_column == 5
    assert [ws_eur.cell(row=6, column=c).value for c in range(1, 6)] == [
        'Fecha', 'Descripción', 'Monto (Euros)', 'Cuenta', 'Fotos anexadas'
    ]
    assert ws_eur.cell(row=7, column=5).value == 'No'

    # BCV: 4 obligatorias + 2 adicionales = 6 columnas
    resp_bcv = client.get(
        reverse('exportar_xlsx_transacciones'),
        {'report_type': 'bcv', 'columns': ['account', 'has_photos']},
    )
    assert resp_bcv.status_code == 200
    ws_bcv = openpyxl.load_workbook(BytesIO(resp_bcv.content)).active
    assert ws_bcv.max_column == 6
    assert [ws_bcv.cell(row=6, column=c).value for c in range(1, 7)] == [
        'Fecha', 'Descripción', 'Monto (BS)', 'Monto (USD)', 'Cuenta', 'Fotos anexadas'
    ]
    assert ws_bcv.cell(row=7, column=5).value == acc_bs.name
    assert ws_bcv.cell(row=7, column=6).value == 'Sí'
    assert ws_bcv._images == []


@pytest.mark.django_db
def test_exportar_xlsx_todas_las_columnas_orden_formato_tasa_y_vacios(client, tmp_path, settings):
    """Valida orden canónico, 3 categorías en una celda, tasa numérica solo en BCV, ajuste de notas y celdas vacías."""
    from datetime import date, datetime
    from io import BytesIO
    import openpyxl
    from organizations.models import Account, Category, CostCenter, Project, ProjectUserAccess, Transaction

    settings.MEDIA_ROOT = str(tmp_path)
    user, org, acc_bs = _org_con_cuenta(client, 'xlsxall', tmp_path)
    acc_usd = Account.objects.create(organization=org, currency=Account.CURRENCY_USD, name='Caja USD')

    cat1 = Category.objects.create(organization=org, name='Alquiler', color='#111111')
    cat2 = Category.objects.create(organization=org, name='Servicios', color='#222222')
    cat3 = Category.objects.create(organization=org, name='Mantenimiento', color='#333333')
    cc = CostCenter.objects.create(organization=org, code='CC-01', name='Operaciones')
    proj = Project.objects.create(organization=org, name='Proyecto Alpha')
    ProjectUserAccess.objects.create(project=proj, user=user)

    long_note = 'Nota extensa de prueba ' * 10
    tx_completa = Transaction.objects.create(
        organization=org,
        account=acc_bs,
        date=date(2026, 8, 10),
        description='Movimiento completo',
        reference_number='REF-2026-001',
        notes=long_note,
        status='parcial',
        cost_center=cc,
        project=proj,
        amount_bs=3650.50,
        amount_usd=100.00,
        daily_rate=36.5050,
    )
    tx_completa.categories.set([cat1, cat2, cat3])

    Transaction.objects.create(
        organization=org,
        account=acc_bs,
        date=date(2026, 8, 11),
        description='Movimiento con campos vacíos',
        reference_number=None,
        notes='',
        status='completado',
        cost_center=None,
        project=None,
        amount_bs=730.00,
        amount_usd=20.00,
        daily_rate=36.5000,
    )

    Transaction.objects.create(
        organization=org,
        account=acc_usd,
        date=date(2026, 8, 12),
        description='Movimiento USD sin tasa',
        reference_number='USD-REF-1',
        notes='Nota USD',
        status='completado',
        amount_bs=0,
        amount_usd=0,
        daily_rate=0,
        real_dollars=310.25,
    )

    # Enviar columnas en orden mezclado + propiedades no permitidas que deben ignorarse
    scrambled_and_invalid = [
        'has_photos', 'id', 'notes', 'organization', 'project', 'cost_center',
        'categories', 'reference_number', 'daily_rate', 'bank_fee_bs', 'account', 'status',
    ]

    # 1. BCV: tasa aplica -> 4 obligatorias + 9 adicionales en el orden exacto del modal
    resp_bcv = client.get(
        reverse('exportar_xlsx_transacciones'),
        {'report_type': 'bcv', 'columns': scrambled_and_invalid},
    )
    assert resp_bcv.status_code == 200
    ws_bcv = openpyxl.load_workbook(BytesIO(resp_bcv.content)).active
    expected_bcv_headers = [
        'Fecha', 'Descripción', 'Monto (BS)', 'Monto (USD)',
        'Estado', 'Cuenta', 'Tasa del día', 'Número de referencia',
        'Categorías', 'Centro de costo', 'Proyecto', 'Notas adicionales', 'Fotos anexadas',
    ]
    assert ws_bcv.max_column == len(expected_bcv_headers)
    assert [ws_bcv.cell(row=6, column=c).value for c in range(1, ws_bcv.max_column + 1)] == expected_bcv_headers

    # Fila 7: tx_completa
    date_cell = ws_bcv.cell(row=7, column=1)
    assert isinstance(date_cell.value, (date, datetime))
    assert date_cell.number_format == 'DD/MM/YYYY'
    assert isinstance(ws_bcv.cell(row=7, column=3).value, (int, float))
    assert ws_bcv.cell(row=7, column=3).value == pytest.approx(3650.50)
    assert isinstance(ws_bcv.cell(row=7, column=4).value, (int, float))
    assert ws_bcv.cell(row=7, column=4).value == pytest.approx(100.00)
    assert ws_bcv.cell(row=7, column=5).value == 'Parcial'
    assert ws_bcv.cell(row=7, column=6).value == acc_bs.name

    rate_cell = ws_bcv.cell(row=7, column=7)
    assert isinstance(rate_cell.value, (int, float))
    assert rate_cell.value == pytest.approx(36.5050)
    assert rate_cell.number_format == '#,##0.0000'

    assert ws_bcv.cell(row=7, column=8).value == 'REF-2026-001'
    cats_val = ws_bcv.cell(row=7, column=9).value
    assert [c.strip() for c in cats_val.split(',')] == ['Alquiler', 'Servicios', 'Mantenimiento']
    assert ws_bcv.cell(row=7, column=10).value == 'CC-01 - Operaciones'
    assert ws_bcv.cell(row=7, column=11).value == 'Proyecto Alpha'

    notes_cell = ws_bcv.cell(row=7, column=12)
    assert notes_cell.value == long_note
    assert notes_cell.alignment.wrap_text is True
    assert ws_bcv.cell(row=7, column=13).value == 'No'

    # Fila 8: tx con campos vacíos -> 'N/A', nunca 'null'/'undefined'/'---'/'Sin categoría'
    for col_idx in (8, 9, 10, 11, 12):
        assert ws_bcv.cell(row=8, column=col_idx).value == 'N/A'
    assert ws_bcv.cell(row=8, column=13).value == 'No'

    # 2. Real (USD): tasa NO aplica -> 'Tasa del día' se omite aunque llegue en la query (3 + 8 = 11 cols)
    resp_real = client.get(
        reverse('exportar_xlsx_transacciones'),
        {'report_type': 'real', 'columns': scrambled_and_invalid},
    )
    assert resp_real.status_code == 200
    ws_real = openpyxl.load_workbook(BytesIO(resp_real.content)).active
    expected_real_headers = [
        'Fecha', 'Descripción', 'Monto (Dólares)',
        'Estado', 'Cuenta', 'Número de referencia',
        'Categorías', 'Centro de costo', 'Proyecto', 'Notas adicionales', 'Fotos anexadas',
    ]
    assert ws_real.max_column == len(expected_real_headers)
    assert [ws_real.cell(row=6, column=c).value for c in range(1, ws_real.max_column + 1)] == expected_real_headers
    assert 'Tasa del día' not in expected_real_headers
    assert isinstance(ws_real.cell(row=7, column=3).value, (int, float))
    assert ws_real.cell(row=7, column=3).value == pytest.approx(310.25)
    assert ws_real.cell(row=7, column=5).value == 'Caja USD'
    assert ws_real.cell(row=7, column=6).value == 'USD-REF-1'
    assert ws_real.cell(row=7, column=7).value == 'N/A'
    assert ws_real.cell(row=7, column=8).value == 'N/A'
    assert ws_real.cell(row=7, column=9).value == 'N/A'
    assert ws_real.cell(row=7, column=10).value == 'Nota USD'
    assert ws_real.cell(row=7, column=10).alignment.wrap_text is True
    assert ws_real.cell(row=7, column=11).value == 'No'
