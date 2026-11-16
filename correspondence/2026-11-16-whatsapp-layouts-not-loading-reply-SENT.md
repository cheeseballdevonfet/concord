# WhatsApp to the group - layouts not loading - SENT

> **STATUS: SENT by Tanish in the group, 2026-11-16, on his word ("message
> sent.. the one that says dont upload excel"); the sent message itself was
> not seen. The platform sent nothing.**
>
> **What each line rests on:**
> `2026-11-16-pooja-whatsapp-layouts-not-loading-RAW.md`: all three screens
> carry "Authentication credentials were not provided"; on the MySQL copy's
> settings a server without CONCORD_PUBLIC_HOST gives an HTTPS-only login
> cookie and no redirect; sessions last 10 hours; the new database is empty
> until the data move.
>
> **ask_check, run 2026-11-16: 1 ask vs 498 recorded answers, 1 flagged,
> exit 1. The cited line was read and the ask kept:**
> 2026-11-04-whatsapp-srinivas-mysql-answers-RAW.md:21 is Srinivas's MySQL
> version ("8.1 version currently have"). It says nothing about which
> address Pooja opened or whether it is http or https; no record does.

## The message (copy from the next line to the end)

Hi Pooja, please don't add your Excel. The layouts are not missing: the page could not sign in to the server, so nothing loaded. Rate Grids and the Dashboard show the same error.

**1. Address:** which address are you opening, and does it start with http:// or https://?

If it is the new server: @Srinivas, it needs HTTPS before sign-in works. On plain http the browser drops the login cookie. Sections 2 and 3 of docs/handover/MYSQL_AND_AWS.md cover it: HTTPS in front (nginx or a load balancer), then CONCORD_PUBLIC_HOST and CONCORD_BEHIND_TLS_PROXY=1. That server's database is also empty until we move the data, so layouts, grids and partners will not be there yet.

If it is the current Concord: sign out and sign in again. A session ends after 10 hours.

Pooja, for real work please keep using the current Concord link until the data is moved.
