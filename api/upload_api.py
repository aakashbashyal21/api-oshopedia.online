import logging
import os
import py7zr  # Import for 7zip handling
from fastapi import FastAPI, File, UploadFile, HTTPException, APIRouter, BackgroundTasks
from sqlalchemy.orm import Session
from fastapi_sqlalchemy import db
from docx import Document
from fastapi.responses import JSONResponse
from db import crud, schemas  # Import CRUD operations and schemas
import shutil  # Import shutil for moving files
import tempfile
import uuid
from fastapi import BackgroundTasks

# Set up FastAPI app
router = APIRouter()

# Set up logging
logger = logging.getLogger('document_extraction')
logger.setLevel(logging.INFO)

# Clear any existing handlers
if logger.hasHandlers():
    logger.handlers.clear()

# Set up stream handler for logging
stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

UPLOAD_DIR = "/app/uploads/"
# Create the upload directory if it doesn't exist
PERSISTENT_STORAGE_DIR = "/app/uploads/hindi/"
EXTRACT_DIR = '/app/uploads/zip/'  # Destination for extracted files

os.makedirs(PERSISTENT_STORAGE_DIR, exist_ok=True)

def sanitize_filename(text):
    # Replace spaces with underscores and leave underscores unchanged
    sanitized_text = text.replace(" ", "_")
    return "".join(c if c.isalnum() or c in ['_', ' '] else "_" for c in sanitized_text).strip()

def extract_headings_content_to_separate_files(doc_path, book_id: int):
    logger.info(f"Opening document: {doc_path}")
    try:
        doc = Document(doc_path)
    except Exception as e:
        logger.error(f"Failed to open document: {e}")
        return []

    current_heading = None
    content_buffer = []
    chapters_info = []
    chapter_no = 1  # Start the chapter number from 1

    excluded_styles = ['Заголовок', 'Footer', '2Заголовок 2', 'Heading 3']

    for paragraph in doc.paragraphs:
        if paragraph.style.name.startswith('1Заголовок 1') or paragraph.style.name.startswith('Heading 1'):
            if current_heading and content_buffer:
                chapter_title = current_heading
                chapter_content = "\n".join(content_buffer)

                # Check if the chapter exists, if so, update it. Otherwise, create a new chapter
                existing_chapter = crud.get_chapter_by_title_and_book_id(chapter_title, book_id)
                if existing_chapter:
                    logger.info(f"Chapter '{chapter_title}' already exists, updating content.")
                else:
                    logger.info(f"Creating new chapter: {chapter_title}")
                    chapter = crud.create_chapter(
                        schemas.ChapterCreate(title=chapter_title, content=chapter_content),
                        book_id=book_id,
                        chapter_no=chapter_no
                    )
                    chapters_info.append({
                        "title": chapter_title, 
                        "content": chapter_content, 
                        "chapter_no": chapter_no
                    })

                # Clear buffer and increment chapter number
                content_buffer = []
                chapter_no += 1

            # Update the current heading without adding it to content_buffer
            current_heading = paragraph.text.strip()
            
            if not current_heading:
                logger.warning(f"Empty heading detected in document {doc_path} at chapter {chapter_no}")
                continue

            logger.info(f"Extracting heading: {current_heading}")

        # Continue adding non-heading content if we are within a chapter
        elif paragraph.style.name not in excluded_styles and current_heading:
            content_buffer.append(paragraph.text)

    # Handle the last chapter if there's any remaining content
    if current_heading and content_buffer:
        chapter_title = current_heading
        chapter_content = "\n".join(content_buffer)

        # Check if the last chapter exists, update it or create a new one
        existing_chapter = crud.get_chapter_by_title_and_book_id(chapter_title, book_id)
        if existing_chapter:
            logger.info(f"Chapter '{chapter_title}' already exists.")
        else:
            logger.info(f"Creating new chapter: {chapter_title}")
            chapter = crud.create_chapter(
                schemas.ChapterCreate(title=chapter_title, content=chapter_content),
                book_id=book_id,
                chapter_no=chapter_no
            )
            chapters_info.append({
                "title": chapter_title, 
                "content": chapter_content, 
                "chapter_no": chapter_no
            })

    return chapters_info



