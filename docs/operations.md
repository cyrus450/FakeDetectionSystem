# Local operations and recovery

[Start the project](../README.md#start-the-project) · [PostgreSQL](#postgresql) · [Ports](#ports-and-restarts) · [Model files](#model-files) · [Tests](#verification) · [API examples](api.md)

Commands use macOS zsh. Open a terminal at the repository root unless a command says otherwise. Run commands individually so a failure is visible. The examples use the default database. For another instance, change the database target in **both** the API environment and the PostgreSQL commands.

## First checks

```zsh
pwd
git status --short --branch
cat .python-version
source .venv/bin/activate
python -c 'import sys; print(sys.executable, sys.version)'
python -m pip check
node --version
npm --version
git lfs version
df -h .
python -m scripts.check_setup
```

Use `python -m scripts.check_setup --live` once both servers are running. It also checks API routes, an expected 401 for an anonymous profile and the web page. Use `--load-text` before starting the backend to load and verify all three local text encoders. Running that check alongside the server can double model memory. The basic check reads the schema and local files. An authenticated upload is the final functional test.

| Symptom | First action |
| --- | --- |
| `No module named backend` | Run `cd "$(git rev-parse --show-toplevel)"` and activate the venv. Use `python -m backend.database.init_db` from that directory. |
| `.venv/bin/activate: no such file` | Run `python3.11 -m venv .venv` and `source .venv/bin/activate`, then install the requirements. |
| Wrong interpreter or import errors | Run `python -m pip install -r requirements.txt` and `python -m pip check`. Select the same interpreter in VS Code. |
| Missing compiler or headers | Run `xcode-select -p`. If unavailable, run `xcode-select --install` and finish the installer before retrying. |
| Python 3.11 absent | Run `brew install python@3.11`. For the exact reference patch with pyenv installed, run `pyenv install -s 3.11.13`. |
| `code: command not found` | Use VS Code → File → Open Folder. Optionally run **Shell Command: Install 'code' command in PATH** from the command palette. |
| `next: command not found` | From the repository root, run `(cd frontend && npm ci)`. |
| No space or interrupted model downloads | Run `du -sh .venv frontend/node_modules frontend/.next backend/weights ~/.cache/huggingface datasets`. Free space before retrying. Preserve original uploads, database files and local work. |
| Local changes before updating | Run `git status` and `git diff`. Save your changes before `git pull --ff-only` and `git lfs pull`. Avoid overwriting local research artifacts. |

## PostgreSQL

### Homebrew setup

```zsh
brew list --versions postgresql@17
export PATH="$(brew --prefix postgresql@17)/bin:$PATH"
psql --version
brew services list
brew services start postgresql@17
pg_isready -h localhost -p 5432
psql -h localhost -d postgres -c 'SELECT current_user, current_database(), version();'
psql -h localhost -d postgres -c '\l'
```

If `fake_detection_db` is missing, run `createdb -h localhost fake_detection_db` once. If the database exists, go directly to table setup.

```zsh
source .venv/bin/activate
python -m backend.database.init_db
psql -h localhost -d fake_detection_db -c '\dt'
python -m scripts.check_setup
```

The initializer imports all seven tables and calls SQLAlchemy `create_all`. Missing tables can be created on an existing installation. An existing table with an incompatible column needs a reviewed migration and backup. Dropping the database would also erase history.

### Custom connections

The backend reads `DATABASE_URL` when Python imports the database session. The default `postgresql+psycopg://localhost/fake_detection_db` uses the local role. The UI never needs a database credential. Set variables in the terminal running the API, including before initialization. A root `.env` file is not automatically loaded.

```zsh
export PGUSER="$(id -un)"
export PGHOST=localhost
export PGPORT=5432
export PGDATABASE=fake_detection_db
export DATABASE_URL="postgresql+psycopg://$PGHOST:$PGPORT/$PGDATABASE"
psql -c 'SELECT current_database(), current_user;'
python -m backend.database.init_db
```

Replace `PGUSER` with the role that owns your database when different. For password authentication, use a local PostgreSQL password file or your environment's secret manager. A password file uses one `host:port:database:user:password` entry per connection and should have mode 600. Do not commit it. `psql` understands the `PG*` variables and standard PostgreSQL URIs. The `+psycopg` driver syntax is for SQLAlchemy.

For a new local development role, a database administrator can use the following when the role and database are both absent. Substitute an existing administrator role if the cluster does not use `postgres`. Do not grant superuser privileges to the application.

```zsh
createuser -h localhost -U postgres --login --pwprompt fds_app
createdb -h localhost -U postgres --owner=fds_app fake_detection_db
export PGUSER=fds_app
psql -h localhost -U fds_app -d fake_detection_db -c 'SELECT current_user;'
```

| PostgreSQL error | Recovery |
| --- | --- |
| `psql: command not found` | Install `brew install postgresql@17` and export the Homebrew path above in this shell. |
| Connection refused | Check `pg_isready -h localhost -p 5432` and `brew services list`. Start the installed major version. |
| Role does not exist | Inspect `psql -h localhost -U "$(id -un)" -d postgres -c '\du'` or use an existing administrator. Match `PGUSER` to a valid role. |
| Password authentication failed | Test `psql -h localhost -U "$PGUSER" -d fake_detection_db -W` and correct the connection settings. An application password is separate. |
| Database already exists | Skip `createdb` and run the initializer. |
| Relation missing | Verify `SELECT current_database(), current_user;` and run the initializer against that database. |
| Permission denied | Check database and schema ownership with `\l` and `\dn+`. Have the owner initialize the intended schema. |
| Port 5432 busy | Inspect `lsof -nP -iTCP:5432 -sTCP:LISTEN`. Use the intended cluster and match its port in both clients. |

### Inspect registered accounts and history

Run `psql -h localhost -d fake_detection_db` in Terminal 3. The following commands are for the `psql` prompt. They omit passwords, hashes and uploaded content.

```sql
\conninfo
\dt
\d users
SELECT COUNT(*) AS accounts FROM users;
SELECT id, name, email, created_at FROM users ORDER BY id;
SELECT u.id, u.email, COUNT(DISTINCT f.id) AS uploads,
       COUNT(d.id) AS analyses, MAX(d.created_at) AS latest
FROM users AS u
LEFT JOIN uploads AS f ON f.user_id = u.id
LEFT JOIN detection_results AS d ON d.upload_id = f.id
GROUP BY u.id, u.email
ORDER BY analyses DESC, u.id;
SELECT media_type, prediction, COUNT(*) AS results
FROM detection_results
GROUP BY media_type, prediction
ORDER BY media_type, prediction;
\q
```

If the app history is empty, check the exact account and spelling of the email. Older installations can contain separate accounts differing only by capitalization. The local maintenance utility resets a password for a matching ID and email. It preserves the user row. Run it only as the authorized administrator on a local database. It prompts twice and accepts at least 12 characters and at most 72 UTF-8 bytes.

```zsh
source .venv/bin/activate
read "account_id?Account ID: "
read "account_email?Exact account email: "
python -m backend.reset_local_password "$account_id" "$account_email"
```

### Password recovery

Open **Forgot password?** on the sign-in page. Enter the registered email with the same capitalization. Existing installations need `python3.11 manage.py database` once to create the `password_resets` table. Restart FastAPI after upgrading. Sessions issued before this upgrade require a fresh sign-in.

Once a sender is configured, users receive a single-use code at their registered email address. Paste the code in the browser, enter the new password twice and sign in again. Use at least 12 characters and at most 72 UTF-8 bytes. Codes expire after 15 minutes. Wait one minute before requesting another. Each new code replaces the previous one. The web API never returns a code. A successful reset ends previous sessions and preserves uploads and reports.

#### Gmail setup on a Mac

1. Install the updated requirements in the project virtual environment. If you already have the rest of the dependencies, run `.venv/bin/python -m pip install keyring==25.7.0` once. Start the updated backend.
2. In Finder, open [Configure Gmail.command](../scripts/Configure%20Gmail.command) in the scripts folder. Use a sender account you control. The assistant can open [Google App Passwords](https://myaccount.google.com/apppasswords). See [Google’s app password requirements](https://support.google.com/mail/answer/185833) if this option is missing.
3. Enter the 16-character Google app password in the private Mac prompt. Never enter your regular Google password. The assistant checks the SMTP login over STARTTLS and stores the app password in macOS Keychain under `FakeDetectionSystem SMTP`. Only the sender address goes into the ignored `.local/gmail-sender` file. Run the backend as the same macOS user.
4. Select **Send test** to verify delivery to the sender’s inbox. Then use **Forgot password?** with a registered mailbox you control. The updated backend reads the setting on each request. No restart is required after the assistant finishes.

To rotate the app password, run the assistant again. To disconnect the sender, remove the local sender file and the corresponding Keychain item and revoke the app password in the Google account. When changing senders, also revoke the previous sender’s app password.

#### Other SMTP providers and deployments

Set `SMTP_HOST`, `SMTP_FROM` and optionally `SMTP_PORT` in the backend environment. Port 587 uses STARTTLS and port 465 uses implicit TLS. For authenticated mail, provide `SMTP_USER` and `SMTP_PASSWORD` through your secret manager. Restart FastAPI and test with a mailbox you control. Keep these values out of browser configuration and version control. An explicit `SMTP_HOST` overrides Mac setup. An empty value disables email delivery.

For privacy, the request response is the same for known and unknown addresses. It confirms acceptance only. If a message is missing, check the exact capitalization, spam folder, provider delivery logs and backend log. When Google rejects a login, rerun setup with a valid app password.

#### Offline administrator recovery

If email is disabled, an authorized local administrator can issue a code from the project root in a private terminal. Run `.venv/bin/python -m backend.recovery_code` on macOS or Linux, or `.venv\Scripts\python.exe -m backend.recovery_code` on Windows. Verify the account owner before handing over the code.

Recovery requests and redemption attempts share a limit of 20 per client IP per 10 minutes per backend process. Use a shared rate limit at the gateway for multi-worker deployments. A separate database cooldown controls code issuance for each account.

### Back up and restore safely

Pause uploads before taking a consistent backup. Save both database records and the originals. Keep the backup outside the checkout and protect it like the originals.

```zsh
umask 077
backup="$HOME/fds-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$backup"
pg_dump -h localhost -Fc -d fake_detection_db -f "$backup/database.dump"
pg_restore --list "$backup/database.dump" | head -25
tar -czf "$backup/uploads.tar.gz" datasets/image datasets/text datasets/audio datasets/video
tar -tzf "$backup/uploads.tar.gz" | head
```

The archive can include local research files in those directories. Preserve any other paths referenced by legacy `uploads.file_path` rows. Validate a restore in a **new** database. In the same shell, use the variable `backup` above or set it to an existing backup folder.

```zsh
restore_db="fds_restore_$(date +%Y%m%d%H%M%S)"
createdb -h localhost "$restore_db"
pg_restore -h localhost -d "$restore_db" --no-owner --exit-on-error "$backup/database.dump"
psql -h localhost -d "$restore_db" -c '\dt'
mkdir -p "$backup/restore-preview"
tar -xzf "$backup/uploads.tar.gz" -C "$backup/restore-preview"
```

This leaves the active database intact. Restore retained files to their intended private location before reanalysis. Check absolute paths if moving machines.

## Ports and restarts

Control+C in the owning terminal is the cleanest stop. A backslash at the end of a shell line continues the command. If zsh is waiting for more input, press Control+C and re-enter the complete line.

```zsh
lsof -nP -iTCP:8000 -sTCP:LISTEN
lsof -nP -iTCP:3000 -sTCP:LISTEN
curl -fsS http://127.0.0.1:8000/
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000/login
```

Only a `LISTEN` row owns the port. Ignore browser connections marked `CLOSED`. If a working server is already running, use it. To inspect an abandoned server in zsh, enter its **numeric** PID when prompted. Literal angle brackets are shell redirection operators.

```zsh
read "server_pid?Numeric PID from lsof: "
if [[ "$server_pid" == <-> && "$server_pid" -gt 1 ]]; then
  ps -p "$server_pid" -o pid,ppid,command
  lsof -a -p "$server_pid" -d cwd
fi
```

Only if the output shows the intended project server and you want to stop it, run the next block in that same terminal. Repeat the listener check afterward.

```zsh
if [[ "$server_pid" == <-> && "$server_pid" -gt 1 ]]; then
  kill -TERM "$server_pid"
fi
```

Restart [the API and UI](../README.md#start-the-project). Restart PostgreSQL only when the service needs it. `brew services restart postgresql@17` interrupts all connections to that cluster. Check `pg_isready -h localhost -p 5432` afterward.

### Alternative API port

Keep the frontend on 3000 for the configured CORS origins. Run each block from the root in a separate terminal. Use a free API port consistently.

```zsh
source .venv/bin/activate
HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
```

```zsh
cd frontend
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001 npm run dev -- --hostname 127.0.0.1 --port 3000
```

```zsh
.venv/bin/python -m scripts.check_setup --live --api http://127.0.0.1:8001
open http://127.0.0.1:8001/docs
```

For a persistent client setting use `frontend/.env.local` with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8001`. Public client variables are visible to the browser. Keep secrets out of them. Restart Next.js after edits. Stick to one browser hostname because `localhost` and `127.0.0.1` have separate login storage.

### Production frontend

Stop the existing Next.js process before building. From the project root, run these commands. Set a custom `NEXT_PUBLIC_API_URL` before the build if necessary.

```zsh
cd frontend
npm ci
npm run lint
npm run build
npm run start -- --hostname 127.0.0.1 --port 3000
```

For a stale cache, first stop Next.js. Inside `frontend` rename the generated folder with `mv .next ".next.backup-$(date +%s)"` if it exists. Then rebuild. If `npm ci` reports an inconsistent lockfile, check `git diff -- package.json package-lock.json` before changing dependencies.

### Session signing

By default each backend process gets a random signing key. Existing browser sessions expire when it restarts. For consistent local sessions, create a private key once outside the repository. Run this block from the root **before** starting FastAPI in each new shell. It never prints the key.

```zsh
source .venv/bin/activate
mkdir -p "$HOME/.config/fds"
keyfile="$HOME/.config/fds/jwt"
if [[ ! -s "$keyfile" ]]; then
  (umask 077; python -c 'import secrets; print(secrets.token_urlsafe(48))' > "$keyfile")
fi
chmod 600 "$keyfile"
export JWT_SECRET_KEY="$(cat "$keyfile")"
```

Use a managed secret for shared deployments. Never reuse an old key from source history. Restart all workers together when changing keys. Sign in again afterward.

## Model files

Use the root virtual environment. The first model setup needs network access. A cached run can use `HF_HUB_OFFLINE=1` after all downloads have succeeded.

```zsh
source .venv/bin/activate
unset HF_HUB_OFFLINE
git lfs install
git lfs pull
git lfs ls-files
git lfs fsck
ls -lh backend/weights/image/deepfake_detector_v1/model.safetensors
python -m backend.evaluation.vision.install
python -m scripts.install_faces
python -m backend.evaluation.text.install
python -m scripts.check_setup --load-text
```

| Symptom | What to check |
| --- | --- |
| Tiny checkpoint or safetensors header error | Run `git lfs pull` and `git lfs fsck`. A source ZIP can contain pointers. Check disk space and LFS access if a fetch fails. |
| Missing image specialists | Verify `backend/weights/image/specialists/{generation,portrait}.json` and the LFS model from the same release. Run `unset IMAGE_SPECIALISTS IMAGE_MODEL` before retrying default settings. |
| Vision checksum mismatch | Check `backend/weights/image/{swin,guard,source}`. Move only the affected local download aside before re-running the installer. |
| No detector or landmarks | Run `python -m scripts.install_faces`. It checks `~/.insightface/models/buffalo_l/det_10g.onnx` and `2d106det.onnx`. Preserve a mismatched file under a different folder before retrying. |
| Text startup failure | Verify `backend/weights/text/signals.npz` and `reports/text/evaluation.json` are a matching pair. Check `e5`, `desklib` and the HC3 cache with `--load-text`. |
| Offline cache miss | Run `unset HF_HUB_OFFLINE`, repeat the relevant installer and start the API online once. Audio and video also need their startup assets. |
| Permission, timeout or HTTP 429 during download | Check the model host, proxy, access terms and free space. Honor rate limits before retrying. Avoid disabling TLS or hash verification. |
| Memory pressure or slow first request | Stop duplicate workers. Use one Uvicorn process without `--reload`. Re-run a smaller sample first. |
| Wav2Vec2 missing classifier or projector weights | The audio classifier head can be newly initialized. This setup cannot supply validated audio results. Check actual startup and route errors separately. |

For example, to repair a corrupt downloaded Guard folder, stop FastAPI, then run the following. The installer normally skips files that already exist. Never move your upload directory for this repair.

```zsh
mkdir -p .local/model-backups
mv backend/weights/image/guard ".local/model-backups/guard-$(date +%s)"
unset HF_HUB_OFFLINE
python -m backend.evaluation.vision.install
python -m scripts.check_setup
```

For a clean text encoder download, use the same approach with `backend/weights/text/e5` or `backend/weights/text/desklib` and the text installer. When the checks pass, restart the backend. The [API troubleshooting table](api.md#request-errors) covers errors after startup.

## Verification

Run from the repository root after installing the models. Use a disposable environment for tests. The API integration suites default to temporary SQLite databases. Never direct test database variables at your application database.

```zsh
source .venv/bin/activate
unset IMAGE_TEST_DATABASE_URL TEXT_TEST_DATABASE_URL
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
python -m unittest discover -s backend/tests/evaluation
python -m unittest backend.tests.test_preprocessing backend.tests.test_image_inference backend.tests.test_image_delivery backend.tests.test_image_origin backend.tests.test_vision_v3 backend.tests.test_model_loader
python -m unittest backend.tests.test_text_inference backend.tests.test_text_delivery
(cd frontend && npm run lint)
```

Two signature tests need an original signed AI-generated PNG supplied through `IMAGE_CREDENTIAL_FIXTURE`. Use an eligible private local fixture and keep it outside the repository. Older exploratory scripts under `backend/tests/image` assume local datasets. See the [image](../reports/image/v3.md) and [text](../reports/text/release.md) research guides for those workflows.
