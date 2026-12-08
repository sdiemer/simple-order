from django.contrib.auth.models import User

PASSWORD = 'correct horse battery staple'


def create_users():
    """
    Create a superuser ("admin") and a regular user ("user") with the same password.
    """
    User.objects.create_superuser('admin', password=PASSWORD)
    User.objects.create_user('user', password=PASSWORD)
