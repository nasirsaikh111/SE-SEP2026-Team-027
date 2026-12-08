# M4 Sprint 2 API test table - KAN-62, KAN-93, KAN-94, KAN-95

Executed: 32 | PASS: 22 | FAIL: 10 | ERROR: 0

These are isolated Django API tests, not live-deployment results. Failed cases identify gaps; no production APIs were changed.

| Jira | Cases | Pass | Fail | Error |
|---|---:|---:|---:|---:|
| KAN-62 | 7 | 7 | 0 | 0 |
| KAN-93 | 12 | 4 | 8 | 0 |
| KAN-94 | 9 | 7 | 2 | 0 |
| KAN-95 | 4 | 4 | 0 | 0 |

| ID | API / case | Inputs | Expected output | Actual output | Success/Fail |
|---|---|---|---|---|---|
| KAN-62-13 | Send pending request | Approved Student POST requests/ with valid need | 201; status SUBMITTED | All specified assertions passed. | PASS |
| KAN-62-14 | Reject duplicate open request | Student POST same request twice | 201 then 400; one request stored | All specified assertions passed. | PASS |
| KAN-62-15 | Withdraw pending request once | Student POST requests/{id}/withdraw/ twice | First WITHDRAWN; repeat 400 | All specified assertions passed. | PASS |
| KAN-62-16 | Only owner withdraws | Other student and Mentor POST withdraw/ | 403 or 404; original request stays SUBMITTED | All specified assertions passed. | PASS |
| KAN-62-17 | Only assigned mentor accepts | Student, other mentor, assigned mentor POST availability/{id}/respond/ | 403, 403, then 200/CONFIRMED | All specified assertions passed. | PASS |
| KAN-62-18 | Reject invalid/repeated decisions | Assigned mentor sends INVALID, DECLINED, then CONFIRMED | 400, 200/DECLINED, 400 | All specified assertions passed. | PASS |
| KAN-62-19 | Enforce mentor capacity | Admin sends availability for mentor with active mentee | 400; no extra check created | All specified assertions passed. | PASS |
| KAN-93-01 | Active relationship visibility | GET mentorships/{id}/ as Student and Mentor | 200; status ACTIVE for both | All specified assertions passed. | PASS |
| KAN-93-02 | Pause active relationship | Admin POST admin/mentorships/{id}/pause/ with reason | 200; persisted status PAUSED | AssertionError: 404 != 200 : | FAIL |
| KAN-93-03 | Close relationship safely | Admin POST close/ without reason, with reason, then repeat | 400, 200/CLOSED, 400 | All specified assertions passed. | PASS |
| KAN-93-04 | Deny student status change | Student POST admin/mentorships/{id}/close/ | 403; status remains ACTIVE | All specified assertions passed. | PASS |
| KAN-93-05 | Schedule a future session | Student POST meetings/schedule/ with future date and 60 minutes | 201; future date and SCHEDULED status | AssertionError: 'HELD' != 'SCHEDULED' | FAIL |
| KAN-93-06 | Reject past scheduling | Student POST meetings/schedule/ with yesterday | 400; no meeting created | AssertionError: 201 != 400 : {'id': 1, 'mentorship': 1, 'session_date': '2026-12-07', 'duration_minutes': 60, 'status': 'HELD', 'logged_by': 1, 'mentor_confirmed': False, 'created_at': '2026-12-08T11:39:04.617498+05:30', 'calendar_event': None} | FAIL |
| KAN-93-07 | Reschedule session | Student POST meetings/{id}/reschedule/ with later date | 200; new date persisted | All specified assertions passed. | PASS |
| KAN-93-08 | Reject overlapping sessions | Mentor schedules 10:00-11:00; Student schedules 10:30-11:30 | First 201; second 400; one meeting stored | AssertionError: 201 != 400 : {'id': 2, 'mentorship': 1, 'session_date': '2026-12-10', 'duration_minutes': 60, 'status': 'HELD', 'logged_by': 1, 'mentor_confirmed': False, 'created_at': '2026-12-08T11:39:04.644495+05:30', 'calendar_event': None} | FAIL |
| KAN-93-09 | Save session notes | Mentor POST meetings/ with held session and notes | 201; notes returned and persisted | KeyError: 'notes' | FAIL |
| KAN-93-10 | Block premature feedback | Student POST feedback/ with rating before any held session | 400; no feedback stored | AssertionError: 201 != 400 : {'id': 1, 'mentorship': 1, 'author': 1, 'kind': 'GENERAL', 'text': 'Helpful advice', 'created_at': '2026-12-08T11:39:04.684597+05:30'} | FAIL |
| KAN-93-11 | Accept completed-session rating | Confirmed held meeting exists; Student POST feedback/ rating 5 | 201; rating 5 returned and persisted | KeyError: 'rating' | FAIL |
| KAN-93-12 | Reject invalid ratings | Confirmed held meeting exists; POST ratings 0 and 6 | 400 for both | AssertionError: 201 != 400 : {'id': 1, 'mentorship': 1, 'author': 1, 'kind': 'GENERAL', 'text': 'Helpful advice', 'created_at': '2026-12-08T11:39:04.721534+05:30'} | FAIL |
| KAN-94-20 | Audit new request | Approved Student POST requests/ | 201; REQUEST_CREATED audit entry | All specified assertions passed. | PASS |
| KAN-94-21 | Audit withdrawal | Student withdraws own request | REQUEST_WITHDRAWN audit entry | All specified assertions passed. | PASS |
| KAN-94-22 | Private mark-as-read | Other user then recipient POST notifications/{id}/read/ | 404 then 200; read flag true | All specified assertions passed. | PASS |
| KAN-94-23 | Admin-only audit query | Student, Mentor, Admin GET admin/audit/ | 403, 403, 200 with results | All specified assertions passed. | PASS |
| KAN-94-24 | Aggregate admin insights | Student and Admin GET admin/insights/ | 403 then 200; aggregate_only true, no student email | All specified assertions passed. | PASS |
| KAN-94-25 | Advisory drop-off flags | Student and Admin GET admin/insights/at-risk/?min_level=LOW | 403 then 200; advisory flag, no state change | All specified assertions passed. | PASS |
| KAN-94-30 | Notify on new request | Approved Student POST requests/ | 201; student receives notification | AssertionError: False is not true | FAIL |
| KAN-94-31 | Notify on acceptance | Assigned Mentor confirms availability | 200; student receives new notification | All specified assertions passed. | PASS |
| KAN-94-32 | Notify on upcoming session | Student schedules session two days ahead | 201; mentor receives notification | AssertionError: 0 not greater than 0 | FAIL |
| KAN-95-26 | Discard unsaved AI draft | Mentor POST meeting summary notes; do not confirm | 200; stored false; review required; no saved row | All specified assertions passed. | PASS |
| KAN-95-27 | Save edited AI summary | Mentor POST edited summary to summary/confirm/ with storage enabled | 201; edited text persisted | All specified assertions passed. | PASS |
| KAN-95-28 | Graceful LLM timeout | Mock LLM timeout; Mentor POST meeting summary notes | 503 with fallback draft; nothing stored | All specified assertions passed. | PASS |
| KAN-95-29 | Strip PII before LLM call | Mentor summary notes with email and phone; capture mocked prompt | 200; prompt excludes email and phone | All specified assertions passed. | PASS |

