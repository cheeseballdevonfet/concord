"""PARTNER-DOC-FMT-1 (finance, 2026-10-08): the partner document carries "GST
details, PAN, Partner's registered/address details, Our registered/address
details".

What that needed, each pinned here:
  * a home for the partner's PAN and registered address - two master fields,
    corrected through the same audited route as the GSTIN, validated loudly;
  * a home for the paying entity's address, GSTIN and PAN - three document
    settings, dated and audited like the entity name;
  * the payout advice (the payload the screen renders and the Excel file a
    partner opens) printing all of them - and saying "not on record" for any
    that is not there, never a guess.

Presentation only: none of these fields is read by the engine or any rating
path, and correcting one warns of no re-calculation.

Fixtures are SYNTHETIC (an invented PAN-shaped string, an invented address).
"""
from rest_framework.test import APITestCase

from core import (document_config, invoices, invoices_export, models,
                  partners)
from core.tests_invoices import JUL, InvoicesTestBase, _load_ws
from core.tests_recon import make_partner

PAN = 'ABCDE1234F'
ADDRESS = '12 Synthetic Lane, Example Nagar, Mumbai, Maharashtra, 400001'
OUR_ADDRESS = '1 Example Street, Kolkata, West Bengal, 700001'
OUR_GSTIN = '19ABCDE1234F1Z5'
OUR_PAN = 'ZZZZZ9999Z'


