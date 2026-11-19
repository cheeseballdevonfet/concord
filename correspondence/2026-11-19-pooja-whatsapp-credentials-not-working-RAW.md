# Pooja, WhatsApp group, 2026-11-19 - credentials not working

Source: WhatsApp screenshot, transcribed by Claude on 2026-11-19, shared by
Tanish. "Today" on the screenshot is taken as 2026-11-19. Nothing was sent by
the platform.

## The messages, verbatim

> **Pooja Shedge**, 3:48 pm: @TANISH Hi , our credentials are not working
>
> **Pooja Shedge**, 3:49 pm: Please check and revert on priority
>
> **Pooja Shedge**, 3:49 pm: as our testing is halted
>
> **Tanish**, 3:49 pm: Yes I'll revert by EOD. I have my presentation so gimme some time

## Read (checked 2026-11-19)

She does not say which server, which logins, or what the sign-in page shows.

The current Concord is up: health 200 on build 5d1eb4c, and its sign-in
answers a made-up user with "Invalid username or password." as it should.
Nothing has been written to it by us since 2026-10-31, and nothing changes
its logins.

If this is production: loading either file of the migration package replaces
every login made on production with the current Concord's logins and
passwords (the package README says so). Logins created there earlier, such as
"System Admin", then stop working. Whether Srinivas has loaded a file is not
known. Other causes there each show their own message: sign-in over plain
http ("This server signs in over HTTPS only"), or more than 10 sign-in tries
a minute from one address ("Request was throttled").

## Measured on live, 2026-11-19 23:18 IST (Tanish's go, read-only)

One temporary act through hosted_read, deleted after; a REPEATABLE READ, READ
ONLY transaction; roles, on/off and last sign-in times only - no user names,
emails or password hashes. (It did print four "unusable password" markers,
which Django writes for a login that has no password; they are not hashes
and cannot sign anyone in.)

- 15 logins. 5 are switched on: 1 Admin, 2 Finance, 2 Operations. 10 are off.
- One Operations login last signed in TODAY at 14:48, an hour before Pooja's
  message. The other four last signed in on 17 Sep, 21 Oct and 26 Oct (two).
- 1 session open. The web service was asleep when probed (46 s to answer),
  so nobody had used live for a while.

So the current Concord's logins work. If production was loaded from the
migration package (taken 2026-11-17), it has these same 15 logins: only the 5
work, with their current Concord passwords, and the one Admin among them is
the only administrator. Any login made on production before the load is gone.

The first two read attempts timed out at the database handshake (10 s) while
the port answered; a direct connection a minute later took 1.9 s and the
read then ran. Not explained; it did not recur.
