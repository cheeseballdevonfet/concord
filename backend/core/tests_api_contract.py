"""API-CONTRACT-CHECK-1: the checker that reads what IT hands us.

The contract lives in two places on purpose: as a table Srinivas reads and as
code. These tests pin the two together, pin the partner contract to what
vendor_sync actually reads, and prove each kind of defect is caught, with no
value ever appearing in a finding.

Fixtures are SYNTHETIC.
"""
import ast
import json
import os
import subprocess
import sys
import tempfile

from django.conf import settings
from django.test import SimpleTestCase

from core import api_contract as ac
from core import vendor_sync

ROOT = os.path.dirname(settings.BASE_DIR)
REPORT = os.path.join(ROOT, 'docs', 'BRD_PARTNER_INTEGRATION_FEASIBILITY.md')
SCRIPT = os.path.join(ROOT, 'scripts', 'api_contract_check.py')


def motor(**over):
    rec = {'lead_id': 'L1', 'policy_no': 'P1', 'status': 'Issued',
           'insurer_id': 'I1', 'product_id': 'PR1', 'partner_code': 'XLNC',
           'rm_code': 'XLNC-F0001', 'segment': 'Motor', 'plan_type': 'Fresh',
           'vehicle_type': 'Two Wheeler', 'net_premium': 1727, 'od_amount': 1727,
           'tp_amount': 0, 'gst_amount': 311, 'sum_insured': 98180, 'ppt': None,
           'customer_age': None, 'customer_name': 'Test Person',
           'issue_date': '2026-09-05', 'start_date': '2026-09-05',
           'end_date': '2027-09-04', 'updated_at': '2026-09-05T10:00:00Z'}
    rec.update(over)
    return rec


def employee(code, boss='', **over):
    rec = {'employee_code': code, 'name': 'Test', 'mobile': '', 'partner_code': 'X',
           'reports_to_code': boss, 'posp_id': '', 'active': True}
    rec.update(over)
    return rec


def envelope(rows):
    return {'status': True, 'message': 'ok', 'response': rows,
            'pagination': {'current_page': 1, 'per_page': 15, 'total': len(rows),
                           'last_page': 1}}


def fails(findings):
    return [s for level, s in findings if level == ac.FAIL]


class TheContractStaysTrue(SimpleTestCase):
    def test_the_report_lists_every_policy_product_and_employee_field(self):
        text = open(REPORT, encoding='ascii').read()
        for api in ('policy', 'product', 'employee'):
            for name in ac.CONTRACT[api]['fields']:
                self.assertIn('`%s`' % name, text, name)

    def test_the_partner_contract_covers_every_real_key_the_sync_reads(self):
        legacy = {'type', 'gst_registered', 'tds_basis'}
        needed = set(vendor_sync.PAYLOAD_KEYS) - legacy
        self.assertEqual(needed - set(ac.CONTRACT['partner']['fields']), set())

    def test_a_clean_record_of_each_api_passes(self):
        self.assertEqual(ac.check_records('policy', [motor()]), [])
        self.assertEqual(ac.check_records('employee', [
            employee('A'), employee('B', 'A')]), [])
        self.assertEqual(ac.check_records('product', [{
            'insurer_id': 'I1', 'insurer_name': 'Care', 'product_id': 'P1',
            'product_name': 'Care Supreme', 'segment': 'Health', 'active': True}]), [])


class EachDefectIsCaught(SimpleTestCase):
    def test_her_sample_without_od_tp_ppt_age_is_named(self):
        rec = motor()
        for name in ('od_amount', 'tp_amount', 'ppt', 'customer_age'):
            del rec[name]
        problems = fails(ac.check_records('policy', [rec]))
        for name in ('od_amount', 'tp_amount', 'ppt', 'customer_age'):
            self.assertTrue(any(p.startswith(name + ': missing') for p in problems), name)

    def test_a_field_is_needed_only_for_its_own_segment(self):
        health = motor(segment='Health', customer_age=44, vehicle_type=None,
                       od_amount=None, tp_amount=None)
        self.assertEqual(ac.check_records('policy', [health]), [])
        problems = fails(ac.check_records('policy', [motor(segment='HEALTH')]))
        self.assertEqual(len(problems), 1)
        self.assertIn('customer_age: empty', problems[0])
        problems = fails(ac.check_records('policy', [motor(segment='Life')]))
        self.assertIn('ppt: empty', problems[0])
        problems = fails(ac.check_records('policy', [motor(od_amount='')]))
        self.assertIn('od_amount: empty', problems[0])

    def test_a_policy_number_sent_as_a_number_or_with_a_marker_fails(self):
        self.assertIn('sent as a number', fails(ac.check_records(
            'policy', [motor(policy_no=6206707011000012)]))[0])
        self.assertIn('text marker', fails(ac.check_records(
            'policy', [motor(policy_no='`62067070110000')]))[0])

    def test_a_date_must_be_a_real_iso_date(self):
        for bad in ('09-09-2026', '2026-13-01', '2026-02-30', 20260905):
            with self.subTest(bad=bad):
                self.assertIn('not YYYY-MM-DD', fails(ac.check_records(
                    'policy', [motor(issue_date=bad)]))[0])

    def test_an_amount_must_be_a_plain_number(self):
        for bad in ('1,727', 'Rs 1727', '1727/-', True):
            with self.subTest(bad=bad):
                self.assertIn('not a plain number', fails(ac.check_records(
                    'policy', [motor(net_premium=bad)]))[0])
        for good in (1727, 1727.5, '1727', '1727.50', -50):
            with self.subTest(good=good):
                self.assertEqual(ac.check_records(
                    'policy', [motor(net_premium=good)]), [])

    def test_the_key_must_be_unique(self):
        self.assertIn('repeats', fails(ac.check_records(
            'policy', [motor(), motor()]))[0])

    def test_personal_data_concord_does_not_need_is_a_warning_not_a_failure(self):
        found = ac.check_records('policy', [motor(customer_email='a@b.example')])
        self.assertEqual([level for level, _ in found], [ac.WARN])
        self.assertIn('customer_email', found[0][1])

    def test_a_broken_chain_and_a_loop_are_caught(self):
        self.assertIn('not in this list', fails(ac.check_records(
            'employee', [employee('A', 'GONE')]))[0])
        self.assertIn('reporting loop', fails(ac.check_records(
            'employee', [employee('A', 'B'), employee('B', 'A')]))[0])

    def test_the_envelope_is_checked(self):
        self.assertTrue(fails(ac.check_payload('policy', [motor()])[1]))
        self.assertIn('no list', fails(ac.check_payload('policy', {'status': True})[1])[0])
        body = envelope([motor()])
        del body['pagination']
        self.assertIn('pagination', fails(ac.check_payload('policy', body)[1])[0])
        self.assertEqual(ac.check_payload('policy', body, merged=True)[1], [])
        self.assertEqual(ac.check_payload('policy', {'status': True, 'response': []},
                                          merged=True)[1],
                         [(ac.FAIL, 'no records to check')])

    def test_no_finding_ever_carries_a_value(self):
        secret = 'SECRETVALUE123'
        rec = motor(policy_no=' %s ' % secret, issue_date=secret, net_premium=secret,
                    customer_email=secret, status={'x': secret})
        for _level, sentence in ac.check_records('policy', [rec, rec]):
            self.assertNotIn(secret, sentence)