## Detailed cases

## KAN-62-13 - Send pending request (PASS)

- API/inputs: Approved Student POST requests/ with valid need
- Expected: 201; status SUBMITTED
- Actual: All specified assertions passed.

## KAN-62-14 - Reject duplicate open request (PASS)

- API/inputs: Student POST same request twice
- Expected: 201 then 400; one request stored
- Actual: All specified assertions passed.

## KAN-62-15 - Withdraw pending request once (PASS)

- API/inputs: Student POST requests/{id}/withdraw/ twice
- Expected: First WITHDRAWN; repeat 400
- Actual: All specified assertions passed.

## KAN-62-16 - Only owner withdraws (PASS)

- API/inputs: Other student and Mentor POST withdraw/
- Expected: 403 or 404; original request stays SUBMITTED
- Actual: All specified assertions passed.

## KAN-62-17 - Only assigned mentor accepts (PASS)

- API/inputs: Student, other mentor, assigned mentor POST availability/{id}/respond/
- Expected: 403, 403, then 200/CONFIRMED
- Actual: All specified assertions passed.

## KAN-62-18 - Reject invalid/repeated decisions (PASS)

- API/inputs: Assigned mentor sends INVALID, DECLINED, then CONFIRMED
- Expected: 400, 200/DECLINED, 400
- Actual: All specified assertions passed.

## KAN-62-19 - Enforce mentor capacity (PASS)

- API/inputs: Admin sends availability for mentor with active mentee
- Expected: 400; no extra check created
- Actual: All specified assertions passed.

## KAN-93-01 - Active relationship visibility (PASS)

- API/inputs: GET mentorships/{id}/ as Student and Mentor
- Expected: 200; status ACTIVE for both
- Actual: All specified assertions passed.

## KAN-93-02 - Pause active relationship (FAIL)

- API/inputs: Admin POST admin/mentorships/{id}/pause/ with reason
- Expected: 200; persisted status PAUSED
- Actual: AssertionError: 404 != 200 :

## KAN-93-03 - Close relationship safely (PASS)

- API/inputs: Admin POST close/ without reason, with reason, then repeat
- Expected: 400, 200/CLOSED, 400
- Actual: All specified assertions passed.

## KAN-93-04 - Deny student status change (PASS)

- API/inputs: Student POST admin/mentorships/{id}/close/
- Expected: 403; status remains ACTIVE
- Actual: All specified assertions passed.

## KAN-93-05 - Schedule a future session (FAIL)

- API/inputs: Student POST meetings/schedule/ with future date and 60 minutes
- Expected: 201; future date and SCHEDULED status
- Actual: AssertionError: 'HELD' != 'SCHEDULED'

## KAN-93-06 - Reject past scheduling (FAIL)

