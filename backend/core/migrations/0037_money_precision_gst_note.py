# s107 follow-on 45 (2026-09-07) - AUD-G1-002 + AUD-C7-001 + GST-NOTE-1.
#
# Two things, one migration:
#   1. help_text only (the AlterFields below; no table is rebuilt): the staged
#      money columns now SAY what they store - 2dp, ROUND_HALF_UP at the
#      staging-row build (D-06) - and Partner.state_code's help text stops
#      quoting a GST rate that is versioned config.
#   2. a DATA sweep of what is ALREADY stored. SQLite keeps a DecimalField
#      as REAL and Django 5.2 does not quantize on write, so 43 staged rows
#      per batch carried the client's float tail (422281.355932203) and any
#      raw reader saw it; the ORM's read converter hid it (HALF_EVEN). The
#      forward fix quantizes at ingestion (ingestion._store_money); this
#      rounds the stored tails ROUND_HALF_UP in place, reading the RAW value
#      through a cursor (an ORM read would already be 2dp and find nothing).
#      Postgres numeric(14,2) columns are 2dp by construction - a no-op
#      there. Measured 2026-08-10 (AUD-C7-001): HALF_UP == HALF_EVEN on all
#      86 real values, so no stored 2dp figure moves; only the tails go.
#      Not reversible (a tail cannot be un-rounded) - backwards is a no-op,
#      the pre-migration backup is the way back.
from decimal import ROUND_HALF_UP, Decimal

from django.db import migrations, models

MONEY_COLUMNS = ('net_premium', 'sum_insured', 'od_amount', 'tp_amount',
                 'gst_amount')
QUANTUM = Decimal('0.01')


MIS_COLUMNS = ('insurer_premium', 'incoming_commission')


def _sweep(model, table, cursor, columns=MONEY_COLUMNS):
    """Quantize every sub-paise money value of `table` in place. Returns the
    number of rows changed. Reads RAW through the cursor on purpose."""
    cursor.execute('SELECT id, %s FROM %s' % (', '.join(columns), table))
    changed = 0
    for row in cursor.fetchall():
        pk, values = row[0], row[1:]
        fixes = {}
        for column, value in zip(columns, values):
            if value is None:
                continue
            stored = Decimal(str(value))
            rounded = stored.quantize(QUANTUM, rounding=ROUND_HALF_UP)
            if rounded != stored:
                fixes[column] = rounded
        if fixes:
            model.objects.filter(pk=pk).update(**fixes)
            changed += 1
    return changed


def quantize_stored_money(apps, schema_editor):
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        rows = _sweep(apps.get_model('core', 'IngestionRow'),
                      'core_ingestionrow', cursor)
        policies = _sweep(apps.get_model('core', 'Policy'), 'core_policy',
                          cursor)
        # The insurer statement side of the recon premium check rounds in
        # the same mode from now on (recon._classify_mis_cell); its stored
        # tails go too, so the two sides compare like for like.
        mis = _sweep(apps.get_model('core', 'InsurerMisRow'),
                     'core_insurermisrow', cursor, MIS_COLUMNS)
    # The evidence the operator applying this gets: how many rows moved.
    print('0037: rounded sub-paise tails on %d staged row(s), %d policy(ies) '
          'and %d insurer MIS row(s)' % (rows, policies, mis))


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0036_payoutbatch_total_recovered_gap_s5a_r2'),
    ]

    operations = [
        migrations.AlterField(
            model_name='ingestionrow',
            name='gst_amount',
            field=models.DecimalField(blank=True, decimal_places=2, help_text='U-1 staged A1 col W (source-reported GST on the premium), copied to Policy.gst_amount on consolidation. Stored at 2dp (ROUND_HALF_UP at staging, D-06).', max_digits=14, null=True),
        ),
        migrations.AlterField(
            model_name='ingestionrow',
            name='net_premium',
            field=models.DecimalField(blank=True, decimal_places=2, help_text='Stored at 2dp: quantized ROUND_HALF_UP at the staging-row build (D-06, s107 follow-on 45); the source cell keeps its own precision in `raw`.', max_digits=14, null=True),
        ),
        migrations.AlterField(
            model_name='ingestionrow',
            name='od_amount',
            field=models.DecimalField(blank=True, decimal_places=2, help_text='U-1 staged A1 col T (Own Damage premium), copied to Policy.od_amount on consolidation; NULL = not supplied - never coerced to 0. Stored at 2dp (ROUND_HALF_UP at staging, D-06).', max_digits=14, null=True),
        ),
        migrations.AlterField(
            model_name='ingestionrow',
            name='sum_insured',
            field=models.DecimalField(blank=True, decimal_places=2, help_text='Stored at 2dp (ROUND_HALF_UP at staging, D-06); the source cell keeps its own precision in `raw`.', max_digits=16, null=True),
        ),
        migrations.AlterField(
            model_name='ingestionrow',
            name='tp_amount',
            field=models.DecimalField(blank=True, decimal_places=2, help_text='U-1 staged A1 col U (Third Party premium), copied to Policy.tp_amount on consolidation; NULL = not supplied - never coerced to 0. Stored at 2dp (ROUND_HALF_UP at staging, D-06).', max_digits=14, null=True),
        ),
        migrations.AlterField(
            model_name='partner',
            name='state_code',
            field=models.CharField(blank=True, choices=[('01', 'Jammu and Kashmir'), ('02', 'Himachal Pradesh'), ('03', 'Punjab'), ('04', 'Chandigarh'), ('05', 'Uttarakhand'), ('06', 'Haryana'), ('07', 'Delhi'), ('08', 'Rajasthan'), ('09', 'Uttar Pradesh'), ('10', 'Bihar'), ('11', 'Sikkim'), ('12', 'Arunachal Pradesh'), ('13', 'Nagaland'), ('14', 'Manipur'), ('15', 'Mizoram'), ('16', 'Tripura'), ('17', 'Meghalaya'), ('18', 'Assam'), ('19', 'West Bengal'), ('20', 'Jharkhand'), ('21', 'Odisha'), ('22', 'Chhattisgarh'), ('23', 'Madhya Pradesh'), ('24', 'Gujarat'), ('26', 'Dadra and Nagar Haveli and Daman and Diu'), ('27', 'Maharashtra'), ('29', 'Karnataka'), ('30', 'Goa'), ('31', 'Lakshadweep'), ('32', 'Kerala'), ('33', 'Tamil Nadu'), ('34', 'Puducherry'), ('35', 'Andaman and Nicobar Islands'), ('36', 'Telangana'), ('37', 'Andhra Pradesh'), ('38', 'Ladakh'), ('97', 'Other territory')], default='', help_text='Registered GST state (place of supply) as an IndianState code. Decides the intra-state CGST+SGST vs inter-state IGST split on the partner payout advice - it does NOT change the GST AMOUNT or the net payable (the same amount either way), only how that amount is presented. Blank = NOT ON RECORD: the split is WITHHELD and flagged on the document, never assumed intra-state (finance sent a partner-state list 2026-07-22; not yet received).', max_length=2),
        ),
        migrations.RunPython(quantize_stored_money, migrations.RunPython.noop),
    ]
