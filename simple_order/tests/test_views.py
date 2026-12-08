import datetime

from django.conf import settings
from django.core import mail
from django.test import override_settings, TestCase

from simple_order.base import models
from simple_order.tests.utils import create_users, PASSWORD


class AuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_users()

    def test_login_page(self):
        response = self.client.get('/login/')
        self.assertEqual(response.status_code, 200)

    def test_login_valid(self):
        response = self.client.post('/login/', {'username': 'user', 'password': PASSWORD})
        self.assertRedirects(response, '/', fetch_redirect_response=False)

    def test_login_invalid(self):
        response = self.client.post('/login/', {'username': 'user', 'password': 'wrong'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_logout_requires_post(self):
        self.client.login(username='user', password=PASSWORD)
        response = self.client.get('/logout/')
        self.assertEqual(response.status_code, 405)

    def test_logout(self):
        self.client.login(username='user', password=PASSWORD)
        response = self.client.post('/logout/')
        self.assertRedirects(response, '/login/', fetch_redirect_response=False)
        response = self.client.get('/commandes/')
        self.assertEqual(response.status_code, 302)

    def test_logout_form_in_menu(self):
        self.client.login(username='user', password=PASSWORD)
        response = self.client.get('/commandes/')
        self.assertContains(response, '<form method="post" action="/logout/">')

    def test_password_views_not_available(self):
        for url in ('/password_reset/', '/password_change/'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_unknown_host_refused(self):
        response = self.client.get('/login/', headers={'host': 'evil.example'})
        self.assertEqual(response.status_code, 400)


class AccessControlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_users()

    def test_anonymous_redirected_to_login(self):
        for url in (
            '/commandes/', '/commandes/ajouter/', '/clients/', '/clients/ajouter/',
            '/produits/', '/produits/ajouter/', '/livraisons/', '/livraisons/ajouter/',
            '/livraisons/1/', '/livraisons/1/recapitulatif/', '/livraisons/1/details/',
            '/commandes/1/', '/commandes/1/facture/',
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response['Location'].startswith('/login/?next='))

    def test_admin_requires_superuser(self):
        self.client.login(username='user', password=PASSWORD)
        self.assertEqual(self.client.get('/admin/').status_code, 302)
        self.client.login(username='admin', password=PASSWORD)
        self.assertEqual(self.client.get('/admin/').status_code, 200)

    def test_admin_menu_entry(self):
        self.client.login(username='user', password=PASSWORD)
        self.assertNotContains(self.client.get('/commandes/'), 'href="/admin/"')
        self.client.login(username='admin', password=PASSWORD)
        self.assertContains(self.client.get('/commandes/'), 'href="/admin/"')

    def test_get_ip(self):
        response = self.client.get('/get_ip/', REMOTE_ADDR='203.0.113.5')
        self.assertEqual(response.content, b'203.0.113.5')

    def test_clickjacking_protection(self):
        response = self.client.get('/login/')
        self.assertEqual(response['X-Frame-Options'], 'DENY')


class OrdersTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_users()
        cls.customer = models.Customer.objects.create(name='Customer', phone='0102030405')
        cls.bread = models.Product.objects.create(label='Bread', price=1.1)
        cls.cake = models.Product.objects.create(label='Cake', price=2.2)
        cls.delivery = models.Delivery.objects.create(delivery_date=datetime.date(2026, 12, 8))

    def setUp(self):
        self.client.login(username='user', password=PASSWORD)

    def test_pages(self):
        for url in (
            '/commandes/', '/commandes/ajouter/', '/clients/', f'/clients/{self.customer.id}/',
            '/produits/', f'/produits/{self.bread.id}/', '/livraisons/', f'/livraisons/{self.delivery.id}/',
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_add_customer(self):
        response = self.client.post('/clients/ajouter/', {'name': 'Other', 'address': '', 'phone': ''})
        self.assertRedirects(response, '/clients/', fetch_redirect_response=False)
        self.assertTrue(models.Customer.objects.filter(name='Other').exists())

    def test_add_customer_invalid_phone(self):
        response = self.client.post('/clients/ajouter/', {'name': 'Other', 'address': '', 'phone': 'abc'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(models.Customer.objects.filter(name='Other').exists())

    def test_delete_product(self):
        product = models.Product.objects.create(label='Other', price=1)
        response = self.client.delete(f'/produits/{product.id}/')
        self.assertEqual(response.status_code, 302)
        self.assertFalse(models.Product.objects.filter(id=product.id).exists())

    def test_order(self):
        # Creation
        response = self.client.post('/commandes/ajouter/', {
            'customer': self.customer.id,
            'delivery': self.delivery.id,
            f'product-{self.bread.id}': 3,
            f'product-{self.cake.id}': 0,
        })
        self.assertRedirects(response, '/commandes/', fetch_redirect_response=False)
        order = models.Order.objects.get()
        self.assertEqual(
            list(order.orderedproduct_set.values_list('product_id', 'quantity')),
            [(self.bread.id, 3)])
        self.assertEqual(order.total_price(), 3.3)
        # Modification
        response = self.client.post(f'/commandes/{order.id}/', {
            'customer': self.customer.id,
            'delivery': self.delivery.id,
            f'product-{self.bread.id}': 0,
            f'product-{self.cake.id}': 1,
        })
        self.assertRedirects(response, '/commandes/', fetch_redirect_response=False)
        self.assertEqual(
            list(order.orderedproduct_set.values_list('product_id', 'quantity')),
            [(self.cake.id, 1)])
        # Pages using the order
        self.assertContains(self.client.get(f'/commandes/{order.id}/facture/'), 'Customer')
        self.assertContains(self.client.get(f'/livraisons/{self.delivery.id}/details/'), 'Customer')
        self.assertContains(self.client.get('/commandes/?date=2026-12-08'), 'Customer')

    def test_delivery_summary(self):
        for quantity in (1, 2):
            customer = models.Customer.objects.create(name=f'Customer {quantity}')
            order = models.Order.objects.create(customer=customer, delivery=self.delivery)
            models.OrderedProduct.objects.create(order=order, product=self.bread, quantity=quantity)
        response = self.client.get(f'/livraisons/{self.delivery.id}/recapitulatif/')
        self.assertEqual(response.context['ordered']['Bread']['quantity'], 3)
        # Total rounded to avoid float imprecision
        self.assertEqual(response.context['total'], 3.3)
        self.assertEqual(self.delivery.total_price(), 3.3)


@override_settings(ROOT_URLCONF='simple_order.tests.urls')
class ErrorReportingTests(TestCase):
    def test_single_email_for_server_error(self):
        # The error is logged by "django.request" and propagated to the "django" logger
        # which sends the email (assertLogs is not used because it disables propagation).
        self.client.raise_request_exception = False
        response = self.client.get('/tests-error/')
        self.assertEqual(response.status_code, 500)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, list(settings.ADMINS))

    def test_no_email_for_unknown_host(self):
        # Bots scanning IP addresses must not trigger an email for each request,
        # the error is only written in the log file.
        response = self.client.get('/login/', headers={'host': '203.0.113.1'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(mail.outbox, [])
        log_content = (settings.TMP_DIR / 'django.log').read_text()
        self.assertIn("Invalid HTTP_HOST header: '203.0.113.1'", log_content)