- API/inputs: Student POST meetings/schedule/ with yesterday
- Expected: 400; no meeting created
- Actual: AssertionError: 201 != 400 : {'id': 1, 'mentorship': 1, 'session_date': '2026-12-07', 'duration_minutes': 60, 'status': 'HELD', 'logged_by': 1, 'mentor_confirmed': False, 'created_at': '2026-12-08T11:39:04.617498+05:30', 'calendar_event': None}

## KAN-93-07 - Reschedule session (PASS)

- API/inputs: Student POST meetings/{id}/reschedule/ with later date
- Expected: 200; new date persisted
- Actual: All specified assertions passed.

## KAN-93-08 - Reject overlapping sessions (FAIL)

- API/inputs: Mentor schedules 10:00-11:00; Student schedules 10:30-11:30
- Expected: First 201; second 400; one meeting stored
- Actual: AssertionError: 201 != 400 : {'id': 2, 'mentorship': 1, 'session_date': '2026-12-10', 'duration_minutes': 60, 'status': 'HELD', 'logged_by': 1, 'mentor_confirmed': False, 'created_at': '2026-12-08T11:39:04.644495+05:30', 'calendar_event': None}

## KAN-93-09 - Save session notes (FAIL)

- API/inputs: Mentor POST meetings/ with held session and notes
- Expected: 201; notes returned and persisted
- Actual: KeyError: 'notes'

## KAN-93-10 - Block premature feedback (FAIL)

- API/inputs: Student POST feedback/ with rating before any held session
- Expected: 400; no feedback stored
- Actual: AssertionError: 201 != 400 : {'id': 1, 'mentorship': 1, 'author': 1, 'kind': 'GENERAL', 'text': 'Helpful advice', 'created_at': '2026-12-08T11:39:04.684597+05:30'}

## KAN-93-11 - Accept completed-session rating (FAIL)

- API/inputs: Confirmed held meeting exists; Student POST feedback/ rating 5
- Expected: 201; rating 5 returned and persisted
- Actual: KeyError: 'rating'

## KAN-93-12 - Reject invalid ratings (FAIL)

- API/inputs: Confirmed held meeting exists; POST ratings 0 and 6
- Expected: 400 for both
- Actual: AssertionError: 201 != 400 : {'id': 1, 'mentorship': 1, 'author': 1, 'kind': 'GENERAL', 'text': 'Helpful advice', 'created_at': '2026-12-08T11:39:04.721534+05:30'}

## KAN-94-20 - Audit new request (PASS)

- API/inputs: Approved Student POST requests/
- Expected: 201; REQUEST_CREATED audit entry
- Actual: All specified assertions passed.

## KAN-94-21 - Audit withdrawal (PASS)

- API/inputs: Student withdraws own request
- Expected: REQUEST_WITHDRAWN audit entry
- Actual: All specified assertions passed.

## KAN-94-22 - Private mark-as-read (PASS)

- API/inputs: Other user then recipient POST notifications/{id}/read/
- Expected: 404 then 200; read flag true
- Actual: All specified assertions passed.

## KAN-94-23 - Admin-only audit query (PASS)

- API/inputs: Student, Mentor, Admin GET admin/audit/
- Expected: 403, 403, 200 with results
- Actual: All specified assertions passed.

## KAN-94-24 - Aggregate admin insights (PASS)

- API/inputs: Student and Admin GET admin/insights/
- Expected: 403 then 200; aggregate_only true, no student email
- Actual: All specified assertions passed.

## KAN-94-25 - Advisory drop-off flags (PASS)

- API/inputs: Student and Admin GET admin/insights/at-risk/?min_level=LOW
- Expected: 403 then 200; advisory flag, no state change
- Actual: All specified assertions passed.

## KAN-94-30 - Notify on new request (FAIL)

- API/inputs: Approved Student POST requests/
- Expected: 201; student receives notification
- Actual: AssertionError: False is not true

## KAN-94-31 - Notify on acceptance (PASS)

- API/inputs: Assigned Mentor confirms availability
- Expected: 200; student receives new notification
- Actual: All specified assertions passed.

## KAN-94-32 - Notify on upcoming session (FAIL)

- API/inputs: Student schedules session two days ahead
- Expected: 201; mentor receives notification
- Actual: AssertionError: 0 not greater than 0

## KAN-95-26 - Discard unsaved AI draft (PASS)

- API/inputs: Mentor POST meeting summary notes; do not confirm
- Expected: 200; stored false; review required; no saved row
- Actual: All specified assertions passed.

## KAN-95-27 - Save edited AI summary (PASS)

- API/inputs: Mentor POST edited summary to summary/confirm/ with storage enabled
- Expected: 201; edited text persisted
- Actual: All specified assertions passed.

## KAN-95-28 - Graceful LLM timeout (PASS)

- API/inputs: Mock LLM timeout; Mentor POST meeting summary notes
- Expected: 503 with fallback draft; nothing stored
- Actual: All specified assertions passed.

## KAN-95-29 - Strip PII before LLM call (PASS)

- API/inputs: Mentor summary notes with email and phone; capture mocked prompt
- Expected: 200; prompt excludes email and phone
- Actual: All specified assertions passed.
