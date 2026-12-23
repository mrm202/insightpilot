# utils/gdrive.py
import re
import httpx
from .logger import logger

def gdrive_to_direct(url: str) -> str:
    # logger.debug("Converting Google Drive URL: %s", url)
    match = re.search(r"/d/([a-zA-Z0-9_-]+)", url)
    if not match:
        logger.error("Invalid Google Drive file URL: %s", url)
        raise ValueError("Invalid Google Drive file URL")

    file_id = match.group(1)
    direct_url = f"https://drive.google.com/uc?id={file_id}&export=download"
    # logger.debug("Extracted file_id=%s, direct_url=%s", file_id, direct_url)
    return direct_url


async def download_file(url: str) -> bytes:
    # logger.debug("Starting file download from URL: %s", url)
    async with httpx.AsyncClient(
        timeout=60,
        follow_redirects=True,  # ✅ REQUIRED for Google Sheets
    ) as client:
        try:
            r = await client.get(url)
            # logger.debug("HTTP GET completed: status_code=%d, url=%s", r.status_code, r.url)
            r.raise_for_status()
            # logger.debug("Download successful, content_length=%d bytes", len(r.content))
            return r.content
        except httpx.HTTPStatusError as e:
            logger.error("HTTP error while downloading %s: %s", url, e)
            raise
        except Exception as e:
            logger.error("Unexpected error while downloading %s: %s", url, e)
            raise
