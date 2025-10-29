import os
from supabase import create_client, Client

# --- Supabase Setup ---
url: str = os.environ.get("SUPABASE_URL")
key: str = os.environ.get("SUPABASE_SERVICE_KEY")
supabase: Client = create_client(url, key)

BUCKET_NAME = "resumes_and_interviews"


def upload_file(file_path: str, destination_name: str) -> str:
    try:
        bucket = supabase.storage.from_(BUCKET_NAME)
        
        # 🧹 Try deleting if file already exists (prevents 409 conflict)
        try:
            bucket.remove([destination_name])
        except Exception as e:
            print(f"⚠️ File not found before upload: {e}")

        with open(file_path, "rb") as f:
            bucket.upload(destination_name, f)

        public_url = bucket.get_public_url(destination_name)
        print(f"✅ Uploaded {file_path} → {destination_name}")
        return public_url

    except Exception as e:
        print(f"❌ Error uploading to Supabase: {e}")
        return None



def download_file(file_name: str, download_path: str) -> bool:
    """
    Download a file from Supabase storage.
    Saves to the given local path.
    Returns True if successful, False otherwise.
    """
    try:
        res = supabase.storage.from_(BUCKET_NAME).download(file_name)

        if not res:
            print(f"⚠️ File not found in Supabase: {file_name}")
            return False

        # Some SDK versions return bytes, others return response-like objects
        data = res if isinstance(res, (bytes, bytearray)) else res.read()

        with open(download_path, "wb") as f:
            f.write(data)

        print(f"✅ Downloaded {file_name} → {download_path}")
        return True

    except Exception as e:
        print(f"❌ Error downloading from Supabase: {e}")
        return False
