# Installation and recovery

[Quick start](../README.md#quick-start-on-macos) · [Manual setup](../README.md#first-installation) · [Operations](operations.md)

The dependency pins target Python 3.11 on Apple Silicon. Linux and Windows have different native wheels. The commands below describe setup on those platforms. They do not certify every OS or GPU combination. Keep the lockfiles intact and report any missing wheels with the exact OS, Python version and architecture.

## Linux and WSL2

Use a distribution with Python 3.11 (for example Debian 12). Install Node.js 26 with npm first. On WSL2, run PostgreSQL, Python and Node inside the same distribution and clone into your Linux home directory.

```bash
sudo apt update
sudo apt install git git-lfs python3.11 python3.11-venv python3.11-dev build-essential postgresql postgresql-client libsndfile1 ffmpeg libgl1 libglib2.0-0
sudo service postgresql start
git lfs install
git clone https://github.com/cyrus450/FakeDetectionSystem.git
cd FakeDetectionSystem
node --version
python3.11 --version
```

For a new local PostgreSQL cluster, create a dedicated role and database once. Skip these creation commands if you already have your own database. The role does not need superuser privileges.

```bash
sudo -u postgres createuser --login --pwprompt fds_app
sudo -u postgres createdb --owner=fds_app fake_detection_db
```

Use a [PostgreSQL password file](operations.md#custom-connections) for this role. Set these variables in each project terminal. Use the same role for initialization and for running the API.

```bash
export PGUSER=fds_app
export DATABASE_URL=postgresql+psycopg://localhost:5432/fake_detection_db
psql -h localhost -d fake_detection_db -c 'SELECT current_user'
python3.11 manage.py setup
python3.11 manage.py start
```

Linux PyTorch distributions can pull additional CUDA packages. Check disk usage before installing. The database and frontend CI jobs on Linux do not install the full GPU stack.

## Windows PowerShell

Install Git with Git LFS, Python 3.11 (64-bit), Node.js 26, PostgreSQL 17 with its command-line tools, FFmpeg, libsndfile and the C++ build tools if a package needs compilation. Verify the PostgreSQL service is running. Use pgAdmin to create a database named `fake_detection_db` owned by your local role. Set up the password file in `%APPDATA%\postgresql\pgpass.conf`. Change the role below to match the database owner.

```powershell
git lfs install
git clone https://github.com/cyrus450/FakeDetectionSystem.git
Set-Location FakeDetectionSystem
$env:PGUSER = "fds_app"
$env:DATABASE_URL = "postgresql+psycopg://localhost:5432/fake_detection_db"
py -3.11 --version
node --version
ffmpeg -version
py -3.11 manage.py setup
py -3.11 manage.py start
```

The launcher invokes the virtual environment directly. No PowerShell activation policy change is needed. If a pinned binary has no Windows build, try WSL2 or the reference macOS setup.

## Recovery

Run these commands at the repository root. Substitute `py -3.11` on Windows. Stop running servers before repairing files.

| Symptom | Action |
| --- | --- |
| Setup interrupted | Resolve the first error, then rerun `python3.11 manage.py setup`. This reuses installed Python packages and complete downloads. |
| PostgreSQL unavailable | Check `pg_isready -h localhost -p 5432` and the role. For a pre-created database set `DATABASE_URL` to bypass default database creation. The initializer does not migrate existing columns. |
| Tiny checkpoint or LFS pointer | Run `git lfs install`, `git lfs pull`, `git lfs fsck` and `git lfs ls-files`. Both image checkpoints should have an asterisk. Check local edits with `git status` before restoring any tracked file. |
| Installer reports a mismatched file | Inspect its path and preserve any intentional customizations. Run `python3.11 manage.py repair` to move mismatched managed files beside the originals with a unique backup suffix, then download verified replacements. Keep enough room for both copies. |
| Hugging Face or Torch cache missing | Restore network access and run `python3.11 manage.py models`. Use `python3.11 manage.py start --online` to allow Hugging Face downloads. TorchVision uses a separate cache. |
| Browser cannot reach backend | Use the default frontend port 3000. The API permits localhost and 127.0.0.1 on that port. The launcher sets the browser API address to the selected API port. Use `--web-port` only for isolated UI tests. |
| Package versions out of sync | Stop Next.js, then run `npm ci` inside frontend. Rebuild with `npm run build` before production start. |

The repair list covers 20 pinned vision and text files plus the two InsightFace models under the current user's home directory. Face files can be shared by other projects. Repair does not delete LFS files, custom training data, Hugging Face caches or Torch caches. Checksums detect corruption. Never update the manifest just to make a failed check pass.

## Verification

The regular GitHub workflow checks a fresh npm installation, advisories, lint, production build, Chromium animation controls, mobile registration, installer recovery and repeated PostgreSQL initialization. Choose **Verify public model downloads** to check the 22 installer-managed files against their digests and fetch the external framework assets from an empty cache on Linux. This downloads several GB without running inference. The separate **Full model installation** workflow is available from the Actions tab. Run it manually to exercise large external downloads, offline startup, real inference and PDF/JSON exports in a disposable environment. It uses Git LFS bandwidth and external model hosts. Check their usage terms first.

For local verification after setup, run the following before starting the API.

```bash
.venv/bin/python -m unittest scripts.test_install
python3.11 manage.py check
(cd frontend && npm run lint && npm run build && npm audit --audit-level=high)
```

Once the servers are running, use `.venv/bin/python -m scripts.check_setup --live`. The optional `scripts.smoke` integration test is for a **disposable instance only**. It registers an account and saves four analyses on port 8000. Never run it against a shared or personal instance. Successful requests do not measure detection accuracy. See [model test commands](operations.md#verification) for the larger suites.
