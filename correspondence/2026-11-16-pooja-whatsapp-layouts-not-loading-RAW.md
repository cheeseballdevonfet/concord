# Pooja, WhatsApp group - layouts, grids and dashboard not loading

Source: WhatsApp screenshots, transcribed by Claude on 2026-11-16, shared by
Tanish. The screenshots show times but no date, and no address bar. Nothing
was sent by the platform.

## The messages, verbatim

> **Pooja Shedge**, 1:16 pm (screenshot: Business Closure, July 2026): Hi @TANISH , upload layouts are not present. Should I add the my Excel, and then that layout will become the default layout?
>
> **Pooja Shedge**, 1:23 pm (screenshot: Rate Grids, October 2026): Cannot add the grids
>
> **Pooja Shedge**, 1:37 pm (screenshot: Dashboard, October 2026): @Srinivas Mahindrakar please check

## What the screenshots show

Signed in as "System Admin", role Admin. Every panel carries the same error:
"Authentication credentials were not provided." - Upload layouts ("The upload
layouts did not load"), Rate Grids ("The grid catalog did not load"), and the
Dashboard ("Could not load the dashboard"). Source template reads "No active
templates".

## Read (checked against the code, 2026-11-16)

Nothing is missing: the server refused every call as not signed in, so no
panel could load. The header still shows a name because the app keeps the
user from the login response (`frontend/src/api/auth.tsx`); nothing signs
the screen out when a later call is refused.

Two ways to reach exactly this screen:

1. THE NEW SERVER OVER PLAIN HTTP (most likely: no user called "System
   Admin" is in our code or records, and she tagged Srinivas). Measured on
   the `mysql-copy` settings: with DATABASE_URL set and no CONCORD_PUBLIC_HOST,
   DEBUG is off, the session cookie is HTTPS-only and nothing redirects to
   HTTPS. Over http:// the browser drops the cookie, the login call still
   returns the user, and every call after it is refused. With the guide's
   setup (public host + TLS proxy) plain HTTP redirects to HTTPS instead.
   That server's database is also empty until the data move: no layouts,
   grids or partners yet.
2. The current Concord with a session past its 10 hours, in a tab left open.
   Signing out and in again clears it.

Live Concord checked 2026-11-16: health 200, build 5d1eb4c.
Not known: which address she opened, and whether it is http or https.