class AgainstALink(SimpleTestCase):
    URL = 'https://example.test/api/policies'

    def _fetch(self, open_url=False, ignores_filter=False, page2=None):
        def fetch(url, with_key):
            if not with_key and not open_url:
                return 401, None
            if 'updated_since' in url:
                return 200, envelope([motor()] if ignores_filter else [])
            if 'page=2' in url:
                return 200, envelope([page2 or motor(lead_id='L2')])
            body = envelope([motor()])
            body['pagination']['last_page'] = 2
            return 200, body
        return fetch

    def test_a_good_api_passes_and_every_page_is_read(self):
        count, findings = ac.check_link('policy', self._fetch(), self.URL)
        self.assertEqual((count, findings), (2, []))

    def test_an_api_with_no_key_fails(self):
        _count, findings = ac.check_link('policy', self._fetch(open_url=True), self.URL)
        self.assertIn('the API answers without a key', fails(findings))

    def test_a_defect_on_a_later_page_is_found(self):
        bad = motor(lead_id='L2', issue_date='05-09-2026')
        _count, findings = ac.check_link('policy', self._fetch(page2=bad), self.URL)
        self.assertIn('not YYYY-MM-DD', fails(findings)[0])

    def test_an_ignored_updated_since_fails(self):
        _count, findings = ac.check_link('policy', self._fetch(ignores_filter=True), self.URL)
        self.assertIn('updated_since is ignored', fails(findings)[0])

    def test_a_refused_key_fails_and_stops(self):
        count, findings = ac.check_link('policy', lambda url, k: (403, None), self.URL)
        self.assertEqual(count, 0)
        self.assertIn('HTTP 403', fails(findings)[0])


class TheScript(SimpleTestCase):
    def _run(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True,
                              text=True, timeout=60)

    def _file(self, payload):
        fh = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False,
                                         encoding='utf-8')
        json.dump(payload, fh)
        fh.close()
        self.addCleanup(os.unlink, fh.name)
        return fh.name

    def test_exit_codes(self):
        good = self._run('--api', 'policy', '--file', self._file(envelope([motor()])))
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        self.assertIn('READY', good.stdout)
        bad = self._run('--api', 'policy', '--file', self._file(envelope([motor(ppt=1, net_premium='x')])))
        self.assertEqual(bad.returncode, 1)
        self.assertIn('NOT READY', bad.stdout)
        self.assertEqual(self._run('--api', 'policy').returncode, 2)
        self.assertEqual(self._run('--api', 'policy', '--file', 'no-such-file').returncode, 2)

    def test_a_key_is_never_taken_on_the_command_line(self):
        source = open(SCRIPT, encoding='ascii').read()
        options = [n.args[0].value for n in ast.walk(ast.parse(source))
                   if isinstance(n, ast.Call) and getattr(n.func, 'attr', '') == 'add_argument']
        self.assertIn('--key-env', options)
        self.assertNotIn('--key', options)
        self.assertEqual(self._run('--api', 'policy', '--url', 'https://example.test',
                                   '--key-env', 'CONCORD_NO_SUCH_VARIABLE').returncode, 2)

    def test_the_contract_module_needs_no_django_and_no_database(self):
        tree = ast.parse(open(ac.__file__, encoding='ascii').read())
        roots = {a.name.split('.')[0] for n in ast.walk(tree)
                 if isinstance(n, ast.Import) for a in n.names}
        roots |= {n.module.split('.')[0] for n in ast.walk(tree)
                  if isinstance(n, ast.ImportFrom)}
        self.assertEqual(roots, {'re', 'datetime'})
