# Tagapudo

A Web-Based B2B Forward-Contract Marketplace for Philippine Farming Cooperatives.

Tagapudo connects farming cooperatives with urban commercial buyers through pre-harvest listings, competitive bidding, and forward contract management. It enables cooperatives to secure buyers before harvest and report agricultural disruptions affecting their transactions.

## Project Information

- **Developer:** Jeno, Chito Kyle M.
- **Course:** CSIT327 – Information Management 2
- **Section:** G7
- **Status:** Deployed

## Live Deployment

- **Application:** https://tagapudo-jeno-chitokyle-g7.onrender.com/
- **Repository:** https://github.com/M30wstic/Tagapudo_Jeno_ChitoKyle_G7
- **Deployed Application Baseline:** `dd4180b`

The application is hosted on Render's free hosting tier. Initial requests may experience delays after periods of inactivity.

## Evaluator Test Accounts

| Role | Username | Password |
|---|---|---|
| Farming Cooperative | Farmer | Farmer123-123 |
| Urban Commercial Buyer | Buyer | Buyer123-123 |

Sample harvest listings, bids, and forward contracts are available for evaluation.

These accounts are intended exclusively for demonstration and testing.

## Implemented Features

### Farming Cooperative

- Account registration and authentication.
- Role-specific dashboard and profile management.
- Harvest listing creation, viewing, editing, and deletion.
- Auction deadline configuration.
- Incoming bid monitoring.
- Auction finalization after the bidding deadline.
- Automatic forward contract generation.
- Contract fulfillment tracking.
- Harvest disruption reporting and cancellation.

### Urban Commercial Buyer

- Account registration and authentication.
- Role-specific dashboard and profile management.
- Marketplace browsing and search.
- Harvest listing details and auction countdown.
- Competitive bidding.
- Personal bidding history.
- Forward contract and purchase viewing.

### Security and System Administration

- Built-in Django administration.
- Role-based access control and record ownership restrictions.
- Server-side input validation and database constraints.
- CSRF protection and HTTP method restrictions.
- PostgreSQL row-level locking for concurrent transactions.
- Private cloud storage for profile photos.
- Custom 403, 404, and 500 error pages.
- Responsive web interface.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.14.10 |
| Backend Framework | Django 6.1.3 |
| Frontend | HTML, CSS, JavaScript, Django Templates |
| Database | Supabase PostgreSQL |
| Cloud Storage | Supabase S3-Compatible Storage |
| Application Server | Gunicorn |
| Static File Serving | WhiteNoise |
| Hosting | Render |
| Version Control | Git and GitHub |

## Local Installation

### 1. Clone the Repository

```bash
git clone https://github.com/M30wstic/Tagapudo_Jeno_ChitoKyle_G7.git
cd Tagapudo_Jeno_ChitoKyle_G7
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the virtual environment using Git Bash on Windows:

```bash
source .venv/Scripts/activate
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

```bash
cp .env.example .env
```

Configure the `.env` file using `.env.example` as a reference.

The configuration includes:

- Django secret key and debug settings.
- Allowed hosts and trusted origins.
- Supabase PostgreSQL connection credentials.
- Supabase S3-compatible storage credentials.

Set `DEBUG=True` for local development. Use an authorized development database and storage configuration.

Environment credentials must not be committed to GitHub.

### 5. Apply Database Migrations

```bash
python manage.py migrate
```

### 6. Start the Development Server

```bash
python manage.py runserver
```

Access the application at:

http://127.0.0.1:8000/

## Production Deployment

Tagapudo is deployed as a Python web service on Render using the `main` branch.

### Deployment Configuration

| Configuration | Value |
|---|---|
| Runtime | Python |
| Branch | main |
| Region | Singapore |
| Instance Type | Free |
| Build Command | `./build.sh` |
| Start Command | `gunicorn Tagapudo.wsgi:application` |
| Debug Mode | False |

### Deployment Steps

