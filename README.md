## PD3 — System Hardening and Testing

PD3 focuses on improving the reliability, security, and data integrity of existing Tagapudo functionality without introducing new functional features.

### Hardening Improvements

- Resolved ISS-01 by integrating Supabase Storage for profile photos.
- Enforced server-side form validation and business rules.
- Improved success and error messages.
- Implemented custom 403, 404, and 500 error pages.
- Strengthened authentication, role-based access, and record ownership restrictions.
- Enforced CSRF protection and HTTP method restrictions.
- Added database constraints and case-insensitive email uniqueness.
- Retained delete confirmation and POST-Redirect-GET behavior.

### Automated Testing

Install the project dependencies:

```bash
pip install -r requirements.txt
```

Ensure that the `.env` file is configured using `.env.example` as a reference.

Run the complete automated test suite:

```bash
python manage.py test
```

For detailed individual test results:

```bash
python manage.py test -v 2
```

### Test Results

| Test Category | Number of Tests | Result |
|---|---:|---|
| Account functionality | 13 | Passed |
| Dashboard functionality | 6 | Passed |
| Harvest listing and marketplace | 27 | Passed |
| CSRF and HTTP security | 6 | Passed |
| Profile photo validation | 8 | Passed |
| Database constraints | 9 | Passed |
| Custom error pages | 4 | Passed |
| **Total** | **73** | **Passed** |

### Test Environment

Automated tests use an isolated SQLite in-memory database and in-memory file storage through `Tagapudo/test_settings.py`.

The test runner automatically selects these settings when executing `python manage.py test` under the default configuration.

This prevents automated tests from modifying the application's Supabase PostgreSQL database or uploading files to its cloud storage.

Actual Supabase database and storage integration were verified separately through manual testing.

### Branching Strategy

- `main` — Stable release branch.
- `develop` — Integration branch.
- `fix/*` — Issue resolution branches.
- `hardening/*` — System hardening branches.
- `test/*` — Automated testing branches.

Working branches are merged into `develop` through pull requests. The completed increment is subsequently merged into `main`.