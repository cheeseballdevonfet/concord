# Pooja, WhatsApp, 2:24 pm - how to assign the grid to a partner

Source: WhatsApp screenshot, transcribed by Claude on 2026-11-24, shared by
Tanish ("pooja asked"). The screenshot shows the time, not the date; logged
on the day Tanish shared it. Nothing was sent by the platform.

## The message

> **Pooja**, 2:24 pm: Hi Tanish, how do i assign the grid to partner

## Read (checked against the code and the guide, 2026-11-24)

A partner's grid is chosen by its SLAB: Partners, open the partner, "Assign
a slab" (slab, effective month, optional note), then Assign
(`frontend/src/screens/partners/PartnerDrawer.tsx`). From the 1st of that
month the partner is paid from that slab's grid. The two slabs: TYPE_1
Regular Partners (70%), TYPE_2 SAAS Partners (85%)
(`seed_partner_slabs.py`). Records already held for "no slab" price only
when Run calculation is pressed again (USER_GUIDE step 5, 4.2).

The box shows only to Finance or Admin (`Partners.tsx`:
`canAssignSlab = role === 'FINANCE' || role === 'ADMIN'`). Pooja's
production login is Operations (2026-11-20 logs), so she cannot see it
until her role changes; the super admin reply of 2026-11-20 told Srinivas
how to set her to Admin. Whether he has done it is not on record.

## Was it in the tutorials?

- Written guide (in the onboarding package, sent before 2026-10-30): YES -
  USER_GUIDE 4.11 "Assign a slab (slab, month, note)", 3.3 "Partner has no
  slab - Finance assigns the slab on Partners", and the Quick Reference row
  "No grid / no slab ... Finance: Grid loads or Partners".
- Videos: NO. Checked frame by frame (one frame every 5 s) on 2026-11-24:
  chapter 12 (fix or merge a partner, 69 s) is recorded as Operations and
  shows the slab panel but never the Assign box; chapter 20 (rates and
  settings, 61 s) covers Rate Grids, Grid Loads and Calculation Config, not
  a partner's slab.
