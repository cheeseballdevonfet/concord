# Reply to Srinivas on "deployed on production" (migrate, token)

Status: SENT 2026-12-16 by Tanish (his word: "mail sent"). Reply-all on his 5:05 pm mail. No asks.

ask_check: run 2026-12-16, exit 2 - no numbered asks (none intended).

---

Hi Srinivas,

Thanks for deploying.

1. manage.py is in the backend folder:

   cd /var/www/concord.beyondsure.in/public_html/backend
   python3 manage.py migrate

   Run it as the app's user, with the app's Python and settings. With plain sudo the settings (DATABASE_URL) are usually dropped, and it then migrates a local file instead of MySQL. It should end with "Applying ..." lines or "No migrations to apply".

2. BEYOND_API_TOKEN is not in a file in the code. Set it where DATABASE_URL and CONCORD_SECRET_KEY are set for the app (for example the service's Environment= line), then restart. The value is the lead API token you shared on 11 Dec. Please do not put it in a file inside public_html. Only the Beyond leads tab on the Grid API screen needs it.

Thanks,
Tanish
