# DyHealthNet Backend Repository

Django backend of DyHealthNet, an interactive network of associations between cohort variables
(e.g. phenotypes, proteins and metabolites of the CHRIS study). It serves the network, metagraph /
community detection, plotting, user contexts and moDiNA comparisons to the
[DHN-frontend](https://github.com/DyHealthNet/DHN-frontend). Long-running jobs (contexts,
moDiNA comparisons, community annotation) run in Celery workers.

> **Running the whole platform?** Use [dhn-docker](https://github.com/DyHealthNet/dhn-docker). It bundles
> backend, frontend, database setup, PostgreSQL and Redis and runs all steps below automatically.
> This README describes a local development setup of the backend only.

## How the data gets into the database

1. **Input data**: one or more *data sources*, each a data file (rows = participants, columns =
   variables) plus a meta file (one row per variable). See [Input data format](#input-data-format).
2. **Association scores**: `python manage.py compute_association_scores` runs
   [moDiNA](https://github.com/DyHealthNet/moDiNA) on all variable pairs and writes
   `<OBSERVATION_SOURCE>_parametric_scores.csv` and `<OBSERVATION_SOURCE>_nonparametric_scores.csv`
   into `CALCULATED_EDGES_PATH`.
3. **Database**: [DHN-database](https://github.com/DyHealthNet/DHN-database)'s `setup_db_new.py` fills
   PostgreSQL with one `nodes` table (all variables of all sources) and the two edge tables
   `edges_parametric` / `edges_nonparametric` (from the score files).
4. **Backend**: on startup the backend loads the input data into memory (plots, contexts) and queries
   nodes and edges from the database. Contexts get their own `edges_<test_type>_<context_id>` tables.

## Setup

### 1. Clone

```bash
git clone git@github.com:DyHealthNet/backend_django.git
cd backend_django
```

### 2. Python environment

```bash
conda env create -f environment.yml -n dhn-backend
conda activate dhn-backend

# moDiNA is not on PyPI, install it from a local checkout
git clone git@github.com:DyHealthNet/moDiNA.git ../moDiNA
pip install -e ../moDiNA --no-deps
```

`environment.yml` installs Python 3.11, `graph-tool` (conda-forge only, needed for the hSBM community
detection) and then everything from `requirements.txt` via pip. Without conda, `pip install -r
requirements.txt` works too; all clustering methods except hSBM are then available.

> numpy, scipy, numba and numba-scipy are pinned exactly because napypi requires these versions. If you
> `conda install` anything into the environment later, re-run
> `pip install --force-reinstall --no-deps numpy==1.26.4 scipy==1.11.0`.

### 3. Configuration

```bash
cp dyhealthnet_project/.env.example dyhealthnet_project/.env
```

Edit `dyhealthnet_project/.env`. At least set:

- `SECRET_KEY`: any long random string, e.g. `python -c "import secrets; print(secrets.token_urlsafe(50))"`
- `DATABASE_*`, `DB_HOST`, `DB_PORT`: your PostgreSQL instance (see step 4)
- `DATA_ROOT`, `DATA_PATHS`, `DATA_META_PATHS`, `DATA_LABEL_COLUMNS`, `DATA_TYPE_COLUMNS` and the optional
  `DATA_*` columns: your data sources, comma-separated, **one entry per source in the same order**
- `PATIENT_ID_COLUMN`: participant id column, used to join the data sources
- `CALCULATED_EDGES_PATH`, `OBSERVATION_SOURCE`: where and under which name the scores are written
- `FRONTEND_HOME_URL`: the URL you open the frontend with (CORS/CSRF)
- `REDIS_URL`: `host:port`, or `password@host:port`
- `PLATFORM_BASIC_AUTH_USERS`: credentials for the platform-wide login (`user:password,user2:password2`)

All other options are documented in `.env.example`.

### 4. PostgreSQL

Any PostgreSQL 16 instance works. DHN-database ships a compose file for one:

```bash
cd ../DHN-database
docker compose -f docker-compose_newDBstructure.yml up -d   # listens on 127.0.0.1:9854
```

### 5. Compute the association scores

```bash
python manage.py compute_association_scores
```

This can take hours for large cohorts (`NUMBER_OF_WORKERS` controls the parallelism). It only has to be
repeated when the input data changes.

### 6. Fill the database

The database is filled by DHN-database (it has its own environment, its pinned versions conflict with
the backend's):

```bash
cd ../DHN-database
conda env create -f environment.yml && conda activate DHN_database
# .env: same DATABASE_*/DB_* and DATA_* values as the backend, plus
#   PARAMETRIC_EDGES_PATH / NONPARAMETRIC_EDGES_PATH = the two score files from step 5
#   DATA_DIR = a writable directory for the parquet cache
python setup_db_new.py
```

(`python manage.py initialise_db` does the same, but expects DHN-database at `/app/database`, i.e. it is
meant for the Docker image.)

### 7. Run

Redis, a Celery worker and the Django server are needed:

```bash
redis-server                                         # or: docker run -p 6379:6379 redis:7-alpine
celery -A dyhealthnet_project worker -l info         # in a second terminal
python manage.py makemigrations network && python manage.py migrate
python manage.py runserver                           # in a third terminal
```

The API is then available at `http://127.0.0.1:8000`, the OpenAPI docs at
`http://127.0.0.1:8000/api/schema/swagger-ui/`.

### Useful commands

```bash
python manage.py healthcheck            # check data files, configured columns and database
python manage.py clear_cache            # clear the Redis cache, e.g. after recomputing scores
python manage.py createsuperuser        # account for /admin
```

## Input data format

Each data source consists of a **data file** and a **meta file** (CSV or TSV).

**Data file**: rows are participants, columns are variables. One column holds the participant id
(`PATIENT_ID_COLUMN`), which is used to join the data sources; only participants present in all sources
are kept. Missing values are encoded as `NAN_VALUE` (default `-89`).

**Meta file**: one row per variable, with

| column (set in `.env`)       | required | content                                                                 |
|------------------------------|----------|-------------------------------------------------------------------------|
| `DATA_LABEL_COLUMNS`         | yes      | variable name, as it appears as a column in the data file              |
| `DATA_TYPE_COLUMNS`          | yes      | `ordinal`, `nominal`, `binary` or `continuous` (aliases: `boolean`, `categorical`, `float`, `integer`). Can also be a literal type for the whole source, e.g. `continuous` for proteins. Variables with other types are dropped. |
| `DATA_DP_NAME_COLUMNS`       | no       | display name                                                            |
| `DATA_DESCRIPTION_COLUMNS`   | no       | description                                                             |
| `DATA_XREF_COLUMNS`          | no       | cross-references (e.g. SNOMED, UniProt, HMDB ids)                       |
| `DATA_GROUP_COLUMNS`         | no       | node group (or literal), e.g. `phenotype` / `protein` / `metabolite`. Defaults to `Variables`. |
| `DATA_SUBGROUP_COLUMNS`      | no       | subgroup within the group                                               |

The variable type decides which statistical test moDiNA uses for each pair.

Optionally, `VAR_LABEL_MAPPING` points to a CSV (`label,code,value`) that maps integer-coded categories to
their labels for display.
