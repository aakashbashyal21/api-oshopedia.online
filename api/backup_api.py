from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import os
import subprocess

router = APIRouter()

# Paths to the original dump file and the compressed .7z file
DUMP_FILE_PATH = "/app/uploads/OshoPediaDb_backup.dump"
COMPRESSED_FILE_PATH = "/app/uploads/OshoPediaDb_backup.7z"


@router.get("/download-backup")
def download_backup():
    """
    API endpoint to compress and download the database backup file.
    """
    if not os.path.exists(DUMP_FILE_PATH):
        raise HTTPException(status_code=404, detail="Backup file not found")
    
    # Compress the file if the .7z version doesn't exist or is outdated
    if not os.path.exists(COMPRESSED_FILE_PATH) or os.path.getmtime(DUMP_FILE_PATH) > os.path.getmtime(COMPRESSED_FILE_PATH):
        try:
            subprocess.run(["7z", "a", "-mx=9", COMPRESSED_FILE_PATH, DUMP_FILE_PATH], check=True)
        except subprocess.CalledProcessError:
            raise HTTPException(status_code=500, detail="Failed to compress backup file")
    
    return FileResponse(COMPRESSED_FILE_PATH, filename="OshoPediaDb_backup.7z", media_type="application/x-7z-compressed")
