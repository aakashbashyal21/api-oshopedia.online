from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import os

router = APIRouter()

# Path to the backup file
BACKUP_FILE_PATH = "/backup/OshoPediaDb_backup.dump"

@router.get("/download-backup")
def download_backup():
    """
    API endpoint to download the database backup file.
    """
    if not os.path.exists(BACKUP_FILE_PATH):
        raise HTTPException(status_code=404, detail="Backup file not found")
    
    return FileResponse(BACKUP_FILE_PATH, filename="OshoPediaDb_backup.dump", media_type="application/octet-stream")
