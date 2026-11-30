# Database Migrations (Alembic)

Alembic migration scripts live in `versions/` (`0001_add_health_updates_regions_ndvi.py` through `0011_add_auth_and_profile_fields.py`).

- [`env.py`](env.py) imports `app.db` and `app.db.base.Base`, and converts `AGROGUARD_DATABASE_URL` into a synchronous `postgresql+psycopg://` URL via [`app/db/urls.py`](../app/db/urls.py) (supporting local Postgres, Supabase poolers, and Neon URLs).
- When adding or modifying SQLAlchemy models, import them in [`app/db/models/__init__.py`](../app/db/models/__init__.py) and [`app/db/__init__.py`](../app/db/__init__.py) so Alembic `--autogenerate` detects their metadata.

## Commands (run from `backend/agroguard`)

```powershell
# Apply all migrations
.venv\Scripts\python.exe -m alembic upgrade head

# Check current applied revision
.venv\Scripts\python.exe -m alembic current

# Create a new migration after model changes
.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe change"
```
