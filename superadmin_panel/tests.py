from datetime import date

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from organizations.models import (
    Account,
    CostCenter,
    Organization,
    OrganizationAccess,
    Project,
    ProjectOrganizationAccess,
    ProjectUserAccess,
    Transaction,
)


class SuperadminPanelTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(
            username='admin',
            email='admin@test.com',
            password='password123',
        )
        self.user = User.objects.create_user(
            username='normal',
            email='normal@test.com',
            password='password123',
        )
        self.client = Client()

    def test_superuser_login_redirects_to_panel(self):
        response = self.client.post(reverse('login'), {
            'username': 'admin',
            'password': 'password123',
        })
        self.assertRedirects(response, reverse('superadmin_dashboard'))

    def test_superuser_blocked_from_org_dashboard(self):
        self.client.login(username='admin', password='password123')
        response = self.client.get(reverse('dashboard'))
        self.assertRedirects(response, reverse('superadmin_dashboard'))

    def test_normal_user_cannot_access_superadmin(self):
        self.client.login(username='normal', password='password123')
        response = self.client.get(reverse('superadmin_dashboard'))
        self.assertEqual(response.status_code, 403)

    def test_superuser_can_access_usuarios(self):
        self.client.login(username='admin', password='password123')
        response = self.client.get(reverse('superadmin_usuarios'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'normal')

    def test_superuser_cannot_delete_self(self):
        self.client.login(username='admin', password='password123')
        response = self.client.post(reverse('superadmin_eliminar_usuario', args=[self.superadmin.pk]))
        self.assertRedirects(response, reverse('superadmin_usuarios'))
        self.assertTrue(User.objects.filter(pk=self.superadmin.pk).exists())

    def test_wizard_creates_bs_account(self):
        self.client.login(username='admin', password='password123')
        response = self.client.post(reverse('superadmin_crear_organizacion_wizard'), {
            'name': 'Empresa Test',
            'org_users': [self.user.pk],
            'account_currency': ['BS'],
            'account_name': ['Caja Bs.'],
            'account_balance': ['1000.00'],
        })
        self.assertRedirects(response, reverse('superadmin_organizaciones'))
        org = Organization.objects.get(name='Empresa Test')
        account = Account.objects.get(organization=org)
        self.assertEqual(account.currency, Account.CURRENCY_BS)
        self.assertEqual(account.name, 'Caja Bs.')
        self.assertEqual(Transaction.objects.filter(account=account).count(), 1)
        tx = Transaction.objects.get(account=account)
        self.assertEqual(tx.amount_bs, 1000)
        self.assertGreater(tx.amount_usd, 0)

    def test_wizard_creates_usd_account_separately(self):
        self.client.login(username='admin', password='password123')
        response = self.client.post(reverse('superadmin_crear_organizacion_wizard'), {
            'name': 'Empresa USD',
            'org_users': [self.user.pk],
            'account_currency': ['USD'],
            'account_name': ['Caja USD'],
            'account_balance': ['250.00'],
        })
        self.assertRedirects(response, reverse('superadmin_organizaciones'))
        account = Account.objects.get(organization__name='Empresa USD')
        self.assertEqual(account.currency, Account.CURRENCY_USD)
        tx = Transaction.objects.get(account=account)
        self.assertEqual(tx.real_dollars, 250)
        self.assertEqual(tx.amount_usd, 0)
        self.assertEqual(tx.amount_bs, 0)


class SuperadminProjectAccessTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', 'a@t.com', 'password123')
        self.org = Organization.objects.create(name='Org A')
        self.other_org = Organization.objects.create(name='Org B')
        self.u1 = User.objects.create_user('uno', 'uno@t.com', 'password123')
        self.u2 = User.objects.create_user('dos', 'dos@t.com', 'password123')
        self.outsider = User.objects.create_user('fuera', 'f@t.com', 'password123')
        OrganizationAccess.objects.create(organization=self.org, user=self.u1)
        OrganizationAccess.objects.create(organization=self.org, user=self.u2)
        OrganizationAccess.objects.create(organization=self.other_org, user=self.outsider)
        self.p1 = Project.objects.create(organization=self.org, name='Proyecto 1')
        self.p2 = Project.objects.create(organization=self.org, name='Proyecto 2')
        self.client.login(username='admin', password='password123')

    def test_page_lists_projects_and_members(self):
        ProjectUserAccess.objects.create(user=self.u1, project=self.p1)
        r = self.client.get(reverse('superadmin_proyectos'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Proyecto 1')
        self.assertContains(r, 'Proyecto 2')
        self.assertContains(r, 'Org A')
        data = r.context['projects_data']
        org_a = [o for o in data if o['name'] == 'Org A'][0]
        self.assertEqual(len(org_a['projects']), 2)
        p1 = [p for p in org_a['projects'] if p['name'] == 'Proyecto 1'][0]
        self.assertEqual(p1['member_ids'], [self.u1.id])
        self.assertEqual({m['id'] for m in p1['eligible']}, {self.u1.id, self.u2.id})

    def test_non_superuser_forbidden(self):
        self.client.logout()
        self.client.login(username='uno', password='password123')
        self.assertEqual(self.client.get(reverse('superadmin_proyectos')).status_code, 403)

    def test_grant_and_revoke_project_access(self):
        ProjectUserAccess.objects.create(user=self.u1, project=self.p1)
        url = reverse('superadmin_accesos_proyecto', args=[self.p1.id])
        r = self.client.post(url, {'users': [self.u2.id]})
        self.assertRedirects(r, reverse('superadmin_proyectos') + f'#org-{self.org.id}',
                             fetch_redirect_response=False)
        self.assertEqual(
            set(ProjectUserAccess.objects.filter(project=self.p1).values_list('user_id', flat=True)),
            {self.u2.id},
        )

    def test_ineligible_user_is_ignored(self):
        url = reverse('superadmin_accesos_proyecto', args=[self.p1.id])
        self.client.post(url, {'users': [self.u1.id, self.outsider.id]})
        self.assertEqual(
            set(ProjectUserAccess.objects.filter(project=self.p1).values_list('user_id', flat=True)),
            {self.u1.id},
        )

    def test_shared_org_user_is_eligible(self):
        ProjectOrganizationAccess.objects.create(project=self.p1, organization=self.other_org)
        url = reverse('superadmin_accesos_proyecto', args=[self.p1.id])
        self.client.post(url, {'users': [self.outsider.id]})
        self.assertTrue(ProjectUserAccess.objects.filter(project=self.p1, user=self.outsider).exists())
        r = self.client.get(reverse('superadmin_proyectos'))
        org_a = [o for o in r.context['projects_data'] if o['name'] == 'Org A'][0]
        p1 = [p for p in org_a['projects'] if p['id'] == self.p1.id][0]
        self.assertEqual(p1['outside_count'], 1)

    def test_matrix_updates_all_pairs(self):
        ProjectUserAccess.objects.create(user=self.u1, project=self.p1)
        url = reverse('superadmin_matriz_accesos_proyectos', args=[self.org.id])
        r = self.client.post(url, {'access': [
            f'{self.p1.id}:{self.u2.id}',
            f'{self.p2.id}:{self.u1.id}',
            f'{self.p2.id}:{self.u2.id}',
            f'{self.p1.id}:{self.outsider.id}',   # no es miembro: se ignora
            'basura',
        ]})
        self.assertRedirects(r, reverse('superadmin_proyectos') + f'#org-{self.org.id}',
                             fetch_redirect_response=False)
        pairs = set(ProjectUserAccess.objects.values_list('project_id', 'user_id'))
        self.assertEqual(pairs, {
            (self.p1.id, self.u2.id),
            (self.p2.id, self.u1.id),
            (self.p2.id, self.u2.id),
        })

    def test_matrix_preserves_shared_org_access(self):
        ProjectOrganizationAccess.objects.create(project=self.p1, organization=self.other_org)
        ProjectUserAccess.objects.create(user=self.outsider, project=self.p1)
        url = reverse('superadmin_matriz_accesos_proyectos', args=[self.org.id])
        self.client.post(url, {'access': [f'{self.p1.id}:{self.u1.id}']})
        self.assertTrue(ProjectUserAccess.objects.filter(project=self.p1, user=self.outsider).exists())
        self.assertTrue(ProjectUserAccess.objects.filter(project=self.p1, user=self.u1).exists())

    def test_get_requests_redirect(self):
        self.assertRedirects(
            self.client.get(reverse('superadmin_accesos_proyecto', args=[self.p1.id])),
            reverse('superadmin_proyectos'), fetch_redirect_response=False)
        self.assertRedirects(
            self.client.get(reverse('superadmin_matriz_accesos_proyectos', args=[self.org.id])),
            reverse('superadmin_proyectos'), fetch_redirect_response=False)

    def test_dashboard_and_org_page_still_work(self):
        self.assertEqual(self.client.get(reverse('superadmin_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('superadmin_organizaciones')).status_code, 200)


class SuperadminCostCenterTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin_cc', 'acc@test.com', 'password123')
        self.regular_user = User.objects.create_user('user_cc', 'ucc@test.com', 'password123')
        self.org_a = Organization.objects.create(name='Empresa Alfa')
        self.org_b = Organization.objects.create(name='Empresa Beta')
        self.account_a = Account.objects.create(
            organization=self.org_a, currency=Account.CURRENCY_BS, name='Cuenta Alfa'
        )
        self.client.login(username='admin_cc', password='password123')

    def test_solo_superadmin_puede_acceder_a_centros_costo(self):
        url = reverse('superadmin_centros_costo')
        self.client.logout()
        anon_resp = self.client.get(url)
        self.assertEqual(anon_resp.status_code, 302)

        self.client.login(username='user_cc', password='password123')
        user_resp = self.client.get(url)
        self.assertEqual(user_resp.status_code, 403)

        self.client.login(username='admin_cc', password='password123')
        admin_resp = self.client.get(url)
        self.assertEqual(admin_resp.status_code, 200)
        self.assertContains(admin_resp, 'Centros de Costo')
        self.assertContains(admin_resp, 'Empresa Alfa')
        self.assertContains(admin_resp, 'Empresa Beta')

    def test_enlaces_navegacion_en_dashboard_y_organizaciones(self):
        cc_url = reverse('superadmin_centros_costo')
        dash_resp = self.client.get(reverse('superadmin_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, cc_url)

        orgs_resp = self.client.get(reverse('superadmin_organizaciones'))
        self.assertEqual(orgs_resp.status_code, 200)
        self.assertContains(orgs_resp, f'{cc_url}#org-{self.org_a.id}')

    def test_crear_y_validar_unicidad_por_organizacion(self):
        create_url = reverse('superadmin_crear_centro_costo')
        resp = self.client.post(create_url, {
            'organization': self.org_a.id,
            'code': '  CC-01  ',
            'name': '  Operaciones  ',
        })
        self.assertRedirects(
            resp,
            reverse('superadmin_centros_costo') + f'#org-{self.org_a.id}',
            fetch_redirect_response=False,
        )
        cc = CostCenter.objects.get(organization=self.org_a)
        self.assertEqual(cc.code, 'CC-01')
        self.assertEqual(cc.name, 'Operaciones')

        # Código duplicado (case-insensitive) dentro de la misma organización: rechazado
        dup_resp = self.client.post(create_url, {
            'organization': self.org_a.id,
            'code': 'cc-01',
            'name': 'Otro nombre',
        })
        self.assertRedirects(
            dup_resp,
            reverse('superadmin_centros_costo') + f'#org-{self.org_a.id}',
            fetch_redirect_response=False,
        )
        self.assertEqual(CostCenter.objects.filter(organization=self.org_a).count(), 1)

        # Campos en blanco: rechazado
        blank_resp = self.client.post(create_url, {
            'organization': self.org_a.id,
            'code': '   ',
            'name': 'Nombre válido',
        })
        self.assertEqual(blank_resp.status_code, 302)
        self.assertEqual(CostCenter.objects.filter(organization=self.org_a).count(), 1)

        # Mismo código en otra organización: permitido
        other_resp = self.client.post(create_url, {
            'organization': self.org_b.id,
            'code': 'CC-01',
            'name': 'Operaciones Beta',
        })
        self.assertRedirects(
            other_resp,
            reverse('superadmin_centros_costo') + f'#org-{self.org_b.id}',
            fetch_redirect_response=False,
        )
        self.assertTrue(CostCenter.objects.filter(organization=self.org_b, code='CC-01').exists())

    def test_editar_y_proteger_organizacion_con_transacciones(self):
        cc = CostCenter.objects.create(organization=self.org_a, code='CC-10', name='Logística')
        edit_url = reverse('superadmin_editar_centro_costo', args=[cc.id])

        # Sin transacciones: permite editar código, nombre y cambiar de organización
        resp = self.client.post(edit_url, {
            'organization': self.org_b.id,
            'code': 'CC-10B',
            'name': 'Logística Beta',
        })
        self.assertRedirects(
            resp,
            reverse('superadmin_centros_costo') + f'#org-{self.org_b.id}',
            fetch_redirect_response=False,
        )
        cc.refresh_from_db()
        self.assertEqual(cc.organization_id, self.org_b.id)
        self.assertEqual(cc.code, 'CC-10B')
        self.assertEqual(cc.name, 'Logística Beta')

        # Con transacción asociada en org_a: impide mover de org_a a org_b
        cc_org_a = CostCenter.objects.create(organization=self.org_a, code='CC-20', name='Nómina')
        Transaction.objects.create(
            organization=self.org_a,
            account=self.account_a,
            cost_center=cc_org_a,
            date=date(2026, 6, 1),
            description='Pago nómina',
            amount_bs=100,
            amount_usd=2,
            daily_rate=50,
        )
        blocked_resp = self.client.post(
            reverse('superadmin_editar_centro_costo', args=[cc_org_a.id]),
            {
                'organization': self.org_b.id,
                'code': 'CC-20',
                'name': 'Nómina Editada',
            },
        )
        self.assertEqual(blocked_resp.status_code, 302)
        cc_org_a.refresh_from_db()
        self.assertEqual(cc_org_a.organization_id, self.org_a.id)
        self.assertEqual(cc_org_a.name, 'Nómina')

        # Edición manteniendo org_a: funciona aunque tenga transacciones
        ok_resp = self.client.post(
            reverse('superadmin_editar_centro_costo', args=[cc_org_a.id]),
            {
                'organization': self.org_a.id,
                'code': 'CC-20-R',
                'name': 'Nómina Actualizada',
            },
        )
        self.assertRedirects(
            ok_resp,
            reverse('superadmin_centros_costo') + f'#org-{self.org_a.id}',
            fetch_redirect_response=False,
        )
        cc_org_a.refresh_from_db()
        self.assertEqual(cc_org_a.code, 'CC-20-R')
        self.assertEqual(cc_org_a.name, 'Nómina Actualizada')

    def test_eliminar_conserva_transacciones_con_set_null(self):
        cc = CostCenter.objects.create(organization=self.org_a, code='CC-DEL', name='Temporal')
        tx = Transaction.objects.create(
            organization=self.org_a,
            account=self.account_a,
            cost_center=cc,
            date=date(2026, 6, 2),
            description='Gasto temporal',
            amount_bs=-50,
            amount_usd=-1,
            daily_rate=50,
        )
        del_resp = self.client.post(reverse('superadmin_eliminar_centro_costo', args=[cc.id]))
        self.assertRedirects(
            del_resp,
            reverse('superadmin_centros_costo') + f'#org-{self.org_a.id}',
            fetch_redirect_response=False,
        )
        self.assertFalse(CostCenter.objects.filter(pk=cc.id).exists())
        tx.refresh_from_db()
        self.assertIsNone(tx.cost_center)

    def test_get_en_rutas_mutacion_redirige(self):
        cc = CostCenter.objects.create(organization=self.org_a, code='CC-GET', name='Prueba GET')
        list_url = reverse('superadmin_centros_costo')
        for url in (
            reverse('superadmin_crear_centro_costo'),
            reverse('superadmin_editar_centro_costo', args=[cc.id]),
            reverse('superadmin_eliminar_centro_costo', args=[cc.id]),
        ):
            self.assertRedirects(self.client.get(url), list_url, fetch_redirect_response=False)

    def test_compatibilidad_con_centros_y_transacciones_preexistentes(self):
        # Simula centros de costo ya existentes en BD antes de usar el panel superadmin
        cc_previo = CostCenter.objects.create(
            organization=self.org_a, code='PREV-01', name='Sede Principal'
        )
        tx1 = Transaction.objects.create(
            organization=self.org_a,
            account=self.account_a,
            cost_center=cc_previo,
            date=date(2026, 5, 10),
            description='Gasto previo 1',
            amount_bs=-120,
            amount_usd=-3,
            daily_rate=40,
        )
        tx2 = Transaction.objects.create(
            organization=self.org_a,
            account=self.account_a,
            cost_center=cc_previo,
            date=date(2026, 5, 11),
            description='Gasto previo 2',
            amount_bs=-80,
            amount_usd=-2,
            daily_rate=40,
        )

        # 1. El listado superadmin muestra el centro preexistente con su conteo exacto de transacciones
        list_resp = self.client.get(reverse('superadmin_centros_costo'))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, 'PREV-01')
        self.assertContains(list_resp, 'Sede Principal')
        self.assertContains(list_resp, f'data-cc-edit="{cc_previo.id}"')
        self.assertContains(list_resp, 'data-cc-tx="2"')

        # 2. Al editarlo, conserva intacto el PK y las asociaciones existentes de transacciones
        self.client.post(
            reverse('superadmin_editar_centro_costo', args=[cc_previo.id]),
            {
                'organization': self.org_a.id,
                'code': 'PREV-01A',
                'name': 'Sede Central',
            },
        )
        tx1.refresh_from_db()
        tx2.refresh_from_db()
        self.assertEqual(tx1.cost_center_id, cc_previo.id)
        self.assertEqual(tx2.cost_center_id, cc_previo.id)
        self.assertEqual(str(tx1.cost_center), 'PREV-01A - Sede Central')

        # 3. Las transacciones siguen visibles y filtrables por ese centro en la org
        OrganizationAccess.objects.create(organization=self.org_a, user=self.regular_user)
        org_client = Client()
        org_client.force_login(self.regular_user)
        session = org_client.session
        session['org_id'] = self.org_a.id
        session.save()

        tx_list_resp = org_client.get(
            reverse('lista_transacciones'),
            {'cost_center': cc_previo.id},
        )
        self.assertEqual(tx_list_resp.status_code, 200)
        self.assertContains(tx_list_resp, 'Gasto previo 1')
        self.assertContains(tx_list_resp, 'Gasto previo 2')
        self.assertContains(tx_list_resp, 'PREV-01A - Sede Central')
