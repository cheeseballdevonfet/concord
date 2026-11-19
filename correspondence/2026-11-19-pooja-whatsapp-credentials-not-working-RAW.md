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
