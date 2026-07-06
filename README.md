# DALL-E Batch Generator + Google Drive Uploader

A small batch utility for generating images from a list of text prompts with
the OpenAI DALL-E 3 API, then uploading the results to Google Drive and
recording shareable links back into a spreadsheet. Useful for turning a
spreadsheet of prompts into a folder of images and a shareable link list with
a single pair of commands.

## How it works

1. `src/generate_images.py` reads prompts from column A of an Excel file,
   sends them to the OpenAI Images API concurrently (bounded by a semaphore,
   with exponential-backoff retries via `tenacity`), downloads each generated
   image to a local folder, and writes the local image path plus the model's
   revised prompt back into the spreadsheet.
2. `src/upload_to_drive.py` walks a local folder of files, uploads each one to
   a target Google Drive folder using a service-account, sets the file to be
   shareable via link, and writes a `file name -> shareable URL` mapping out
   to a new Excel file.

The two scripts are independent and run in sequence: generate images first,
then upload them.

## Setup

```bash
pip install -r requirements.txt
```

Environment variables required:

| Variable                          | Used by              | Description                                                        |
| ---------------------------------- | --------------------- | -------------------------------------------------------------------- |
| `OPENAI_API_KEY`                  | `generate_images.py` | Your OpenAI API key.                                                |
| `GOOGLE_APPLICATION_CREDENTIALS`  | `upload_to_drive.py`  | Path to a local Google Cloud service-account JSON key file.         |
| `GOOGLE_DRIVE_FOLDER_ID`          | `upload_to_drive.py`  | ID of the destination Google Drive folder (from its share URL).     |

The service-account JSON key is **not** included in this repo and must be
supplied locally. Create one in the Google Cloud Console (IAM & Admin ->
Service Accounts), share your target Drive folder with the service account's
email address, download its JSON key, and point
`GOOGLE_APPLICATION_CREDENTIALS` at that file. It is already covered by
`.gitignore` if you keep it in this directory — never commit it.

## Usage

```bash
# Generate images from the sample prompts and download them locally
python src/generate_images.py --input sample_prompts.xlsx --output-dir downloaded_images

# Upload the downloaded images to Google Drive and record shareable links
python src/upload_to_drive.py --image-dir downloaded_images --output uploaded_files.xlsx
```

`sample_prompts.xlsx` contains a few synthetic example prompts you can use to
try the pipeline end to end. Note that `generate_images.py` writes its results
back into the same input spreadsheet, matching the original script's
in-place-update behavior.
