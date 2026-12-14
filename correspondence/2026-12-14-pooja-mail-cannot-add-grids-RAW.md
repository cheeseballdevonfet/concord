# Pooja, 2026-12-14 evening - mail "haven't been able to add grids"; WhatsApp answers to points 2, 3, 4

Source: one mail screenshot, one larger screenshot of the screen in the
mail, and one WhatsApp screenshot, shared by Tanish 2026-12-14 ("why this
keeps happeniong?? like this is 2/3rd time this is happening.."),
transcribed by Claude the same day. Nothing was sent by the platform.

## The mail

From Pooja Shedge, 7:06 pm, to Tanish, Tanish's mailbox, Rashi, Srinivas.

> Hi Tanish,
> I haven't been able to add grids. Please check and let me know.
> [screenshot: Grid Loads, November 2026, seen by Superadmin Beyondsure
> (Admin). One batch, #1, status Drafted, "DRAFT versions exist - nothing
> prices". File "85% Referral Grids May June for Health, Motor, Life, SME ,
> Travel 2026_07.xlsx", md5 57bf...b24f, 56,866 bytes. Shape MAYJUN_85,
> slab TYPE_2 SAAS Partners (85%), effective Aug 2026, note "New grid for
> test". STAGED Superadmin Beyondsure 12 Dec 12:13; DRAFTED Superadmin
> Beyondsure 12 Dec 12:15; ACTIVATED not yet. BLOCKING 0, WARN 138,
> INFO 14. Buttons: Activate, Abandon.]
> Regards

## The WhatsApp reply

Her reply at 6:51 pm to our 2:42 pm message with the two pictures
(`2026-12-14-whatsapp-pooja-volume-grids-round2-reply-SENT.md`):

> 2. okay give as it shows. 3. in that case go as per the grid shows. 23.2 4. yes vehicle age not the dates, excel might have

## Read (checked first-hand 2026-12-14)

The mail:

- The file she staged is the old May-June 85% book. Its md5 and size match
  our copy: `client_data/85%  Referral Grids May June for Health, Motor,
  Life, SME , Travel 2026_07 (1).xlsx`, md5
  57bfc2a5a16dbe67e1e86b194e65b24f, 56,866 bytes.
- Nothing failed on the screen shown. The batch is staged and drafted with
  0 blocking findings. One step is left: Activate
  (`grid_month_load.activate`). The screenshot shows no error, and the mail
  does not say what she tried.
- It should NOT be activated. The resolver prices a policy from the latest
  ACTIVE version on or before its month (`rate_resolver.py`, the grid
  version step). A May-June book activated with effective month August
  would price 85% partners' health, life, SME and travel from August on,
  until a later month's version exists. The safe act is Abandon.
- The screen loads only a declared layout. Five are offered (July 85 and
  70, May-June 85 and 70, April 70; `grid_parse_specs.DECLARED_SHAPES`).
  The volume grids and the BimaFirst grid she mailed on 10 Dec have new
  layouts, so she cannot upload them until we add the layout.
- Not known: what exactly she tried, and whether Activate showed an error
  on their server. Asked in the reply draft.

The WhatsApp reply:

- Point 2: pay by the rows the sheet shows. Tata AIG renewal 12% (the
  Manipal group row). Niva Bupa renewal 13%, 10% below 10 lakh (the Star
  group row).
- Point 3: health fresh below 10 lakh is the slab grid's 23.2%.
- Point 4: the BimaFirst Age column means vehicle age, not dates. The
  ranges read as dates are 1 to 10 years and 1 to 3 years. Her sentence
  stops at "excel might have".
