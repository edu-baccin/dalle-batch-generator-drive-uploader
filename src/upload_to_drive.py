"""Upload every file in a local folder to Google Drive and record shareable links.

Authenticates with a Google Cloud service account, uploads each file found in
the source folder to a target Drive folder, makes it shareable via link, and
writes a mapping of file name to shareable URL out to an Excel file.

Usage:
    python upload_to_drive.py [--image-dir downloaded_images] [--output uploaded_files.xlsx]

Requires the following environment variables:
    GOOGLE_APPLICATION_CREDENTIALS  Path to a service-account JSON key file.
    GOOGLE_DRIVE_FOLDER_ID          ID of the destination Google Drive folder.
"""

import argparse
import os

import pandas as pd
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

DEFAULT_IMAGE_DIR = "downloaded_images"
DEFAULT_OUTPUT = "uploaded_files.xlsx"
SCOPES = ["https://www.googleapis.com/auth/drive"]


def get_credentials():
    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not creds_path:
        raise RuntimeError(
            "GOOGLE_APPLICATION_CREDENTIALS environment variable is not set. "
            "Point it at your local service-account JSON key file."
        )
    return Credentials.from_service_account_file(creds_path, scopes=SCOPES)


def get_folder_id():
    folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID")
    if not folder_id:
        raise RuntimeError(
            "GOOGLE_DRIVE_FOLDER_ID environment variable is not set. "
            "Set it to the destination Google Drive folder's ID."
        )
    return folder_id


def upload_to_drive(file_path, drive_service, folder_id):
    file_metadata = {
        "name": os.path.basename(file_path),
        "parents": [folder_id],
    }
    media = MediaFileUpload(file_path)
    file = (
        drive_service.files().create(body=file_metadata, media_body=media, fields="id").execute()
    )
    file_id = file.get("id")

    # Make the file shareable via link.
    drive_service.permissions().create(
        fileId=file_id,
        body={"type": "anyone", "role": "reader"},
    ).execute()

    return f"https://drive.google.com/file/d/{file_id}/view"


def run(image_dir, output_file):
    creds = get_credentials()
    folder_id = get_folder_id()
    drive_service = build("drive", "v3", credentials=creds)

    print(f"Image folder set to: {image_dir}")
    file_data = []

    for file_name in os.listdir(image_dir):
        print(f"Processing file: {file_name}")
        file_path = os.path.join(image_dir, file_name)

        if os.path.isfile(file_path):
            url = upload_to_drive(file_path, drive_service, folder_id)
            file_data.append([file_name, url])
            print(f"File {file_name} uploaded and URL retrieved\n")

    df = pd.DataFrame(file_data, columns=["File Name", "Google Drive URL"])
    df.to_excel(output_file, index=False)
    print(f"Dataframe created and saved to {output_file}")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--image-dir",
        default=DEFAULT_IMAGE_DIR,
        help="Directory containing the files to upload.",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help="Excel file to write the name-to-URL mapping into.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    run(args.image_dir, args.output)


if __name__ == "__main__":
    main()
