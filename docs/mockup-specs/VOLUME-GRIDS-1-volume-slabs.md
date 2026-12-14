# VOLUME-GRIDS-1 - Volume Slabs: the slab each volume partner earned, and why

> **STATUS: BUILT IN-APP, NOT SIGNED OFF (2026-12-14).** No separate
> mockup was drawn. Tanish's instruction that day was to build everything
> that needs no one and not to stop for sign-offs, so the mockup step was
> folded into the built screen. This spec records what was built. The
> look is his to accept or change; a change is a normal edit.
>
> **Source:** D-97 (her five answers), D-98 (our choices),
> `docs/VOLUME_GRIDS_1_BUILD_PLAN.md`.

## 1. What it is

One screen, `/volume-slabs`, rail group CONFIG. It shows, for a month,
the slab each volume partner earned with each insurer and the slab its
grid is read at. It is the same working the calculation uses; the screen
stores nothing.

## 2. Who sees what

| Login | Can |
|-------|-----|
| Finance, Admin | read; set a setting |
| Operations, Viewer | read |
| Partner, Member | nothing |

## 3. Layout, top to bottom

1. **Head**: title, one line of what the slab is, the month, "Show every
   partner".
2. **Banner** (only when something holds): settings not set, settings
   that do not rise, or the count of held insurer lines.
3. **Settings in force for the month**: name, what it means, value or a
   "Not set" pill, the month it is from, the note, Set / Change.
4. **One card per partner**: name, code, on a volume grid or not, the
   book by product; four condition tiles (Met / Not met / Left out / Not
   known, each with its figures); a table of insurer lines - product,
   insurer, fresh premium (a range when a policy is unsure), other
   premium, slab earned, grid read at, and the reason under it.
5. **Set dialog**: value, from month, note. The server validates.

## 4. States

| State | Shows |
|-------|-------|
| Loading | the shared loading state |
| Read failed | the shared error state with retry |
| No volume partner has business in the month | the empty state, pointing at Show every partner |
| Settings missing | the hold banner, each missing row marked, every line Held with the setting named |
| A line held | the Held pill and the reason in words |
| Mix not met | "No commitment" in the hold tone, with both readings |
| Saved | a confirmation line; every slab is worked out again |
| Save refused | the server's message in the dialog; nothing saved |

## 5. Rules

- Every label, reason and permission comes from the server.
- A held line is loud; a met one is quiet.
- No figure is computed in the browser.
- Light and dark themes; `vs-` classes on the Meadow tokens; the shared
  ModalShell and Field.

## 6. Checked

2026-12-14, synthetic data, Finance and Viewer logins, both themes: unset
setting holds every line; setting Pocket share to 0 releases them; a
missed share, a mix miss, a straddling unsure policy and a partner not on
a volume grid each read as designed; a Viewer gets no Set / Change.
