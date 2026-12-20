"""Build a standalone KAN-93 inventory and PDF from pytest JUnit evidence."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
CASES = [
    ('Active relationship visibility', 'GET mentorships/{id}/ as Student and Mentor', '200; status ACTIVE for both'),
    ('Pause active relationship', 'Admin POST admin/mentorships/{id}/pause/ with reason', '200; persisted status PAUSED'),
    ('Close relationship safely', 'Admin POST close/ without reason, with reason, then repeat', '400, 200/CLOSED, 400'),
    ('Deny student status change', 'Student POST admin/mentorships/{id}/close/', '403; status remains ACTIVE'),
    ('Schedule a future session', 'Student POST meetings/schedule/ with future date and 60 minutes', '201; future date and SCHEDULED status'),
    ('Reject past scheduling', 'Student POST meetings/schedule/ with yesterday', '400; no meeting created'),
    ('Reschedule session', 'Student POST meetings/{id}/reschedule/ with later date', '200; new date persisted'),
    ('Reject overlapping sessions', 'Mentor schedules 10:00-11:00; Student schedules 10:30-11:30', 'First 201; second 400; one meeting stored'),
    ('Save session notes', 'Mentor POST meetings/ with held session and notes', '201; notes returned and persisted'),
    ('Block premature feedback', 'Student POST feedback/ with rating before any held session', '400; no feedback stored'),
    ('Accept completed-session rating', 'Confirmed held meeting exists; Student POST feedback/ rating 5', '201; rating 5 returned and persisted'),
    ('Reject invalid ratings', 'Confirmed held meeting exists; POST ratings 0 and 6', '400 for both'),
    ('Send pending request', 'Approved Student POST requests/ with valid need', '201; status SUBMITTED'),
    ('Reject duplicate open request', 'Student POST same request twice', '201 then 400; one request stored'),
    ('Withdraw pending request once', 'Student POST requests/{id}/withdraw/ twice', 'First WITHDRAWN; repeat 400'),
    ('Only owner withdraws', 'Other student and Mentor POST withdraw/', '403 or 404; original request stays SUBMITTED'),
    ('Only assigned mentor accepts', 'Student, other mentor, assigned mentor POST availability/{id}/respond/', '403, 403, then 200/CONFIRMED'),
    ('Reject invalid/repeated decisions', 'Assigned mentor sends INVALID, DECLINED, then CONFIRMED', '400, 200/DECLINED, 400'),
    ('Enforce mentor capacity', 'Admin sends availability for mentor with active mentee', '400; no extra check created'),
    ('Audit new request', 'Approved Student POST requests/', '201; REQUEST_CREATED audit entry'),
    ('Audit withdrawal', 'Student withdraws own request', 'REQUEST_WITHDRAWN audit entry'),
    ('Private mark-as-read', 'Other user then recipient POST notifications/{id}/read/', '404 then 200; read flag true'),
    ('Admin-only audit query', 'Student, Mentor, Admin GET admin/audit/', '403, 403, 200 with results'),
    ('Aggregate admin insights', 'Student and Admin GET admin/insights/', '403 then 200; aggregate_only true, no student email'),
    ('Advisory drop-off flags', 'Student and Admin GET admin/insights/at-risk/?min_level=LOW', '403 then 200; advisory flag, no state change'),
    ('Discard unsaved AI draft', 'Mentor POST meeting summary notes; do not confirm', '200; stored false; review required; no saved row'),
    ('Save edited AI summary', 'Mentor POST edited summary to summary/confirm/ with storage enabled', '201; edited text persisted'),
    ('Graceful LLM timeout', 'Mock LLM timeout; Mentor POST meeting summary notes', '503 with fallback draft; nothing stored'),
    ('Strip PII before LLM call', 'Mentor summary notes with email and phone; capture mocked prompt', '200; prompt excludes email and phone'),
    ('Notify on new request', 'Approved Student POST requests/', '201; student receives notification'),
    ('Notify on acceptance', 'Assigned Mentor confirms availability', '200; student receives new notification'),
    ('Notify on upcoming session', 'Student schedules session two days ahead', '201; mentor receives notification'),
]


def main():
    tree = ET.parse(ROOT / 'results.xml')
    tests = {case.attrib['name']: case for case in tree.iter('testcase')}
    result = []
    for number, (title, inputs, expected) in enumerate(CASES, 1):
        prefix = f'test_{number:02d}_'
        matches = [node for name, node in tests.items() if name.startswith(prefix)]
        if len(matches) != 1:
            raise ValueError(f'Expected one JUnit result for {prefix}, got {len(matches)}')
        node = matches[0]
        failure = node.find('failure')
        error = node.find('error')
        issue = failure if failure is not None else error
        status = 'ERROR' if error is not None else 'FAIL' if failure is not None else 'PASS'
        actual = issue.attrib.get('message', '').strip().splitlines()[0].strip() if issue is not None else 'All specified assertions passed.'
        issue = 93 if number <= 12 else 62 if number <= 19 else 94 if number <= 25 else 95 if number <= 29 else 94
        result.append({'id': f'KAN-{issue}-{number:02d}', 'jira': f'KAN-{issue}', 'api': title, 'inputs': inputs,
                       'expected_output': expected, 'actual_output': actual,
                       'result': status, 'test': node.attrib['name']})
    order = {62: 0, 93: 1, 94: 2, 95: 3}
    result.sort(key=lambda c: (order[int(c['jira'].split('-')[1])], int(c['id'].split('-')[-1])))
    (ROOT / 'cases.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    counts = {s: sum(c['result'] == s for c in result) for s in ('PASS', 'FAIL', 'ERROR')}
    lines = ['# M4 Sprint 2 API test table - KAN-62, KAN-93, KAN-94, KAN-95', '',
             f"Executed: {len(result)} | PASS: {counts['PASS']} | FAIL: {counts['FAIL']} | ERROR: {counts['ERROR']}", '',
             'These are isolated Django API tests, not live-deployment results. Failed cases identify gaps; no production APIs were changed.', '',
             '| Jira | Cases | Pass | Fail | Error |', '|---|---:|---:|---:|---:|']
    for issue in (62, 93, 94, 95):
        group = [c for c in result if c['jira'] == f'KAN-{issue}']
        lines.append(f"| KAN-{issue} | {len(group)} | {sum(c['result']=='PASS' for c in group)} | {sum(c['result']=='FAIL' for c in group)} | {sum(c['result']=='ERROR' for c in group)} |")
    lines += ['', '| ID | API / case | Inputs | Expected output | Actual output | Success/Fail |',
              '|---|---|---|---|---|---|']
    for c in result:
        values = [c['id'], c['api'], c['inputs'], c['expected_output'], c['actual_output'], c['result']]
        lines.append('| ' + ' | '.join(v.replace('|', '\\|').replace('\n', ' ') for v in values) + ' |')
    lines += ['', '## Detailed cases', '']
    for c in result:
        lines += [f"## {c['id']} - {c['api']} ({c['result']})", '',
                  f"- API/inputs: {c['inputs']}", f"- Expected: {c['expected_output']}",
                  f"- Actual: {c['actual_output']}", '']
    (ROOT / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    styles = getSampleStyleSheet()
    styles['Title'].alignment = TA_CENTER
    styles['Title'].textColor = colors.HexColor('#183153')
    story = [Paragraph('Sprint 2 API Test Cases - KAN-62 / 93 / 94 / 95', styles['Title']),
             Paragraph(f"Executed: {len(result)} | PASS: {counts['PASS']} | FAIL: {counts['FAIL']} | ERROR: {counts['ERROR']}", styles['Heading2']),
             Paragraph('Isolated Django API tests. Failed cases show current backend gaps; production code was not changed.', styles['BodyText']), Spacer(1, 14)]
    for c in result:
        heading = Paragraph(escape(f"{c['id']}  {c['api']}  [{c['result']}]"), styles['Heading3'])
        items = [heading]
        for label, key in [('API / inputs', 'inputs'), ('Expected', 'expected_output'), ('Actual', 'actual_output')]:
            items.append(Paragraph(f'<b>{label}:</b> {escape(c[key])}', styles['BodyText']))
        items.append(Spacer(1, 8))
        story.append(KeepTogether(items))
    SimpleDocTemplate(str(ROOT / 'report.pdf'), pagesize=(595, 842),
                      rightMargin=48, leftMargin=48, topMargin=48, bottomMargin=48).build(story)


if __name__ == '__main__':
    main()
