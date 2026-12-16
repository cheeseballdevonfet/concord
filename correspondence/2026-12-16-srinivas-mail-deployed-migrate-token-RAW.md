# 2026-12-16 5:05 pm - Srinivas Mahindrakar to Tanish (cc Pooja, Rashi, Deepak) (mail, screenshot)

Reply on Tanish's 2026-12-14 8:30 am mail. Shared by Tanish as a
screenshot.

## His words (verbatim)

Hello Tanish,

Updated on deployed on production.
1. Migration -
   sudo python3 manage.py migrate
   python3: can't open file '/var/www/concord.beyondsure.in/public_html/manage.py': [Errno 2] No such file or directory
2. Where need to set the BEYOND_API_TOKEN Any file?

## Reading (checked in their repository at e498cde)

- manage.py is at backend/manage.py; he ran it from the repository root.
- Run with sudo, the environment (DATABASE_URL) is usually dropped, and
  settings then fall back to a local SQLite file: migrate would not
  touch MySQL.
- BEYOND_API_TOKEN is read from the environment, or from the file named
  by BEYOND_API_TOKEN_FILE (default client_data/beyond_api_token.txt in
  the repository root, gitignored) - core/beyond_leads.py token(). The
  handover guide (docs/handover/MYSQL_AND_AWS.md section 3) lists it
  with the other settings. He sent the token himself on 2026-12-11.
- A token file under public_html could be web-readable, so the reply
  points to the environment variable, or a file outside public_html.
