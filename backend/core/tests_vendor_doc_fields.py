"""PARTNER-DOCS-SYNC-1 (Pooja, 2026-10-30: the POSP details come through the
partner API, not a sheet): the partner sync reads the PAN and the address.

Before this it read neither. The address has been on every API record all
along; a PAN is the key agreed with IT and is not on the wire yet, so the day
it lands it fills with no further build.

The rule is the one the PAN loader (s112) and the Partners screen already
apply: a blank fills; a PAN in the wrong shape is never stored; an address is
stored whole or not at all; nothing on record is overwritten. A DIFFERENT PAN
is a CONFLICT, like a GSTIN. A different address is only noted: it prints and
pays nothing, and it must not block a row's real fills the way a CONFLICT does.

Fixtures are SYNTHETIC.
"""
from core import engine, models, vendor_sync
from core.tests_vendor_sync import VendorSyncBase, _item, _row, _stage

S = models.VendorRowStatus
PAN = 'ABCDE1234F'
OTHER_PAN = 'ZZZZZ9999Z'
ADDRESS = '12 Long Road, Fort, Mumbai 400001'


class DocFieldBase(VendorSyncBase):
    def setUp(self):
        super().setUp()
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)

    def _coded(self, **over):
        return _item(code='VC-100', name='Coded Partner', state=None, **over)


class ReadingTheFields(DocFieldBase):
    def test_a_pan_is_upper_cased_and_kept(self):
        row = _row(_stage([_item(pan='abcde1234f')]))
        self.assertEqual(row.pan, PAN)
        self.assertNotIn('pan_note', row.diff)

    def test_a_pan_in_the_wrong_shape_is_never_stored_and_never_repeated(self):
        for bad in ('ABCDE1234FX', 'ABCD1234F', '1234567890', 'ABCDE12345'):
            with self.subTest(bad=bad):
                row = _row(_stage([_item(pan=bad)]))
                self.assertEqual(row.pan, '')
                self.assertIn('left OFF the record', row.diff['pan_note'])
                self.assertNotIn(bad, row.diff['pan_note'])
                self.assertEqual(row.raw['pan'], bad)    # provenance survives

    def test_a_placeholder_is_not_a_value_and_earns_no_note(self):
        for blank in ('-', '0', 'NA', 'n/a', 'NIL', 'null', '  '):
            with self.subTest(blank=blank):
                row = _row(_stage([_item(pan=blank, address=blank)]))
                self.assertEqual((row.pan, row.registered_address), ('', ''))
                self.assertNotIn('pan_note', row.diff)
                self.assertNotIn('address_note', row.diff)

    def test_absent_keys_change_nothing(self):
        row = _row(_stage([_item()]))
        self.assertEqual((row.pan, row.registered_address), ('', ''))
        self.assertEqual(row.status, S.NEW)

    def test_an_address_arrives_on_one_line(self):
        row = _row(_stage([_item(address='12 Long Road,\r\n  Fort,\n Mumbai')]))
        self.assertEqual(row.registered_address, '12 Long Road, Fort, Mumbai')

    def test_an_address_too_long_is_left_off_not_cut(self):
        row = _row(_stage([_item(address='x' * 501)]))
        self.assertEqual(row.registered_address, '')
        self.assertIn('never truncated', row.diff['address_note'])
        row = _row(_stage([_item(code='VC-2', name='Second', address='x' * 500)]))
        self.assertEqual(len(row.registered_address), 500)