class TheTwoMasterFields(APITestCase):
    def setUp(self):
        self.partner = make_partner('Document Partner (synthetic)', gst=True)
        self.ops = models.User.objects.create_user(
            'doc.ops', password='x', role=models.Role.OPERATIONS)

    def correct(self, **changes):
        return partners.update_partner_commercials(
            self.partner, changes, actor=self.ops)

    def test_a_pan_is_stored_upper_cased_and_audited(self):
        result = self.correct(pan=' abcde1234f ')
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.pan, PAN)
        self.assertEqual(result['changed']['pan'], {'from': '', 'to': PAN})
        self.assertIsNone(result['recompute_warning'],
                          'a printed field moves no money')
        audit = models.AuditLog.objects.get(
            action=partners.CORRECTION_AUDIT_ACTION)
        self.assertEqual(audit.after_values, {'pan': PAN})
        self.assertEqual(audit.actor_id, self.ops.pk)

    def test_a_string_that_is_not_a_pan_is_refused_and_nothing_is_written(self):
        for bad in ('ABCDE1234', 'ABCDE12345', '1BCDE1234F', 'ABCD-1234F',
                    'ABCDE1234FF'):
            with self.assertRaises(ValueError) as ctx:
                self.correct(pan=bad)
            self.assertIn('is not a PAN', str(ctx.exception))
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.pan, '')
        self.assertFalse(models.AuditLog.objects.filter(
            action=partners.CORRECTION_AUDIT_ACTION).exists())

    def test_a_pan_can_be_cleared(self):
        self.correct(pan=PAN)
        self.correct(pan='')
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.pan, '')

    def test_an_address_is_kept_on_one_line_and_never_truncated(self):
        self.correct(registered_address='12 Synthetic Lane\n  Example Nagar  \n'
                                        'Mumbai,   Maharashtra, 400001')
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.registered_address,
                         '12 Synthetic Lane, Example Nagar, Mumbai, '
                         'Maharashtra, 400001')
        with self.assertRaises(ValueError) as ctx:
            self.correct(registered_address='x' * 501)
        self.assertIn('longer than 500', str(ctx.exception))
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.registered_address.startswith('12 Syn'))

    def test_the_endpoint_takes_them_and_the_detail_returns_them(self):
        self.client.force_authenticate(self.ops)
        url = '/api/partners/%d/' % self.partner.pk
        resp = self.client.patch(
            url, {'pan': PAN, 'registered_address': ADDRESS,
                  'gstin': OUR_GSTIN}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['pan'], PAN)
        self.assertEqual(resp.data['registered_address'], ADDRESS)
        self.assertEqual(sorted(resp.data['correction']['changed']),
                         ['gstin', 'pan', 'registered_address'])
        bad = self.client.patch(url, {'pan': 'NOTAPAN'}, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertIn('is not a PAN', bad.data['detail'])
        self.assertEqual(self.client.get(url).data['pan'], PAN)

    def test_a_viewer_cannot_correct_them(self):
        viewer = models.User.objects.create_user(
            'doc.viewer', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(viewer)
        resp = self.client.patch('/api/partners/%d/' % self.partner.pk,
                                 {'pan': PAN}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.pan, '')

    def test_the_directory_rows_do_not_carry_a_pan(self):
        self.correct(pan=PAN)
        self.client.force_authenticate(self.ops)
        rows = self.client.get('/api/partners/').data
        rows = rows['results'] if isinstance(rows, dict) else rows
        mine = [r for r in rows if r['id'] == self.partner.pk][0]
        self.assertNotIn('pan', mine)
        self.assertNotIn('registered_address', mine)


class TheThreeDocumentSettings(InvoicesTestBase):
    def test_unset_they_are_none_and_listed_as_not_on_record(self):
        self.assertIsNone(document_config.entity_address(JUL))
        self.assertIsNone(document_config.entity_gstin(JUL))
        self.assertIsNone(document_config.entity_pan(JUL))
        resolved = document_config.resolved(JUL)
        for key in ('entity_address', 'entity_gstin', 'entity_pan'):
            self.assertEqual(resolved[key], {'value': None,
                                             'on_record': False})

    def test_set_they_resolve_like_every_other_document_field(self):
        K = models.DocumentConfigKey
        document_config.append_config(K.ENTITY_ADDRESS, OUR_ADDRESS, JUL)
        document_config.append_config(K.ENTITY_GSTIN, OUR_GSTIN, JUL)
        document_config.append_config(K.ENTITY_PAN, OUR_PAN, JUL)
        self.assertEqual(document_config.entity_address(JUL), OUR_ADDRESS)
        self.assertEqual(document_config.entity_gstin(JUL), OUR_GSTIN)
        self.assertEqual(document_config.entity_pan(JUL), OUR_PAN)
        self.assertEqual(document_config.resolved(JUL)['entity_gstin'],
                         {'value': OUR_GSTIN, 'on_record': True})
        self.assertEqual(models.AuditLog.objects.filter(
            action=document_config.AUDIT_ACTION).count(), 3)


class TheAdvicePrintsThem(InvoicesTestBase):
    def rows(self, advice):
        ws = _load_ws(invoices_export.build_payout_advice_xlsx(advice))
        return {str(ws.cell(row=r, column=1).value):
                ws.cell(row=r, column=2).value
                for r in range(1, 30) if ws.cell(row=r, column=1).value}

    def test_nothing_on_record_prints_as_not_on_record(self):
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertIsNone(advice['supplier']['pan'])
        self.assertIsNone(advice['supplier']['address'])
        self.assertEqual(advice['recipient']['address'], None)
        self.assertEqual(advice['recipient']['gstin'], None)
        self.assertEqual(advice['recipient']['pan'], None)
        rows = self.rows(advice)
        for label in ('Partner address', 'Partner PAN', 'Our address',
                      'Our GSTIN', 'Our PAN'):
            self.assertIn(label, rows)
            self.assertIn('NOT ON RECORD', str(rows[label]).upper(), label)

    def test_what_is_on_record_is_printed_as_it_is(self):
        partners.update_partner_commercials(
            self.org, {'pan': PAN, 'registered_address': ADDRESS,
                       'gstin': '27ABCDE1234F1Z9'})
        K = models.DocumentConfigKey
        document_config.append_config(K.ENTITY_ADDRESS, OUR_ADDRESS, JUL)
        document_config.append_config(K.ENTITY_GSTIN, OUR_GSTIN, JUL)
        document_config.append_config(K.ENTITY_PAN, OUR_PAN, JUL)
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(advice['supplier']['pan'], PAN)
        self.assertEqual(advice['supplier']['address'], ADDRESS)
        self.assertEqual(advice['recipient'], dict(
            advice['recipient'], address=OUR_ADDRESS, gstin=OUR_GSTIN,
            pan=OUR_PAN))
        rows = self.rows(advice)
        self.assertEqual(rows['Partner address'], ADDRESS)
        self.assertEqual(rows['Partner PAN'], PAN)
        self.assertEqual(rows['Partner GSTIN'], '27ABCDE1234F1Z9')
        self.assertEqual(rows['Our address'], OUR_ADDRESS)
        self.assertEqual(rows['Our GSTIN'], OUR_GSTIN)
        self.assertEqual(rows['Our PAN'], OUR_PAN)

    def test_the_money_on_the_advice_is_untouched_by_the_new_lines(self):
        before = invoices.partner_payout_advice(JUL, self.org.id)
        partners.update_partner_commercials(
            self.org, {'pan': PAN, 'registered_address': ADDRESS})
        after = invoices.partner_payout_advice(JUL, self.org.id)
        for key in ('taxable_value', 'net_payable', 'amount_payable'):
            self.assertEqual(before[key], after[key], key)
        self.assertEqual(before['gst'], after['gst'])
        self.assertEqual(before['tds'], after['tds'])

    def test_an_advice_frozen_before_the_fields_existed_still_renders(self):
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        for key in ('pan', 'address'):
            advice['supplier'].pop(key)
        for key in ('address', 'gstin', 'pan'):
            advice['recipient'].pop(key)
        rows = self.rows(advice)
        self.assertIn('NOT ON RECORD', str(rows['Partner PAN']).upper())
        self.assertIn('NOT ON RECORD', str(rows['Our GSTIN']).upper())
