"""Batch-generate images with the OpenAI DALL-E 3 API from prompts in an Excel file.

Reads a list of prompts from column A of an input spreadsheet, fires the
requests concurrently (bounded by a semaphore) with automatic retries, downloads
each resulting image to a local folder, and writes the image path plus the
model's revised prompt back into the spreadsheet.

Usage:
    python generate_images.py [--input sample_prompts.xlsx] [--output-dir downloaded_images]

Requires the OPENAI_API_KEY environment variable to be set.
"""

import argparse
import asyncio
import os
from datetime import datetime

import httpx
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_random_exponential

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

DEFAULT_INPUT = "sample_prompts.xlsx"
DEFAULT_IMAGE_DIR = "downloaded_images"
MAX_PARALLEL_CALLS = 10
REQUEST_TIMEOUT = 60


def build_headers():
    if not OPENAI_API_KEY:
        raise RuntimeError(
            "OPENAI_API_KEY environment variable is not set. "
            "Export it before running this script."
        )
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {OPENAI_API_KEY}",
    }


class ProgressLog:
    def __init__(self, total):
        self.total = total
        self.done = 0

    def increment(self):
        self.done += 1

    def __repr__(self):
        return f"Done runs {self.done}/{self.total}."


def fetch_prompts(file):
    data = pd.read_excel(file)
    return data.iloc[:, 0].tolist()


async def download_image(url, image_path):
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        if response.status_code == 200:
            with open(image_path, "wb") as f:
                f.write(response.content)
        else:
            print(f"Failed to download image from {url}")


@retry(
    wait=wait_random_exponential(min=1, max=60),
    stop=stop_after_attempt(10),
    before_sleep=print,
    retry_error_callback=lambda _: None,
)
async def get_completion(
    index, prompt, client, semaphore, headers, image_dir, datetime_str, progress_log
):
    try:
        async with semaphore:
            print(f"Sending request for index: {index}")
            response = await client.post(
                "https://api.openai.com/v1/images/generations",
                headers=headers,
                json={
                    "model": "dall-e-3",
                    "prompt": prompt,
                    "n": 1,
                    "size": "1024x1792",
                    "quality": "hd",
                },
            )

            if response.is_error:
                print(f"Error Response at index {index}: {response.text}")
                return index, "Error", ""

            response_json = response.json()
            image_url = response_json["data"][0]["url"]
            revised_prompt = response_json["data"][0].get("revised_prompt", "")

            image_path = os.path.join(image_dir, f"image_{index}_{datetime_str}.png")
            await download_image(image_url, image_path)

            progress_log.increment()
            print(f"{progress_log} | Image saved for index: {index}")

            return index, image_path, revised_prompt
    except Exception as e:
        print(f"Exception at index {index}: {e}")
        return index, "Exception", ""


async def get_completion_list(
    prompts, headers, image_dir, datetime_str, max_parallel_calls, timeout
):
    semaphore = asyncio.Semaphore(value=max_parallel_calls)
    progress_log = ProgressLog(len(prompts))

    async with httpx.AsyncClient(timeout=timeout) as client:
        completion_results = await asyncio.gather(
            *[
                get_completion(
                    index,
                    prompt,
                    client,
                    semaphore,
                    headers,
                    image_dir,
                    datetime_str,
                    progress_log,
                )
                for index, prompt in enumerate(prompts)
            ],
            return_exceptions=True,
        )

    return completion_results


async def run(input_file, image_dir):
    headers = build_headers()
    os.makedirs(image_dir, exist_ok=True)

    prompts = fetch_prompts(input_file)
    datetime_str = datetime.now().strftime("%Y%m%d_%H%M%S")

    responses = await get_completion_list(
        prompts, headers, image_dir, datetime_str, MAX_PARALLEL_CALLS, REQUEST_TIMEOUT
    )

    df = pd.read_excel(input_file)
    for result in responses:
        if not isinstance(result, tuple):
            # A retry-exhausted call (None) or a bubbled-up exception.
            print(f"Skipping unusable result: {result}")
            continue
        index, image_path, revised_prompt = result
        df.at[index, "Image Path"] = image_path
        df.at[index, "Revised Prompt"] = revised_prompt
    df.to_excel(input_file, index=False)

    print("All responses received and file updated.")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", default=DEFAULT_INPUT, help="Path to the input Excel file of prompts."
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_IMAGE_DIR,
        help="Directory to save downloaded images into.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    asyncio.run(run(args.input, args.output_dir))


if __name__ == "__main__":
    main()
