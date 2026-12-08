import io
import os
from pathlib import Path
import shutil
import tempfile
import warnings

from django.core.management import call_command
from django.test import override_settings, SimpleTestCase


class DumpCommandTests(SimpleTestCase):
    def setUp(self):
        self.private_dir = Path(tempfile.mkdtemp(prefix='simple-order-tests-dump-'))
        self.addCleanup(shutil.rmtree, self.private_dir)
        self.db_path = self.private_dir / 'db.sqlite3'
        self.db_path.write_bytes(b'database content')
        self.dumps_dir = self.private_dir / 'dbdumps'

    def _call_dump(self, *args):
        databases = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': self.db_path}}
        with warnings.catch_warnings():
            # Warning about the override of DATABASES (only read by the command)
            warnings.simplefilter('ignore')
            with override_settings(PRIVATE_DIR=self.private_dir, DATABASES=databases):
                call_command('dump', *args, stdout=io.StringIO())

    def test_dump(self):
        self._call_dump()
        dumps = list(self.dumps_dir.iterdir())
        self.assertEqual(len(dumps), 1)
        self.assertEqual(dumps[0].read_bytes(), b'database content')

    def test_old_dumps_removed(self):
        self.dumps_dir.mkdir()
        for index in range(5):
            path = self.dumps_dir / f'2020-01-0{index + 1}_00-00-00.sqlite3'
            path.write_bytes(b'old')
            os.utime(path, (index, index))
        self._call_dump('--max-dumps', '3')
        names = sorted(path.name for path in self.dumps_dir.iterdir())
        # The 3 oldest dumps are removed (the new dump is counted)
        self.assertEqual(len(names), 3)
        self.assertEqual(names[:2], ['2020-01-04_00-00-00.sqlite3', '2020-01-05_00-00-00.sqlite3'])

    def test_no_database_file(self):
        self.db_path.unlink()
        self._call_dump()
        self.assertFalse(self.dumps_dir.exists())
