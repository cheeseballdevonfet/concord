r"""partner_api_pull - fetch the partner (vendor) list from the client's API
into a local file. READS the API; writes ONE folder under client_data/
(gitignored, real data); touches no database.

WHY IT EXISTS. D-67: the partner API is the source of truth for partner
details. The pull used to be Tanish's own act each time; on 2026-10-07 he
delegated it for good ("do the API pull thing pls dont bother me ever again
on that"). This is that act as one command, so it is done the same way
every time and leaves the same evidence.

WHAT IT DOES. Walks GET /api/vendors/list?page=1..last (the envelope and
its pagination are recorded in docs/PARTNER_DETAILS_API.md), checks every
page answered `status: true` and that the record count equals the total the
API states, and writes:
    client_data/partner_api_<date>/page<N>.json     as received
    client_data/partner_api_<date>/all_pages.json   {"status", "response"}
`all_pages.json` is the file scripts/partner_api_sync.py stages.

AUTH. Since 2026-08-07 the endpoint answers with no cookies. If it starts
asking for a login again this command says so and stops - it never takes a
password or a cookie.

USAGE:
    python scripts\partner_api_pull.py                 # today's folder
    python scripts\partner_api_pull.py --date 2026-11-03
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'https://www.insurance.beyondsure.in/api/vendors/list?page=%d'
MAX_PAGES = 60


def fetch(page):
    # 2026-10-26: the server began refusing Python's default user-agent
    # ("Python-urllib/3.12" -> 403) while a named one gets 200 with no
    # login. Name the client; it carries no credential.
    req = urllib.request.Request(URL % page,
                                 headers={'Accept': 'application/json',
                                          'User-Agent': 'Concord-partner-sync/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        raise SystemExit('REFUSED by the API: page %d answered HTTP %s. If it '
                         'now wants a login, the pull needs a new access '
                         'route from the client - nothing was written.'
                         % (page, exc.code))
    try:
        body = json.loads(raw.decode('utf-8'))
    except ValueError:
        raise SystemExit('page %d is not JSON (a login page?) - nothing '
                         'usable; stop and look at it.' % page)
    if body.get('status') is not True or not isinstance(
            body.get('response'), list):
        raise SystemExit('page %d: status %r, message %r - stopped.'
                         % (page, body.get('status'), body.get('message')))
    return raw, body


def main():
    ap = argparse.ArgumentParser(description='pull the partner API')
    ap.add_argument('--date', default=date.today().isoformat())
    opts = ap.parse_args()
    out = os.path.join(ROOT, 'client_data', 'partner_api_%s' % opts.date)
    os.makedirs(out, exist_ok=True)

    records, last, total, page = [], 1, None, 1
    while page <= last:
        raw, body = fetch(page)
        with open(os.path.join(out, 'page%d.json' % page), 'wb') as fh:
            fh.write(raw)
        records.extend(body['response'])
        pg = body.get('pagination') or {}
        last = min(int(pg.get('last_page') or 1), MAX_PAGES)
        total = pg.get('total', total)
        print('page %d of %d: %d record(s)' % (page, last,
                                               len(body['response'])))
        page += 1
    codes = [r.get('short_code') for r in records if isinstance(r, dict)]
    if total is not None and len(records) != int(total):
        raise SystemExit('the API says %s partners, %d were read - stopped; '
                         'the folder holds what came.' % (total, len(records)))
    if len(set(codes)) != len(codes):
        print('NOTE: %d short code(s) appear more than once.'
              % (len(codes) - len(set(codes))))
    target = os.path.join(out, 'all_pages.json')
    with open(target, 'w', encoding='ascii') as fh:
        json.dump({'status': True, 'response': records}, fh,
                  ensure_ascii=True)
    print('%d partner(s) -> %s' % (len(records), target))
    print('NEXT: python scripts\\partner_api_sync.py --file "%s" --actor '
          '<admin>   (dry run; add --apply)' % target)
    return 0


if __name__ == '__main__':
    sys.exit(main())
