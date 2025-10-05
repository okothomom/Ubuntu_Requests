import requests
import os
import sys
import hashlib
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Set

# --- Configuration ---
DOWNLOAD_DIR = "Fetched_Images"
MAX_WORKERS = 5  # Limit for concurrent downloads (Ubuntu: Community strength in collaboration)
VALID_IMAGE_MIMES = {'image/jpeg', 'image/png', 'image/gif', 'image/webp'}

class ImageFetcher:
    """
    A robust class for downloading and managing images from multiple URLs.
    Implements security, deduplication, and concurrent fetching.
    """
    
    def __init__(self, directory: str = DOWNLOAD_DIR):
        # Set the target directory
        self.directory = directory
        # Set to store SHA256 hashes of already downloaded files (Ubuntu: Sharing without redundancy)
        self.downloaded_hashes: Set[str] = set()
        
    def _create_download_directory(self) -> None:
        """
        Creates the download directory if it does not exist.
        """
        try:
            # exist_ok=True prevents an error if the directory already exists
            os.makedirs(self.directory, exist_ok=True)
        except OSError as e:
            # Handle potential OS-level errors (Ubuntu: Respect failure gracefully)
            print(f"❌ Critical Error: Could not create directory '{self.directory}': {e}", file=sys.stderr)
            raise # Re-raise to halt if saving is impossible

    def _calculate_sha256(self, content: bytes) -> str:
        """
        Calculates the SHA-256 hash of the image content for duplicate detection.
        """
        return hashlib.sha256(content).hexdigest()

    def _get_filename_and_type(self, url: str, response: requests.Response) -> tuple[str, str] | None:
        """
        Extracts filename and content type, applying necessary precautions.
        """
        # 1. Precautions: Check HTTP Headers (Respect/Security)
        content_type = response.headers.get('Content-Type', '').split(';')[0].strip().lower()
        if content_type not in VALID_IMAGE_MIMES:
            print(f"🚫 Security Precaution: Denied URL ({url}) due to non-image Content-Type: {content_type}")
            return None, None

        # 2. Extract Filename
        parsed_url = urlparse(url)
        filename = os.path.basename(parsed_url.path)

        # Fallback to a timestamped filename if none is available or clean
        if not filename or '.' not in filename:
            ext = content_type.split('/')[-1] if '/' in content_type else 'jpg'
            # Use the hash as a unique part for robustness
            filename = f"{self._calculate_sha256(response.content)[:8]}.{ext}"
        
        return filename, content_type

    def fetch_image(self, url: str) -> Dict:
        """
        Downloads a single image, handling all errors and checks.
        """
        result = {"url": url, "status": "FAILED", "path": None, "reason": "Unknown error"}
        
        try:
            # Fetch the image content (Community: Connecting to the web)
            # Use a timeout (Respect) and check for non-GET content
            response = requests.get(url, timeout=10)
            response.raise_for_status() # Raise exception for 4xx/5xx status codes

            # Check if headers and filename are valid (Security Precaution & Practicality)
            filename, content_type = self._get_filename_and_type(url, response)
            if not filename:
                result["reason"] = f"Failed security/mime check or filename extraction"
                return result

            # Calculate hash of content (Duplicate Prevention)
            file_content = response.content
            content_hash = self._calculate_sha256(file_content)

            # Check for duplicates (Sharing: Organised and non-redundant)
            if content_hash in self.downloaded_hashes:
                result["status"] = "SKIPPED"
                result["reason"] = "Duplicate image detected"
                return result
            
            # Save the image
            filepath = os.path.join(self.directory, filename)
            with open(filepath, 'wb') as f:
                f.write(file_content)

            # Update state after successful save
            self.downloaded_hashes.add(content_hash)
            
            result["status"] = "SUCCESS"
            result["path"] = filepath
            result["reason"] = f"Downloaded. Size: {len(file_content)} bytes"
            
        except requests.exceptions.RequestException as e:
            result["reason"] = f"Connection Error (Respect): {e}"
        except Exception as e:
            result["reason"] = f"Local Error: {e}"
            
        return result

    def download_multiple(self, urls: List[str]) -> List[Dict]:
        """
        Main orchestration function using a thread pool for concurrency.
        (Ubuntu: A person is a person through other persons - Community/Collaboration)
        """
        # Ensure the directory exists before starting any work
        self._create_download_directory()

        print(f"Starting {len(urls)} concurrent downloads with {MAX_WORKERS} workers...")
        
        all_results = []
        # Use ThreadPoolExecutor for concurrent execution
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            # Submit all tasks to the pool
            future_to_url = {executor.submit(self.fetch_image, url): url for url in urls}
            
            # Iterate through completed tasks as they finish
            for future in as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    result = future.result()
                    all_results.append(result)
                except Exception as exc:
                    # Handle exceptions that may occur inside the thread
                    all_results.append({"url": url, "status": "FAILED", "path": None, "reason": f"Thread Error: {exc}"})
                    
        return all_results

def main():
    """Main execution block to run the ImageFetcher."""
    print("Welcome to the Ubuntu Image Fetcher")
    print("A tool for mindfully collecting images from the web\n")
    
    # Example URLs for demonstration
    # 1. Valid URL
    # 2. Valid URL (Duplicate of 1)
    # 3. Invalid Host (Connection Error)
    # 4. Valid URL, different file
    # 5. URL that returns HTML/JSON (Security Precaution Check)
    example_urls = [
        "https://upload.wikimedia.org/wikipedia/commons/4/4e/Ubuntu_Logo_2022.svg",
        "https://upload.wikimedia.org/wikipedia/commons/4/4e/Ubuntu_Logo_2022.svg", # Duplicate
        "http://nonexistent-server-to-fail.com/image.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/3/3b/Ubuntu-12-04-desktop.png",
        "https://jsonplaceholder.typicode.com/posts/1" # Non-image content
    ]
    
    print(f"The program will attempt to fetch {len(example_urls)} example URLs.\n")
    
    # Get user input for URLs or use the examples
    user_urls_input = input("Enter image URLs separated by spaces (or press Enter to use examples): ")
    if user_urls_input.strip():
        urls_to_fetch = [u.strip() for u in user_urls_input.split() if u.strip()]
    else:
        urls_to_fetch = example_urls
    
    if not urls_to_fetch:
        print("No URLs provided. Exiting.")
        return

    fetcher = ImageFetcher()
    results = fetcher.download_multiple(urls_to_fetch)

    print("\n--- Summary of Results ---")
    success_count = 0
    
    # Print results in the specified format
    for res in results:
        status = res["status"]
        if status == "SUCCESS":
            print(f"✓ Successfully fetched: {os.path.basename(res['path'])}")
            print(f"✓ Image saved to {res['path']}")
            success_count += 1
        elif status == "SKIPPED":
            print(f"⚠️ Skipped URL ({res['url']}): {res['reason']}")
        else: # FAILED
            print(f"❌ Failed URL ({res['url']}): {res['reason']}")
            
    print("\nConnection strengthened. Community enriched.")
    print(f"Total processed: {len(results)}. Successful saves: {success_count}.")

if __name__ == "__main__":
    main()
