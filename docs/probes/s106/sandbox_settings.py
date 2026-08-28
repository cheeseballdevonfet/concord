"""Django settings for a probe that must WRITE, pointed at a SANDBOX copy.

WHY THIS FILE EXISTS. book_load_loss_probe.py has to actually load a next
month's book and run the documented recovery command to find out what
survives - reading the source cannot answer it (that is how three claims
went wrong on 2026-08-28). Writing means it must never, under any
circumstance, touch backend/db.sqlite3.

A settings module is used instead of mutating `settings.DATABASES` after
`django.setup()`. That was tried first and SILENTLY DID NOT WORK: Django
caches the resolved handler settings AND the already-created connection
object, so the override printed correctly while every query still went to
the real book. A probe that thinks it is on a sandbox and is not is worse
than no probe. Here the path is fixed before Django ever reads it, and the
probe re-asserts the live connection's own path afterwards.

CONCORD_SANDBOX_DB must name an existing file. It is never defaulted: a
missing value fails loudly rather than falling back to the developer's
database - the same rule settings.py applies to an empty DATABASE_URL.
"""
import os

from concord.settings import *  # noqa: F401,F403

_SANDBOX_DB = (os.environ.get('CONCORD_SANDBOX_DB') or '').strip()
if not _SANDBOX_DB:
    raise RuntimeError(
        'CONCORD_SANDBOX_DB is unset or empty. This settings module exists '
        'ONLY to point a writing probe at a throwaway copy; it never falls '
        'back to backend/db.sqlite3.')
if not os.path.isfile(_SANDBOX_DB):
    raise RuntimeError('CONCORD_SANDBOX_DB does not name an existing file: '
                       '%s' % _SANDBOX_DB)

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': _SANDBOX_DB,
    }
}