class FillingAPartner(DocFieldBase):
    def test_blanks_fill_with_an_audit_row_each(self):
        batch = _stage([self._coded(pan=PAN, address=ADDRESS)])
        row = _row(batch)
        self.assertEqual(row.status, S.MATCHED)
        self.assertEqual(row.diff['proposals']['pan_fill'], PAN)
        self.assertEqual(row.diff['proposals']['address_fill'], ADDRESS)
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual((summary['pan_filled'], summary['address_filled']), (1, 1))
        self.coded.refresh_from_db()
        self.assertEqual((self.coded.pan, self.coded.registered_address),
                         (PAN, ADDRESS))
        log = models.AuditLog.objects.get(action='vendor_pan_assigned')
        self.assertEqual(log.after_values, {'pan': PAN, 'partner': 'Coded Partner'})
        log = models.AuditLog.objects.get(action='vendor_address_assigned')
        self.assertEqual(log.before_values, {'registered_address': ''})
        done = models.AuditLog.objects.get(action='vendor_batch_committed')
        self.assertEqual(done.after_values['pan_filled'], 1)
        self.assertEqual(done.after_values['address_filled'], 1)

    def test_a_second_run_writes_nothing(self):
        vendor_sync.commit_batch(_stage([self._coded(pan=PAN, address=ADDRESS)]),
                                 actor=self.finance)
        batch = _stage([self._coded(pan=PAN, address=ADDRESS)])
        self.assertEqual(_row(batch).status, S.MATCHED)
        self.assertEqual(_row(batch).diff, {})
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual((summary['pan_filled'], summary['address_filled']), (0, 0))

    def test_a_new_partner_is_created_with_both(self):
        batch = _stage([_item(pan=PAN, address=ADDRESS)])
        vendor_sync.commit_batch(batch, actor=self.finance)
        made = models.Partner.objects.get(name='Fresh Vendor Services')
        self.assertEqual((made.pan, made.registered_address), (PAN, ADDRESS))
        log = models.AuditLog.objects.get(action='vendor_partner_created')
        self.assertEqual(log.after_values['pan'], PAN)
        self.assertEqual(log.after_values['registered_address'], ADDRESS)


class WhatIsOnRecordStays(DocFieldBase):
    def setUp(self):
        super().setUp()
        self.coded.pan = PAN
        self.coded.registered_address = ADDRESS
        self.coded.save()

    def test_a_different_pan_is_a_conflict_and_nothing_applies(self):
        batch = _stage([self._coded(pan=OTHER_PAN, gstin='27ABCDE1234F1Z5')])
        row = _row(batch)
        self.assertEqual(row.status, S.CONFLICT)
        self.assertEqual(row.diff['pan'], {'current': PAN, 'vendor': OTHER_PAN})
        vendor_sync.commit_batch(batch, actor=self.finance)
        self.coded.refresh_from_db()
        self.assertEqual((self.coded.pan, self.coded.gstin), (PAN, ''))

    def test_a_different_address_is_noted_and_blocks_no_real_fill(self):
        batch = _stage([self._coded(address='9 Other Street, Pune',
                                    gstin='27ABCDE1234F1Z5')])
        row = _row(batch)
        self.assertEqual(row.status, S.MATCHED)
        self.assertIn('left as it is', row.diff['address_note'])
        self.assertNotIn('address_fill', row.diff['proposals'])
        vendor_sync.commit_batch(batch, actor=self.finance)
        self.coded.refresh_from_db()
        self.assertEqual(self.coded.registered_address, ADDRESS)
        self.assertEqual(self.coded.gstin, '27ABCDE1234F1Z5')

    def test_the_same_address_written_differently_is_not_a_difference(self):
        row = _row(_stage([self._coded(address='  12 LONG ROAD,  fort, MUMBAI 400001')]))
        self.assertEqual(row.diff, {})

    def test_the_same_pan_in_lower_case_is_not_a_difference(self):
        row = _row(_stage([self._coded(pan=PAN.lower())]))
        self.assertEqual(row.status, S.MATCHED)
        self.assertEqual(row.diff, {})


class SinceStaging(DocFieldBase):
    def test_a_pan_gained_since_staging_flips_to_conflict(self):
        batch = _stage([self._coded(pan=OTHER_PAN)])
        self.coded.pan = PAN
        self.coded.save()
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        row = _row(batch)
        self.assertEqual(row.status, S.CONFLICT)
        self.assertNotIn(OTHER_PAN, row.reason)
        self.assertEqual(summary['pan_filled'], 0)
        self.coded.refresh_from_db()
        self.assertEqual(self.coded.pan, PAN)

    def test_an_address_set_since_staging_is_left(self):
        batch = _stage([self._coded(address='9 Other Street, Pune')])
        self.coded.registered_address = ADDRESS
        self.coded.save()
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['address_filled'], 0)
        self.coded.refresh_from_db()
        self.assertEqual(self.coded.registered_address, ADDRESS)
        self.assertEqual(_row(batch).status, S.COMMITTED)


class TheReviewAndTheMoney(DocFieldBase):
    def test_the_review_screen_receives_both(self):
        from core.serializers import VendorRowSerializer
        data = VendorRowSerializer(_row(_stage([_item(pan=PAN, address=ADDRESS)]))).data
        self.assertEqual((data['pan'], data['registered_address']), (PAN, ADDRESS))

    def test_the_engine_reads_neither_field(self):
        source = open(engine.__file__, encoding='ascii').read()
        self.assertNotIn('.pan', source)
        self.assertNotIn('registered_address', source)
