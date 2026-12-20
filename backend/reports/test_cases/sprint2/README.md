# Sprint 2 test cases (KAN-62, KAN-93, KAN-94, KAN-95)

This folder is independent of the existing `test_api_2.py`, `cases_2.json`, and `report_2.pdf` accounts bundle. It does not alter production code.

Run from this folder with the backend requirements and pytest dependencies installed:

```powershell
python -m pytest -c pytest.ini test_sprint2.py --junitxml=results.xml
python build_report.py
```

The pytest exit code is expected to be nonzero while unsupported Sprint 2 contracts fail. `results.xml` is the machine-readable execution evidence. `cases.json`, `report.md`, and `report.pdf` are generated from it, with API/inputs, expected output, actual output, and PASS/FAIL/ERROR for each case. No outcome is claimed for unrun tests.

The 32 cases cover the four Jira descriptions: mentoring request workflow and capacity (KAN-62), relationships/sessions/feedback (KAN-93), notifications/audit/insights (KAN-94), and AI summaries/fallback/PII (KAN-95). `report.md` is the combined M4 test table for handoff to Nasir for pytest review. It records current pass/fail results and should be regenerated after any backend changes. This suite does not assert completion of broader end-to-end role walkthroughs outside these four descriptions.
