# Simple order

Simple web site to manage orders without handling payment.

Features:

* Management of customers, products and deliveries (delivery dates).
* Orders: products ordered by a customer for a delivery, with an invoice page (printable).
* Delivery summary (total quantity of each product) and delivery details (orders of the delivery).
* Django admin for superusers.

The data is stored in a SQLite database (`/opt/simple-order/data/private/db.sqlite3`).

## OS dependencies

The site is designed for Debian 13 (Trixie) or later (Python 3.13 or later is required).

* git
* nginx
* ssl-cert (self-signed certificate used by default)
* python3
* python3-venv
* uwsgi
* uwsgi-plugin-python3
* fail2ban (recommended, protects the login forms against brute force)
* logrotate (recommended, rotates the log files)

``` bash
apt install --no-install-recommends git nginx ssl-cert python3 python3-venv uwsgi uwsgi-plugin-python3 fail2ban logrotate
```

## Installation on Debian/Ubuntu

### First initialization

``` bash
mkdir -p /opt/simple-order
cd /opt/simple-order
git clone --recursive https://github.com/sdiemer/simple-order.git repo
bash /opt/simple-order/repo/deployment/setup.sh
```

The setup script must be run as root. It:

* creates the `simple-order` system user;
* installs the Python package in a virtual env (`/opt/simple-order/venv`);
* generates the settings file `/opt/simple-order/data/private/settings_override.py` with a random `SECRET_KEY` (if not already defined);
* backs up the database and applies the database migrations;
* configures Nginx, fail2ban and logrotate;
* installs and starts the `simple-order` systemd service.

### Update

``` bash
simple-order-control update
```

This runs the setup script again (`bash /opt/simple-order/repo/deployment/setup.sh` can also be used): the repository is reset to `origin/main`, the Python dependencies are upgraded, the database is backed up and migrated and the service is restarted.

### Superuser account creation

``` bash
simple-order-control manage createsuperuser --username admin
```

Other users can then be added in the Django admin (`/admin/`). All logged in users can manage the orders, customers, products and deliveries; superusers can also access the Django admin.

## Configuration

The settings are defined in `/opt/simple-order/data/private/settings_override.py` (Python file, overriding the defaults of `simple_order/settings.py`). The service reloads automatically when this file is modified.

### Domain

``` python
SITE_DOMAIN = 'orders.example.com'
```

This domain is used as Nginx `server_name` and as Django `ALLOWED_HOSTS` (requests with another host are refused). The setup script adds `SITE_DOMAIN = 'simple-order'` if it is not defined. Run the setup script again after changing the domain to update the Nginx configuration.

### Site information

``` python
SO_SITE_TITLE = 'My orders'
SO_OWNER_NAME = 'Owner name'  # Displayed on invoices
SO_OWNER_ADDRESS = 'Owner address'  # Displayed on invoices
```

### Emails

Errors are sent to the addresses of the `ADMINS` setting, using the SMTP server on `localhost:25` by default:

``` python
ADMINS = ['admin@example.com']
DEFAULT_FROM_EMAIL = 'simple-order@example.com'
```

To use another SMTP server, define the `MAILERS` setting (see the example in `simple_order/settings.py`).

### TLS certificate

The self-signed certificate of the `ssl-cert` package is used by default (configured in `/etc/nginx/conf.d/ssl.conf`, which is created by the setup script only if it does not exist). To use another certificate, edit this file. For Let's Encrypt, the HTTP server serves `/.well-known/acme-challenge` from `/var/www/letsencrypt` (webroot mode).

HSTS is disabled by default because browsers do not allow to bypass certificate errors on HSTS sites. With a valid certificate, it can be enabled with:

``` python
SECURE_HSTS_SECONDS = 365 * 24 * 3600
```

## Administration

The service can be managed with systemd (`systemctl start|stop|restart|reload simple-order`) or with the control script (as root):

``` bash
simple-order-control start|stop|restart|reload
simple-order-control update
simple-order-control manage <django command>  # For example: simple-order-control manage check --deploy
```

### Database backup

``` bash
simple-order-control manage dump
```

The database file is copied in `/opt/simple-order/data/private/dbdumps` (the 5 most recent copies are kept, this can be changed with `--max-dumps`). A backup is also made by the setup script before the database migrations.

### Log files

The log files are in `/opt/simple-order/data/tmp`:

* `uwsgi.log`: uWSGI server;
* `django.log`: Django messages and errors;
* `auth.log`: login attempts (read by fail2ban).

They are rotated weekly by logrotate (8 archives kept).

### Brute force protection

Fail2ban bans for 1 hour the IP addresses with 5 failed logins within 10 minutes (on the site login form or on the Django admin login form). To see the banned addresses:

``` bash
fail2ban-client status simple-order
```

## Development

Docker and make are required. The source code is mounted in the container.

``` bash
make build           # Build the Docker image
make run             # Run the site on https://localhost:8600 (a development settings file is created in data/private)
make test            # Run unit tests
make lint            # Check code style (ruff)
make typing          # Check typing (mypy)
make deadcode        # Search unused code (vulture)
make check_deploy    # Run the Django deployment checks
make audit           # Check dependencies for known vulnerabilities (pip-audit)
make shell           # Open a shell in the container
make django_shell    # Open a Django shell in the container
```

## License

This project is licensed under the terms of the GNU Lesser General Public License v3.0 (see `LICENSE`).
