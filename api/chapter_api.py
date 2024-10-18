import os
from fastapi import APIRouter, File, UploadFile, HTTPException, Query
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session
import shutil

import logging
from db import crud, schemas
from pydantic import BaseModel

router = APIRouter()
    
# Logging setup
# Logging setup
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s', filename='app.log', filemode='a')
logger = logging.getLogger(__name__)

# Create a console handler with a higher log level
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Create a file handler with the same formatter as the console
file_handler = logging.FileHandler('app.log', mode='a')
file_handler.setLevel(logging.INFO)

# Define a formatter
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

# Set the formatter for both handlers
console_handler.setFormatter(formatter)
file_handler.setFormatter(formatter)

# Add the handlers to the logger
logger.addHandler(console_handler)
logger.addHandler(file_handler)

@router.get("/")
async def get_chapter():
    chapter = crud.get_book_chapter()
    return chapter

@router.get("/{chapter_id}")
async def get_chapter_by_id(chapter_id: int):
    chapter = crud.get_chapter_by_chapter_id(chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return chapter

@router.put("/{chapter_id}")
async def update_chapter(chapter_id: int, chapter: schemas.ChapterUpdate):
    updated_chapter = crud.update_chapter(chapter_id, chapter)
    
    if updated_chapter is None:
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    return {"message": "Chapter updated successfully", "chapter": updated_chapter}