1. Connected the GitHub repository to Render.
2. Created a Python web service using the `main` branch.
3. Selected the Singapore region and free instance type.
4. Configured the production environment variables.
5. Configured `DATABASE_URL` using the Supabase PostgreSQL session pooler with SSL enabled.
6. Configured Supabase S3-compatible storage credentials.
7. Configured the build and start commands.
8. Deployed the application and verified its functionality through the public HTTPS URL.

### Production Environment Variables

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Secure Django secret key |
| `DEBUG` | Set to `False` in production |
| `DATABASE_URL` | Supabase PostgreSQL connection URL |
| `AWS_ACCESS_KEY_ID` | Supabase S3 access key |
| `AWS_SECRET_ACCESS_KEY` | Supabase S3 secret key |
| `AWS_STORAGE_BUCKET_NAME` | Profile photo storage bucket |
| `AWS_S3_ENDPOINT_URL` | Supabase S3 endpoint |
| `AWS_S3_REGION_NAME` | Supabase storage region |

The application uses Render's automatically provided hostname to configure the allowed host and trusted HTTPS origin.

Production credentials are stored securely through Render environment variables and are excluded from the repository.

### Build Process

The `build.sh` script performs the following operations:

- Installs project dependencies.
- Collects static files.
- Applies database migrations.

Gunicorn serves the Django application, WhiteNoise serves static assets, and Supabase provides persistent database and profile photo storage.

## Automated Testing

### Standard Test Suite

```bash
python manage.py test
```

For detailed individual test results:

```bash
python manage.py test -v 2
```

The standard test suite uses an isolated SQLite in-memory database and in-memory file storage through `Tagapudo/test_settings.py`.

This prevents standard automated tests from modifying the production database or uploading files to cloud storage.

### PostgreSQL Testing

PostgreSQL-specific tests use a dedicated testing database configured through `Tagapudo/postgres_test_settings.py`.

The dedicated testing environment requires `.env.test` containing `TEST_DATABASE_URL`. The production database must not be used for concurrency testing.

```bash
python manage.py test --settings=Tagapudo.postgres_test_settings --noinput --parallel=1 --keepdb
```

Concurrency testing covers simultaneous bids, listing modification and deletion conflicts, duplicate auction finalization, harvest disruption reporting, and contract fulfillment conflicts.

### Recorded Test Results

| Test Environment | Passed | Skipped |
|---|---:|---:|
| SQLite | 193 | 9 |
| PostgreSQL | 202 | 0 |

The nine skipped SQLite tests require PostgreSQL-specific transaction and row-level locking behavior.

These automated test results were recorded before the final user interface refinements. Subsequent manual production verification confirmed that the core application functionalities remained operational following deployment.

## Known Limitations and Future Enhancements

- Business credential information is not formally verified.
- Auction finalization requires manual action by the cooperative.
- Contract fulfillment does not require separate buyer confirmation.
- Harvest disruption reporting does not require administrative approval.
- Ratings, automated penalties, and account restrictions are not implemented.
- SMS notifications and market analytics are future enhancements.
- Payment processing and logistics tracking are outside the current scope.
- Production login delays have been observed; their exact cause remains undetermined.
- Render's free hosting tier may introduce startup delays after inactivity.

## Project Documentation

- [PD2 Core Feature Development Report](docs/Tagapudo-Jeno-ChitoKyle-G7-PD2.pdf)
- [PD3 Hardening Report](docs/Tagapudo-Jeno-ChitoKyle-G7-PD3.pdf)
- [Final Software Design Document](docs/Tagapudo-Jeno-ChitoKyle-G7-SRS.pdf)

## Branching Strategy

- `main` — Stable release and production deployment branch.
- `develop` — Integration branch.
- `feature/*` — Functional feature development.
- `fix/*` — Issue resolution.
- `hardening/*` — System hardening.
- `test/*` — Automated testing.
- `deploy/*` — Production and deployment configuration.
- `docs/*` — Project documentation.

Working branches are created from `develop` and merged back into `develop` through pull requests. Completed increments are subsequently merged into `main`.

Direct development commits to `main` are avoided.

## Developer

**Jeno, Chito Kyle M.**

BS Information Technology — G7

CSIT327 – Information Management 2