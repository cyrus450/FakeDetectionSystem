[![AI Authenticity — the dashboard cycles through a portrait, film strip, waveform and open book](docs/assets/hologram.gif)](#inside-the-application)

# Fake Detection System

Analyze a photo or a piece of English writing, inspect the evidence behind the result and download a private PDF or JSON report. **Vision V3** distinguishes image generation from possible face edits and checks signed creation records. **Text v1.1** scores passages and shows how the different models contributed. Either system can request review.

[Interface preview](#inside-the-application) · [First installation](#first-installation) · [Restart and recovery](docs/operations.md) · [Swagger walkthrough](#test-an-upload-in-swagger) · [API recipes](docs/api.md) · [Inside the models](#inside-the-models) · [Measured results](#measured-results) · [Repository map](#repository-map)

## Quick start on macOS

Use Python 3.11, Node.js 26, PostgreSQL 17 and Git LFS. Plan for **15–20 GB of free disk space** for a fresh installation, caches and temporary files. **16 GB RAM or more** is a practical recommendation for running the models together. These are planning estimates. The first setup needs internet access and downloads several GB of public model files. Review the [usage terms](#scope-and-data-handling) first.

### Install once

Install the Xcode command line tools and [Homebrew](https://brew.sh/) first. Run in Terminal or VS Code.

```zsh
brew install git git-lfs python@3.11 node postgresql@17 ffmpeg libsndfile
git lfs install
git clone https://github.com/cyrus450/FakeDetectionSystem.git
cd FakeDetectionSystem
export PATH="$(brew --prefix postgresql@17)/bin:$PATH"
brew services start postgresql@17
pg_isready -h localhost -p 5432
```

When PostgreSQL reports `accepting connections`, run the following from the repository root. Existing users can run the same setup after pulling changes. Stop local project servers first.

```zsh
python3.11 manage.py setup
```

Setup creates or reuses `.venv`, installs Python packages, rebuilds `frontend/node_modules` from the lockfile, creates the default database if missing and initializes missing tables. It fetches LFS files, checks model files, loads the English encoders and prepares the experimental media caches. It never trains models. Existing tables are preserved. For a custom database, [create it and set DATABASE_URL](docs/operations.md#custom-connections) first.

### Start, stop and restart

```zsh
python3.11 manage.py start
```

Wait for **Ready**, then open the [app](http://127.0.0.1:3000) or [Swagger UI](http://127.0.0.1:8000/docs). Register a local account. Press **Ctrl+C** once to stop the two servers launched by this command. PostgreSQL stays running. Repeat the start command to restart. Stop the app before running the memory-intensive checks below.

| Task | Command |
| --- | --- |
| Check the schema, installed files and English encoders | `python3.11 manage.py check` |
| Install missing models or retry an interrupted download | `python3.11 manage.py models` |
| Back up mismatched installer files and reinstall | `python3.11 manage.py repair` |
| Initialize missing tables | `python3.11 manage.py database` |
| Allow Hugging Face network access at startup | `python3.11 manage.py start --online` |
| Use a different backend port | `python3.11 manage.py start --api-port 8001` |
| Check running services from a second terminal | `.venv/bin/python -m scripts.check_setup --live` |

[Linux and Windows setup](docs/install.md) · [Recovery and verification](docs/install.md#recovery) · [Manual installation](#first-installation) · [Automated checks](https://github.com/cyrus450/FakeDetectionSystem/actions)

## Start the project

**Already installed?** Open the project folder in VS Code and create two integrated terminals. Start each at the repository root. These commands use the local Homebrew PostgreSQL 17 setup on macOS. For a new checkout, complete [first installation](#first-installation) first.

### Terminal 1 · Database and FastAPI

```zsh
source .venv/bin/activate
export PATH="$(brew --prefix postgresql@17)/bin:$PATH"
pg_isready -h localhost -p 5432 || brew services start postgresql@17
psql -h localhost -d fake_detection_db -c 'SELECT current_database(), current_user;'
HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Leave this running. Wait for Uvicorn to say it is running on port 8000. If you see `address already in use`, [check which service owns the port](docs/operations.md#ports-and-restarts) before starting another copy.

### Terminal 2 · Next.js

```zsh
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open [the web app](http://127.0.0.1:3000), [register](http://127.0.0.1:3000/register) or [sign in](http://127.0.0.1:3000/login). Try [Image analysis](http://127.0.0.1:3000/upload/image) or [Text analysis](http://127.0.0.1:3000/upload/text). The [history page](http://127.0.0.1:3000/history) reopens saved reports.

[Forgot password?](http://127.0.0.1:3000/forgot-password) Use the exact email you registered with. For existing installations, run `python3.11 manage.py database` once before restarting the backend. Administrators can [configure a Gmail sender on macOS or use an SMTP provider](docs/operations.md#password-recovery). Once configured, users receive reset codes in their inbox and finish in the browser.

### Terminal 3 · Optional checks

```zsh
source .venv/bin/activate
python -m scripts.check_setup --live
curl -fsS http://127.0.0.1:8000/
curl -fsS http://127.0.0.1:8000/models/ | python -m json.tool
open http://127.0.0.1:8000/docs
```

A healthy root response includes `"status": "running"`. The setup check also verifies the schema, local model files and an anonymous authentication check. Some vision models load on the first request. Confirm them with an actual upload. The initial text model load can fail separately while the API still responds.

**To restart**, press Control+C in the frontend and backend terminals. Repeat the first two blocks. PostgreSQL can stay running. If you previously ran `npm run start`, [rebuild the production frontend](docs/operations.md#production-frontend) to see changed code. With the default temporary signing key, sign in again after restarting FastAPI.

## First installation

The reference environment is macOS on Apple Silicon, Python 3.11.13, PostgreSQL 17 and Node.js 26 with npm. Use Python 3.11 and the committed npm lockfile. PyTorch chooses Apple Metal, CUDA or CPU in that order when available. Allow several gigabytes for dependencies, Git LFS and model caches. The first installation requires internet access.

> [!IMPORTANT]
> This is a local research system. Check the [model and dataset terms](#scope-and-data-handling) before downloading weights or deploying it. Audio and video are experimental. Use the image and English text workflows for the evaluated reports.

### 1. Get the code and large model files

Install the Xcode command line tools if `xcode-select -p` fails, then use [Homebrew](https://brew.sh/) in a macOS terminal. On other systems, install equivalent tools and use the [PostgreSQL instructions](docs/operations.md#postgresql) for your role.

```zsh
brew install git git-lfs python@3.11 node postgresql@17 ffmpeg libsndfile
git lfs install
git clone https://github.com/cyrus450/FakeDetectionSystem.git
cd FakeDetectionSystem
git lfs pull
git lfs fsck
git lfs ls-files
```

If you already have a checkout, run the last three commands inside it. You should see two `model.safetensors` entries. A GitHub source ZIP can contain small LFS pointers. Use a clone for the model files.

In VS Code, choose **File → Open Folder** and select `FakeDetectionSystem`, or run `code .` if the VS Code shell command is installed. Use **Python: Select Interpreter** to select `.venv/bin/python` after the next step.

### 2. Install Python and JavaScript dependencies

```zsh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
(cd frontend && npm ci)
```

### 3. Create the local PostgreSQL database

The default connection uses `localhost`, port `5432`, the database `fake_detection_db` and your local PostgreSQL role. Homebrew normally creates a role matching the account that initialized the cluster. Use [custom connections](docs/operations.md#custom-connections) if yours differs.

```zsh
export PATH="$(brew --prefix postgresql@17)/bin:$PATH"
brew services start postgresql@17
pg_isready -h localhost -p 5432
createdb -h localhost fake_detection_db
python -m backend.database.init_db
psql -h localhost -d fake_detection_db -c '\dt'
```

Wait for `accepting connections` before running `createdb`. On an existing database skip `createdb`. The initializer creates missing tables and preserves existing rows. It does not migrate incompatible columns. Expect seven tables including `users`, `uploads`, `detection_results` and the four report and review tables.

### 4. Install the remaining model files

Run from the project root with the virtual environment active. The repository includes the small fitted coefficients. The installers retrieve larger assets into local directories and caches. No training datasets or private examples are needed to start the application.

```zsh
unset HF_HUB_OFFLINE
export TOKENIZERS_PARALLELISM=false
python -m backend.evaluation.vision.install
python -m scripts.install_faces
python -m backend.evaluation.text.install
python -m scripts.check_setup --load-text
```

The face installer extracts the detector and the 106-point landmark model from the official InsightFace archive and checks both hashes. The text installer can need substantial memory. Run it before starting the API.

### 5. Start online once

```zsh
TOKENIZERS_PARALLELISM=false python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The application also starts audio and video loaders. This first run can fetch Wav2Vec2 and TorchVision assets. Start [Terminal 2](#terminal-2--nextjs) and run the checks above. Once all caches are ready you can use the offline Hugging Face startup command. `HF_HUB_OFFLINE` controls the Hugging Face client only.

## Test an upload in Swagger

1. Open [Swagger UI](http://127.0.0.1:8000/docs). [ReDoc](http://127.0.0.1:8000/redoc) and the [OpenAPI schema](http://127.0.0.1:8000/openapi.json) are available too.
2. For a new account, expand **POST /auth/register**, choose **Try it out**, enter `name`, `email` and a unique `password` in the JSON body, then **Execute**. Existing users can skip this step.
3. **POST /auth/login** takes just `email` and `password`. Copy the returned `access_token` value without quotes. In **Authorize → HTTPBearer**, paste the token alone. Swagger adds the bearer prefix.
4. Run **GET /auth/me**. A successful response identifies the signed-in account. A 401 usually means the session has expired, the API restarted or the bearer token was missing.
5. In **POST /detect/image**, select the original JPEG, PNG or WebP in `file`. In **POST /detect/text**, either paste English prose in `text` or upload a TXT, DOCX or searchable PDF in `file`. Leave the other field unset. Use at least 80 words to exercise the normal scoring path.
6. Copy the returned **detection_id**. Reopen the report with **GET /detect/image/{detection_id}** or **GET /detect/text/{detection_id}**. Choose the PDF or JSON endpoint. For text, set `extension` to `pdf` or `json` and optionally enable `redact`.
7. Check **GET /history/** and **GET /dashboard/**. The new analysis should belong to your account. See [terminal examples and feedback](docs/api.md) for the same flow with curl.

## Inside the application

These screenshots show the current frontend with sample account data. Select any image to see it at full size.

| Sign in | Dashboard |
| --- | --- |
| [![Sign in](docs/assets/login.webp)](docs/assets/login.webp) | [![Dashboard](docs/assets/dashboard.webp)](docs/assets/dashboard.webp) |

| Image analysis | Text analysis |
| --- | --- |
| [![Image analysis](docs/assets/upload-image.webp)](docs/assets/upload-image.webp) | [![Text analysis](docs/assets/upload-text.webp)](docs/assets/upload-text.webp) |

| File upload | Model registry |
| --- | --- |
| [![File upload](docs/assets/upload.webp)](docs/assets/upload.webp) | [![Model registry](docs/assets/models.webp)](docs/assets/models.webp) |

```mermaid
flowchart LR
    UI["Next.js workspace"] --> API["FastAPI + bearer auth"]
    CLI["Swagger or curl"] --> API
    API --> V["Vision V3"]
    API --> T["English text v1.1"]
    API --> A["Experimental audio and video"]
    V --> S["Account history"]
    T --> S
    A --> S
    S --> DB[("PostgreSQL")]
    S --> R["Saved image and text reports"]
    R --> E["PDF and JSON"]
    R --> F["Image feedback"]
    F --> Q["Consent and human review"]
    Q --> C["Optional account calibration"]
```

## Inside the models

### Vision V3

**Where did the image come from?** The service checks the file contents and orientation, preserves the original bytes and hashes the upload. It checks Content Credentials against a pinned trust list. A trusted AI creation or edit declaration takes priority. Unsigned camera tags, HDR fields and editor credits give context. The service can report a known signer even when the precise generator version is unknown.

**What do the pixels suggest?** A frozen SigLIP encoder feeds separate generation and portrait classifiers. OpenFake SwinV2, Guard, native crops and a random forest over 22 pixel measurements provide additional evidence. A fitted logistic blend uses nonnegative weights, then an isotonic curve calibrates the generation score. A dominant face enables a separate edit check. The nine overlapping region windows are diagnostic views.

**When does it ask for review?** Low support, model disagreement, missing specialists and failed verification can lead to review. The nominal leading-score threshold is 75%. An older V2 abstention adds a stricter photo check. A signed declaration has no numeric confidence. A likely camera photo can still have a later AI-assisted edit.

[Vision V3 technical guide](reports/image/v3.md) · [Full measurements](reports/image/v3.json) · [Decision code](backend/ai/image/origin/v3.py) · [Specialist training](reports/image/specialists.md)

### English text v1.1

The reader extracts English prose and divides it into passages. HC3 RoBERTa, E5 Small and Desklib DeBERTa contribute encoder scores. The system also uses 13 writing-style measurements, character patterns and E5 features. A fitted logistic model combines the signals per passage. The document score is a word-weighted average.

The human range ends near **22.05%** AI score and the AI range begins near **95.23%**. The interval in between requires review. Short passages, limited evidence and mixed signals have separate handling. A 98% score cannot establish authorship or the percentage of words written by a model. Review source material, drafting history and context.

[Text technical guide](reports/text/release.md) · [Evaluation](reports/text/evaluation.json) · [Document extraction tests](reports/text/documents.json) · [Scoring code](backend/ai/text/calibration.py)

### Audio and video

The experimental audio route preprocesses recordings for Wav2Vec2. Its base checkpoint can initialize new classification weights. A loaded model provides no evidence of trained deepfake performance. The current video inference path samples frames, runs an image classifier and aggregates frame votes and confidence. The separate ResNet startup entry does not represent an evaluated temporal detector. **No audio or video accuracy claim is made.** Both upgrades follow the [deferred V3.1 plan](reports/image/v3.1-plan.md).

## Measured results

Binary accuracy forces a choice at 50% on every example. The product uses more conservative review rules. Read the two columns together. Each row describes one sample, and some reuse examples.

| Task and sample | Files or excerpts | Binary accuracy | Sent to review | Automatic errors |
| --- | ---: | ---: | ---: | ---: |
| Vision · OpenFake final | 296 | 97.97% | 42 | 0 |
| Vision · SegDeep new | 96 | 83.33% | 44 | 2 |
| Vision · GenImage prior | 240 | 75.42% | 78 | 10 |
| Text · DetectRL-X | 2,000 | 95.05% | 399 | 6 |
| Text · TextSight | 689 | 94.78% | 111 | 13 |
| Text · MAGE paraphrased | 600 | 84.17% | 248 | 29 |

**Important limits.** V3 improved on OpenFake but regressed from 87.92% to 75.42% on GenImage. Of 128 resized phone photos, 96 were accepted and 32 sent to review. On low-light LICAM crops, 14 of 180 were falsely flagged. TextSight contained 633 human and 56 AI excerpts. Only 13 AI excerpts were automatically flagged, 31 went to review and 12 were missed. Its balanced accuracy was 79.25%. No benchmark predicts the reliability of an individual upload. See [image results](reports/image/v3.md) and [text results](reports/text/release.md) for sample construction and limitations.

## Repository map

| Path | Purpose |
| --- | --- |
| [backend/app](backend/app) · [backend/api](backend/api) | FastAPI startup, CORS and HTTP routes |
| [backend/ai](backend/ai) | Preprocessing, model loaders, inference, scoring and evidence |
| [backend/services](backend/services) | Uploads, account history, PDF exports and feedback |
| [backend/database](backend/database) · [backend/models](backend/models) | PostgreSQL sessions, SQLAlchemy tables and response schemas |
| [backend/evaluation](backend/evaluation) · [reports](reports) | Reproducible experiments, calibration and release measurements |
| [backend/tests](backend/tests) | Delivery, model and evaluation tests |
| [frontend/src](frontend/src) | Next.js pages, typed API clients, state and report components |
| [scripts](scripts) · [docs](docs) | Setup checks, face installation, operations and API examples |

## Scope and data handling

- Original uploads are retained on the API host. PostgreSQL stores accounts, metadata, results, report snapshots and feedback. Protect the database and upload folders together. A report can contain previews, text and face landmarks.
- Reports require the owning account. Use the text redaction option before sharing. No automatic global training runs on uploads or unverified feedback. [Feedback and rollback](docs/api.md#feedback-and-reanalysis) explain the separate review process.
- Run locally on loopback. Before any shared deployment, plan for TLS, a persistent signing key, restricted origins, retention, access control and the applicable data and model licenses.
- [OpenFake](https://huggingface.co/datasets/ComplexDataLab/OpenFake), [SwinV2](https://huggingface.co/bendavidsteel/openfake-swinv2-base), [InsightFace](https://github.com/deepinsight/insightface#license) and the other checkpoints have their own terms. Some restrict commercial use. See the linked release notes for training data and model credits.

**Stuck?** The [operations guide](docs/operations.md) covers ports, PostgreSQL users, backups, password recovery, model repair, memory, authentication, uploads and the test suite.
