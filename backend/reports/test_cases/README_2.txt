Accounts API tests - second set

Install from this folder:
  python -m pip install -r requirements-test_2.txt

Files:
  test_api_2.py - 15 independent executable tests
  pytest_2.ini - configuration selecting only the second set
  requirements-test_2.txt - backend, testing and PDF dependencies
  generate_report_2.py - runs tests and rebuilds this evidence bundle
  cases_2.json - case inventory in the original JSON format
  output_2.txt - captured pytest output
  results_2.xml - JUnit execution results
  summary_2.txt - run metadata and case outcomes
  report_2.pdf - per-case results and code

Fixtures/helpers are self-contained; the original test module is not imported.
The generator reads cases.json only to validate nonoverlapping test names.
No production API code is modified. Original set files are preserved.

Accounts API test summary - Set 2
Run date (UTC): 2026-12-07T12:57:11+00:00
Python: 3.12.4
Total: 15 | PASS: 15 | FAIL: 0 | ERROR: 0 | SKIP: 0 | Exit code: 0
Case IDs: D2-01 through D2-15 / TC-26 through TC-40
These are newly assigned case IDs, not references to an external test catalog.
All 15 test names are distinct from the 20 names in cases.json.

Run from this folder:
  python -m pytest -c pytest_2.ini test_api_2.py --junitxml=results_2.xml
Regenerate all evidence and the PDF after any changes:
  python generate_report_2.py

Tests use an isolated Django SQLite test database and in-memory email.
Actual outputs summarize completed assertions, not raw response JSON.
A PASS applies to this case only; it does not certify the entire application.

Case results:
D2-01 / TC-26 | PASS | test_invited_mentor_activates_and_logs_in
D2-02 / TC-27 | PASS | test_activation_rejects_tampered_token
D2-03 / TC-28 | PASS | test_activation_token_cannot_be_replayed
D2-04 / TC-29 | PASS | test_verified_mentor_toggles_availability
D2-05 / TC-30 | PASS | test_availability_requires_json_boolean
D2-06 / TC-31 | PASS | test_unverified_mentor_cannot_change_availability
D2-07 / TC-32 | PASS | test_mentor_updates_professional_profile
D2-08 / TC-33 | PASS | test_mentor_cannot_edit_administrative_fields
D2-09 / TC-34 | PASS | test_mentor_experience_outside_bounds_is_rejected
D2-10 / TC-35 | PASS | test_admin_can_hide_mentor_from_directory
D2-11 / TC-36 | PASS | test_pending_student_cannot_browse_directory
D2-12 / TC-37 | PASS | test_directory_excludes_ineligible_mentors
D2-13 / TC-38 | PASS | test_directory_combines_search_and_filters
D2-14 / TC-39 | PASS | test_directory_facets_trim_and_deduplicate_skills
D2-15 / TC-40 | PASS | test_directory_detail_omits_private_fields