def extract_docx_from_folder(folder_path: str):
    books_info = []

    # Check if the directory exists
    if not os.path.isdir(folder_path):
        logger.error(f"The specified folder does not exist: {folder_path}")
        raise HTTPException(status_code=404, detail="The specified folder does not exist.")

    # Process files in the specified folder
    for file in os.listdir(folder_path):
        if file.endswith(".docx"):
            docx_path = os.path.join(folder_path, file)
            logger.info(f"Processing file: {docx_path}")

            # Move the file to persistent storage using shutil.move
            persistent_file_path = os.path.join(PERSISTENT_STORAGE_DIR, file)
            shutil.move(docx_path, persistent_file_path)  # Move the file

            title = os.path.splitext(file)[0]

            # Check if the book with the same title already exists
            existing_book = crud.get_book_by_title(title)
            if existing_book:
                logger.info(f"Book with title '{title}' already exists, updating the book info.")
                # Update the book info and assign the updated book to the 'book' variable
                book = crud.update_book(existing_book.id, schemas.BookUpdate(title=title, language="hin"))  # Specify language as needed
                logger.info(f"Book '{title}' has been updated.")
            else:
                # Create a new book entry using CRUD function
                book_data = schemas.BookCreate(title=title, language="hin")  # Specify language as needed
                book = crud.create_book(book_data, persistent_file_path)  # Save the persistent path

            # Proceed with chapter extraction after book update or creation
            chapters_info = extract_headings_content_to_separate_files(persistent_file_path, book.id)
            books_info.append({
                "book_id": book.id,
                "book_title": book.title,
                "chapters": chapters_info
            })

    return books_info

async def extract_file(archive_path: str):
    try:
        with py7zr.SevenZipFile(archive_path, mode='r') as archive:
            archive.extractall(path=EXTRACT_DIR)
        logger.info(f"Extraction completed successfully for {archive_path}")
    except Exception as e:
        logger.error(f"An error occurred while extracting {archive_path}: {str(e)}")

@router.post("/7zip/")
async def upload_7zip(background_tasks: BackgroundTasks, archive_file: UploadFile = File(...)):
    if not archive_file.filename.endswith(".7z"):
        raise HTTPException(status_code=400, detail="Please upload a valid 7z file.")

    try:
        # Generate a unique filename to avoid overwrites
        archive_filename = f"{uuid.uuid4()}_{archive_file.filename}"
        archive_path = os.path.join(UPLOAD_DIR, archive_filename)

        # Save the uploaded file
        with open(archive_path, "wb") as buffer:
            shutil.copyfileobj(archive_file.file, buffer)

        # Add the extraction task to the background
        background_tasks.add_task(extract_file, archive_path)

        return JSONResponse({"message": "File uploaded successfully, extraction is in progress."})
    except Exception as e:
        logger.error(f"An error occurred while processing the 7z file: {str(e)}")
        raise HTTPException(status_code=500, detail="An error occurred while processing the 7z file.")
    
@router.post("/run/")
async def process_7zip_from_container(file_path: str):
    try:
        
        full_path = f"{EXTRACT_DIR}{file_path}"  # Combine paths

        if not os.path.exists(full_path):
            logger.error(f"The specified full path does not exist: {full_path}")
            raise HTTPException(status_code=400, detail="The specified full path does not exist.")
        # Process the file directly
        books_info = extract_docx_from_folder(f"{full_path}")
        
        return JSONResponse(content={"books": books_info})
    
    except Exception as e:
        logger.error(f"An error occurred while processing the 7z file: {str(e)}")
        raise HTTPException(status_code=500, detail="An error occurred while processing the 7z file.")