import logging
import os
import py7zr  # Import for 7zip handling
from fastapi import FastAPI, File, UploadFile, HTTPException, APIRouter
from sqlalchemy.orm import Session
from fastapi_sqlalchemy import db
from docx import Document
from fastapi.responses import JSONResponse
from db import crud, schemas  # Import CRUD operations and schemas
import shutil  # Import shutil for moving files
import tempfile
import uuid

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
    
    excluded_styles = ['Заголовок', 'Footer', '2Заголовок 2', 'Heading3']

    for paragraph in doc.paragraphs:
        if paragraph.style.name.startswith('1Заголовок 1') or paragraph.style.name.startswith('Heading 1'):
            if current_heading and content_buffer:
                # Save the previous chapter
                chapter_title = current_heading
                chapter_content = "\n".join(content_buffer)
                
                # Create the chapter with the current chapter number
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

            # Update the current heading and add it to the content buffer
            current_heading = paragraph.text
            content_buffer.append(paragraph.text)  # Add the heading text to the content buffer
            logger.info(f"Extracting heading: {current_heading}")

        # Continue adding non-heading content if we are within a chapter
        elif paragraph.style.name not in excluded_styles and current_heading:
            content_buffer.append(paragraph.text)

    # Handle the last chapter if there's any remaining content
    if current_heading and content_buffer:
        chapter_title = current_heading
        chapter_content = "\n".join(content_buffer)
        
        # Create the last chapter with the current chapter number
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


def extract_docx_from_7zip(archive_path: str):
    books_info = []

    # Create a temporary directory to extract files
    with tempfile.TemporaryDirectory() as temp_dir:
        # Extract the 7z archive
        try:
            with py7zr.SevenZipFile(archive_path, mode='r') as archive:
                archive.extractall(path=temp_dir)
        except Exception as e:
            logger.error(f"Failed to extract 7zip file: {str(e)}")
            raise HTTPException(status_code=500, detail="Failed to extract 7zip file.")

        # Process extracted files
        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                if file.endswith(".docx"):
                    docx_path = os.path.join(root, file)
                    logger.info(f"Processing file: {docx_path}")
                    
                    # Move the file to persistent storage using shutil.move
                    persistent_file_path = os.path.join(PERSISTENT_STORAGE_DIR, file)
                    shutil.move(docx_path, persistent_file_path)  # Move the file
                    
                    title = os.path.splitext(file)[0]
                    # Check if the book with the same title already exists
                    existing_book = crud.get_book_by_title(title)
                    if existing_book:
                        logger.info(f"Book with title '{title}' already exists, skipping creation.")
                        continue  # Skip if the book already exists
                    
                    # Create a new book entry using CRUD function
                    book_data = schemas.BookCreate(title=title, language="hin")  # Specify language as needed
                    book = crud.create_book(book_data, persistent_file_path)  # Save the persistent path

                    chapters_info = extract_headings_content_to_separate_files(persistent_file_path, book.id)
                    books_info.append({
                        "book_id": book.id,
                        "book_title": book.title,
                        "chapters": chapters_info
                    })

    return books_info

@router.post("/7zip/")
async def upload_7zip(archive_file: UploadFile = File(...)):
    if not archive_file.filename.endswith(".7z"):
        raise HTTPException(status_code=400, detail="Please upload a valid 7z file.")
    
    try:
        # Ensure the upload directory exists
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        
        # Generate a unique filename to avoid overwrites
        archive_filename = f"{uuid.uuid4()}_{archive_file.filename}"
        archive_path = os.path.join(UPLOAD_DIR, archive_filename)
        
        # Save the uploaded file
        with open(archive_path, "wb") as buffer:
            shutil.copyfileobj(archive_file.file, buffer)
        
        # Process the saved file
        books_info = extract_docx_from_7zip(archive_path)
        
        # Optionally, remove the file after processing
        # os.remove(archive_path)
        
        return JSONResponse(content={"books": books_info})
    except Exception as e:
        logger.error(f"An error occurred while processing the 7z file: {str(e)}")
        raise HTTPException(status_code=500, detail="An error occurred while processing the 7z file.")

@router.post("/7zip-local/")
async def process_7zip_from_container():
    archive_path = "/app/uploads/osho_hindi_book.7z"
    
    # Check if the file exists in the /app folder
    if not os.path.exists(archive_path) or not archive_path.endswith(".7z"):
        raise HTTPException(status_code=400, detail="7z file not found or invalid in the /app folder.")
    
    try:
        # Process the file directly
        books_info = extract_docx_from_7zip(archive_path)
        
        return JSONResponse(content={"books": books_info})
    
    except Exception as e:
        logger.error(f"An error occurred while processing the 7z file: {str(e)}")
        raise HTTPException(status_code=500, detail="An error occurred while processing the 7z file.")