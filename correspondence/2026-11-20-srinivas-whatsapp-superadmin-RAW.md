# Srinivas, WhatsApp group, 2026-11-20 3:53 pm - a super admin, not a query

Source: WhatsApp screenshot, transcribed by Claude on 2026-11-20, shared by
Tanish ("tf dis mean?"). Nothing was sent by the platform.

## The messages

Tanish's how-to message went at 3:40 pm
(`2026-11-20-whatsapp-production-how-to-upload-SENT.md`), opening "Hi Team"
and without the numbering.

> **Srinivas Mahindrakar**, 3:53 pm: @TANISH Writing the query allow a superadmin to. Manage the role and permissions from admin side

## Read (checked against the code, 2026-11-20)

The sentence is broken, so this is a reading, not a quotation: he does not
want to write a query for each role change; he wants a super admin who
manages roles and permissions from an admin screen.

Concord has that: Django's admin site at `/admin/`
(`backend/concord/urls.py`). `ConcordUserAdmin` (`backend/core/admin.py`) is
deliberately writable - add a login, set its role, reset its password, switch
it on or off - and `tests_admin_lockdown.test_user_admin_left_writable_
pending_decision` pins that. It needs a superuser, made once with
`python manage.py createsuperuser`. A login added there is a Viewer until
its role is set on its page.

The app's own Users screen (Admin role) can switch logins on or off and
change roles, but cannot add one.
