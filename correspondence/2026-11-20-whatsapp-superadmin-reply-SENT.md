# WhatsApp to Srinivas (group) - the super admin - SENT

> **STATUS: SENT by Tanish, 2026-11-20 (his word in chat: "super reply
> mail sent"; no screenshot, so the wording as sent is not confirmed).
> The platform sent nothing.**
>
> **What each line rests on:** `2026-11-20-srinivas-whatsapp-superadmin-RAW.md`.
> `/admin/` is Django's admin site; the user pages there are writable for a
> superuser (pinned by `tests_admin_lockdown`); `createsuperuser` is Django's
> own command; the role field is under "Concord" on a user's page
> (`backend/core/admin.py`). NOT tried on production.
>
> It asks nothing, so no ask_check.

## The message

@Srinivas, no query needed. Concord has an admin side for exactly this.

Once, on the server, from backend/:

python manage.py createsuperuser

Then open the production address with /admin/ at the end and sign in with that login. Under Users you can add logins, set each one's role (Admin, Operations, Finance, Viewer), reset passwords and switch logins on or off.

Two notes: a new login is a Viewer until you set its role on its page, under "Concord". And for Pooja, open her login there and set the role to Admin.
