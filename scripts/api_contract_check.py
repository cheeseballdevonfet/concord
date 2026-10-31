r"""api_contract_check - does an API from IT match what Concord needs?

Run it the day a test link arrives. It prints what is missing or malformed, by
field and count, and never prints a value. It writes nothing and touches no
database. The contract itself is core/api_contract.py.

USAGE:
    python scripts\api_contract_check.py --api policy --file response.json
    python scripts\api_contract_check.py --api policy --url https://... --key-env POLICY_API_KEY
    python scripts\api_contract_check.py --api partner --file client_data\partner_api_<date>\all_pages.json --merged

--api       policy | product | employee | partner
--merged    the file was joined from every page, so it has no paging block
--key-env   the NAME of the environment variable holding the key; a key is
            never typed on the command line
--key-header  the header it goes in, once IT says (default X-API-Key)

Exit 0 = ready, 1 = problems found, 2 = could not read the input.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'backend'))

from core import api_contract                              # noqa: E402

USER_AGENT = 'Concord-partner-sync/1.0'


def fetcher(key, header):
    def fetch(url, with_key):
        request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
        if with_key and key:
            request.add_header(header, key)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as exc:
            return exc.code, None
        except (urllib.error.URLError, ValueError):
            return 'no answer', None
    return fetch


def report(api, count, findings):
    print('API CHECK: %s - %d records' % (api_contract.CONTRACT[api]['label'], count))
    for level, sentence in findings:
        print('  %s  %s' % (level, sentence))
    failed = sum(1 for level, _ in findings if level == api_contract.FAIL)
    if failed:
        print('NOT READY: %d problems. Send this list to IT.' % failed)
        return 1
    print('READY: every field Concord needs is there and readable.')
    return 0


def main():
    ap = argparse.ArgumentParser(description='check an API against the contract')
    ap.add_argument('--api', required=True, choices=sorted(api_contract.CONTRACT))
    ap.add_argument('--file', default='')
    ap.add_argument('--url', default='')
    ap.add_argument('--merged', action='store_true')
    ap.add_argument('--key-env', default='')
    ap.add_argument('--key-header', default='X-API-Key')
    opts = ap.parse_args()

    if bool(opts.file) == bool(opts.url):
        print('REFUSED: give exactly one of --file or --url.')
        return 2
    if opts.url:
        key = os.environ.get(opts.key_env, '') if opts.key_env else ''
        if opts.key_env and not key:
            print('REFUSED: the variable %s is not set.' % opts.key_env)
            return 2
        count, findings = api_contract.check_link(
            opts.api, fetcher(key, opts.key_header), opts.url)
        return report(opts.api, count, findings)
    try:
        with open(opts.file, 'r', encoding='utf-8') as fh:
            payload = json.load(fh)
    except (OSError, ValueError) as exc:
        print('REFUSED: cannot read the file: %s' % type(exc).__name__)
        return 2
    count, findings = api_contract.check_payload(opts.api, payload,
                                                 merged=opts.merged)
    return report(opts.api, count, findings)


if __name__ == '__main__':
    sys.exit(main())
