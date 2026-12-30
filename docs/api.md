# API walkthrough

[Quick start](../README.md#start-the-project) · [Local Swagger](http://127.0.0.1:8000/docs) · [Operations](operations.md)

The running server describes its request schemas at [openapi.json](http://127.0.0.1:8000/openapi.json). Run examples in one zsh terminal at the project root with the backend already running. Use a local development account. Successful uploads and reanalysis create records in that account.

## Routes

| Action | Method and route | Body or option |
| --- | --- | --- |
| Server check | `GET /` | Public |
| Model registry | `GET /models/` | Public, some models register on first use |
| Create account | `POST /auth/register` | JSON with name, email and password |
| Sign in | `POST /auth/login` | JSON with email and password |
| Request recovery | `POST /auth/forgot-password` | JSON with `email`. Returns 202 and delivery mode `local` or `email` |
| Reset password | `POST /auth/reset-password` | JSON with `email`, single-use `code` and new `password` |
| Current user | `GET /auth/me` | Bearer token |
| Image | `POST /detect/image` | Multipart `file`, JPEG, PNG or WebP, 10 MiB and 25 MP maximum |
| Text | `POST /detect/text` | Multipart `text` or `file`, TXT, DOCX or text PDF |
| Audio | `POST /detect/audio` | Experimental, WAV, MP3, M4A or FLAC up to 50 MiB |
| Video | `POST /detect/video` | Experimental, MP4, MOV, AVI or MKV up to 500 MiB |
| Saved analysis | `GET /detect/{kind}/{id}` | Use `image` or `text` and a detection ID |
| Exports | `GET /detect/{kind}/{id}/report.pdf` or `report.json` | Text accepts `?redact=true` |
| Feedback | `GET`, `PUT` or `DELETE /detect/image/{id}/feedback` | The PUT body contains the correction |
| Reanalyze | `POST /detect/image/{id}/reanalyze` | Requires a retained original |
| History and summary | `GET /history/` and `GET /dashboard/` | Only the authenticated account |

Send the bearer token for every account, detection and history request after login. Use the normal image endpoint for all uploads. The old development-only `/upload-test` route is no longer registered.

## Sign in without putting a password in shell history

Register once in the [web app](http://127.0.0.1:3000/register) or [Swagger](../README.md#test-an-upload-in-swagger). The next block asks for your credentials in the terminal and keeps the token in a shell variable. Use a trusted local URL. Keep tracing off and avoid printing the token.

```zsh
source .venv/bin/activate
export API=http://127.0.0.1:8000
TOKEN="$(python - <<'PY'
import getpass, os, requests, sys
with open('/dev/tty') as terminal:
    print('Account email: ', file=sys.stderr, end='', flush=True)
    email = terminal.readline().strip()
password = getpass.getpass('Account password: ')
r = requests.post(os.environ['API'] + '/auth/login', json=dict(email=email, password=password), timeout=15)
r.raise_for_status()
print(r.json()['access_token'])
PY
)"
fds_request() {
  if [[ -z "$TOKEN" ]]; then
    echo "Sign in first" >&2
    return 1
  fi
  printf 'Authorization: Bearer %s\n' "$TOKEN" | curl --fail-with-body -sS --header @- "$@"
}
fds_request "$API/auth/me"
```

Login failure usually means incorrect credentials or a stopped server. Check the exact email including case. For authorized local account recovery see [password reset](operations.md#password-recovery). Repeat login after restarting the API if it uses the temporary signing key.

## Run two analyses

Choose a photo you can store locally. Enter an absolute path without extra quotes at the prompt. The script creates a private directory outside the source tree. Each run uses a fresh directory.

```zsh
umask 077
out="$(mktemp -d "$HOME/fds-reports.XXXXXX")"
read "photo?Path to a JPEG, PNG or WebP: "
fds_request -F "file=@$photo" "$API/detect/image" -o "$out/image.json"
image_id="$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["detection_id"])' "$out/image.json")"
echo "Image detection $image_id"
```

Use one text input at a time. The example passage is for testing transport and scoring. No particular verdict is expected.

```zsh
passage='On the first Saturday of each month the library opens its workshop to anyone who needs to repair a bicycle. Volunteers keep a box of spare parts by the door. Last week a visitor brought in a folding bike with a loose brake cable. We spent the morning fitting a new cable and checking the wheels. By noon she was ready to ride home. She returned later with three unused inner tubes and a bag of apples for everyone who had stayed to help clean the benches.'
fds_request --form-string "text=$passage" "$API/detect/text" -o "$out/text.json"
text_id="$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["detection_id"])' "$out/text.json")"
echo "Text detection $text_id"
```

Alternatively, send `fds_request -F "file=@$HOME/Downloads/essay.pdf" "$API/detect/text" -o "$out/document.json"`. Use the ID returned by that request to export the document. The reader supports UTF-8 TXT, DOCX paragraphs and tables, and extractable PDF text. Limits include 5 MiB, 80 PDF pages, 100,000 characters and 12,000 words. Scans need text extraction before submission. Check multi-column reading order.

## Inspect and download

```zsh
fds_request "$API/history/" -o "$out/history.json"
fds_request "$API/dashboard/" -o "$out/dashboard.json"
fds_request "$API/detect/image/$image_id" -o "$out/saved-image.json"
fds_request "$API/detect/image/$image_id/report.pdf" -o "$out/image-report.pdf"
fds_request "$API/detect/image/$image_id/report.json" -o "$out/image-report.json"
fds_request "$API/detect/text/$text_id/report.pdf?redact=true" -o "$out/text-redacted.pdf"
fds_request "$API/detect/text/$text_id/report.json?redact=true" -o "$out/text-redacted.json"
file "$out"/*.pdf
open "$out"
```

Use **detection_id**, which identifies one analysis. An upload ID identifies the upload row. The normal export reads the saved snapshot. Text redaction removes the original name, digest and source text, while retaining statistics and identifiers. The original API response in the example directory still contains submitted text. Treat that directory and all image exports as private.

## Feedback and reanalysis

Open [Review past images](http://127.0.0.1:3000/upload/image/review). Select only the images you want to reanalyze. The app saves fresh results and keeps earlier reports available. A legacy result may have no saved report or accessible original.

```zsh
fds_request "$API/detect/image/$image_id/feedback"
```

To request review of an uncertain case, the following **saves or replaces** the correction on that detection. Only use it on an example you intend to flag. The example leaves learning consent off.

```zsh
fds_request -X PUT -H 'Content-Type: application/json' \
  --data '{"label":"unsure","source":"","note":"Please check the original.","consent":false}' \
  "$API/detect/image/$image_id/feedback"
```

Labels include `photograph`, `conventional`, `generated`, `facial_edit`, `ai_edited`, `partial`, `edited` and `unsure`. A correction starts pending. An approved matching hash can identify a reviewed copy. The original prediction is preserved. To withdraw a correction you can use the feedback form. The corresponding request is `fds_request -X DELETE "$API/detect/image/$image_id/feedback"`.

To run a fresh analysis on a retained original and save its new response, use the following.

```zsh
fds_request -X POST "$API/detect/image/$image_id/reanalyze" -o "$out/reanalysis.json"
unset TOKEN
unfunction fds_request
```

### Local reviewer and account calibration

Only run these maintenance commands as the local database operator. Confirm the database target first. Use the account's numeric user ID. The reviewer list supplies detection IDs, revisions and calibration versions. Never treat model predictions or unverified votes as labels.

```zsh
source .venv/bin/activate
read "account_id?Account ID: "
python -m backend.evaluation.vision.review list --user "$account_id"
```

After verifying the evidence, use exactly one action, `approve` or `reject`. Only explicit opt-ins with a definite label can be approved. A changed correction needs fresh review.

```zsh
read "decision?approve or reject: "
read "result_id?Detection ID: "
read "revision?Current revision from the list: "
if [[ "$decision" == approve || "$decision" == reject ]]; then
  python -m backend.evaluation.vision.review "$decision" --user "$account_id" --id "$result_id" --revision "$revision"
fi
```

Training fits a personal score adjustment. It needs unique hashes, at least 30 training and 10 holdout files **per class**, compatible policies and no contradictory labels. Partial, uncertain and signed AI cases are excluded from score fitting. See the [V3 release rules](../reports/image/v3.md) before proceeding.

```zsh
python -m backend.evaluation.vision.review train --user "$account_id"
python -m backend.evaluation.vision.review list --user "$account_id"
```

Inspect the before and after metrics and the holdout size. To activate a passing version, enter the calibration version ID, distinct from the detection ID.

```zsh
read "calibration_id?Approved calibration version ID: "
python -m backend.evaluation.vision.review promote --user "$account_id" --id "$calibration_id"
```

To disable an active adjustment, run `python -m backend.evaluation.vision.review rollback --user "$account_id"`. This leaves the shared V3 policy intact.

## Request errors

| Symptom | How to recover |
| --- | --- |
| Connection refused | Run `curl -fsS http://127.0.0.1:8000/` and check [listeners](operations.md#ports-and-restarts). |
| Browser network or CORS error | Keep the UI at `http://127.0.0.1:3000` or `http://localhost:3000`. Confirm `NEXT_PUBLIC_API_URL`, then restart dev or rebuild production. |
| 401 | Sign in again. In Swagger paste only the raw token. In curl send exactly one `Bearer` prefix. |
| 404 on a report | Check ownership, the detection ID, media type and whether the older row has a stored report. |
| 400, 413 or 422 | Inspect the response detail, the file size, decoded pixel count, file type and request field names. Send multipart data rather than a JSON string to detection endpoints. |
| Image format mismatch | On macOS run `file "$photo"` and `sips -g format -g pixelWidth -g pixelHeight "$photo"`. Keep the untouched original. For unsupported formats, create a separate JPEG with `sips -s format jpeg "$photo" --out "$out/converted.jpg"`. Re-encoding may remove credentials or change visual evidence. |
| Reanalysis unavailable | Check the saved file path, read permissions and integrity. If the original is gone, upload a retained original as a new analysis. |
| Text cannot be read | Use English prose, provide text in exactly one field and check the extracted content. Encrypted or image-only PDFs require a readable copy. |
| Needs review or inconclusive | This is a valid result. Inspect the model warnings, source record and document coverage. Preserve the result when independent evidence is unavailable. |
| 500 or 503 | Inspect the backend terminal, run `python -m scripts.check_setup --live` and try a small supported fixture. Check database permissions, available disk and local model caches. Keep private uploads and tokens out of shared logs. |
