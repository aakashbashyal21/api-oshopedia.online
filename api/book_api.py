import os
from fastapi import APIRouter, File, UploadFile, HTTPException, Query
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session
import shutil
import fitz  # PyMuPDF
from sentence_transformers import SentenceTransformer
import logging
from db import crud, schemas
from pdf2image import convert_from_path
import pytesseract
from pydantic import BaseModel
from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.text.paragraph import Paragraph
import docx

import tempfile
from docx.oxml.shared import qn

router = APIRouter()

model = SentenceTransformer('distiluse-base-multilingual-cased-v2')

class Language(str, Enum):
    hindi = "hindi"
    english = "english"

class BookCreate(BaseModel):
    title: str
    language: Language
    original_filename: str
    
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

def sanitize_filename(filename):
    unsafe_chars = [';', ':', '!', "*", '/', '\\', '|', ',', '<', '>', '"', "'"]
    for char in unsafe_chars:
        filename = filename.replace(char, '_')
    return filename

def extract_bookmarks(pdf_path):
    logger.info(f"Extracting bookmarks from {pdf_path}")
    doc = fitz.open(pdf_path)
    toc = doc.get_toc()
    bookmarks = [(level, title, page) for level, title, page in toc if level == 1]
    logger.info(f"Found {len(bookmarks)} bookmarks")
    return bookmarks

def ocr_pdf_pages(pdf_path, start_page, end_page, language='english'):
    logger.info(f"Performing OCR on pages {start_page} to {end_page} of {pdf_path}")
    images = convert_from_path(pdf_path, first_page=start_page, last_page=end_page)
    full_text = ""

    # Set the Tesseract language based on the input
    if language.lower() == 'hindi':
        tesseract_lang = 'hin'  # Hindi + English for better recognition
    else:
        tesseract_lang = 'eng'  # Default to English

    logger.info(f"Using Tesseract language setting: {tesseract_lang}")

    for i, image in enumerate(images):
        text = pytesseract.image_to_string(image, lang=tesseract_lang).strip()
        if text:
            full_text += text + "\n"
        logger.info(f"OCR completed for page {start_page + i}")

    return full_text.strip()

def extract_text_from_pdf(pdf_path, start_page, end_page, use_ocr=True, language='english'):
    logger.info(f"Extracting text from pages {start_page} to {end_page} of {pdf_path}")
    if use_ocr:
        return ocr_pdf_pages(pdf_path, start_page, end_page, language)
    
    doc = fitz.open(pdf_path)
    full_text = ""
    for page_num in range(start_page - 1, end_page):  # PyMuPDF uses 0-based indexing
        page = doc[page_num]
        
        # Define margins to exclude (in points)
        top_margin = 100  # Increased to exclude headers
        bottom_margin = 80  # Increased to exclude footers (including page numbers)
        left_margin = 72
        right_margin = 72

        # Create a new rectangle that excludes margins
        clip_rect = fitz.Rect(
            left_margin,
            top_margin,
            page.rect.width - right_margin,
            page.rect.height - bottom_margin
        )

        # Extract text excluding headers, footers, and page numbers
        text = page.get_text("text", clip=clip_rect)
        full_text += text + "\n\n"
    
    doc.close()
    logger.info(f"Text extraction completed for pages {start_page} to {end_page}")
    return full_text

def process_chapters(pdf_path, bookmarks, use_ocr=True, language='english'):
    logger.info(f"Extracting chapters from {pdf_path}")
    chapter_contents = {}
    total_pages = fitz.open(pdf_path).page_count
    logger.info(f"Total pages in PDF: {total_pages}")
    for i, (level, title, start_page) in enumerate(bookmarks):
        end_page = bookmarks[i+1][2] - 1 if i+1 < len(bookmarks) else total_pages
        logger.info(f"Processing Chapter {i+1}: '{title}' (Pages {start_page} to {end_page})")
        chapter_content = extract_text_from_pdf(pdf_path, start_page, end_page, use_ocr, language)
        chapter_contents[i+1] = {
            'start_page': start_page,
            'end_page': end_page,
            'title': title,
            'content': chapter_content
        }
        logger.info(f"Completed processing Chapter {i+1}")
    logger.info(f"Finished processing all chapters. Total chapters: {len(chapter_contents)}")
    return chapter_contents

def process_pdf(pdf_path, use_ocr=True, language='english'):
    logger.info(f"Processing PDF {pdf_path}")   
    bookmarks = extract_bookmarks(pdf_path)
    if not bookmarks:
        logger.warning(f"No bookmarks found in the PDF {pdf_path}")
        return None
    return process_chapters(pdf_path, bookmarks, use_ocr, language)

# Example of extracting the file name without extension
def get_file_name_without_extension(filename):
    return os.path.splitext(filename)[0]

def process_docx(docx_path, language='english'):
    logger.info(f"Processing DOCX {docx_path}")
    
    bookmarks = extract_docx_toc(docx_path)  # Extract table of contents from DOCX
    
    if not bookmarks:
        logger.warning(f"No table of contents found in DOCX {docx_path}")
        return None
    
def extract_table_of_contents(file_path,language='english'):
    # Open docx file with python-docx
    document = docx.Document(file_path)
    
    # Extract body elements
    body_elements = document._body._body
    
    # Extract those wrapped in <w:r> tag
    rs = body_elements.xpath('.//w:r')
    
    # Check if style is hyperlink (toc)
    table_of_content = []
    for r in rs:
        # Check if the run has a hyperlink style
        if r.style and r.style.name == "Hyperlink":
            # Extract the text from the run
            text = r.text
            if text.strip():  # Only add non-empty strings
                table_of_content.append(text)
                
    print(table_of_content)
    return table_of_content

def extract_docx_toc(doc):
    toc = []
    for element in doc.element.body:
        if isinstance(element, CT_P):
            paragraph = Paragraph(element, doc)
            if paragraph.style.name.startswith('TOC'):
                toc.append(paragraph.text)
        elif isinstance(element, CT_Tbl):
            break
    return toc

def process_chapters_docx(doc, bookmarks, language='english'):
    """
    Process chapters in the DOCX file based on the extracted bookmarks (TOC).
    """
    logger.info(f"Extracting chapters from DOCX")
    chapter_contents = {}

    for i, (level, title, start_page) in enumerate(bookmarks):
        # Determine the end page based on the next TOC entry or the end of the document
        end_page = bookmarks[i+1][2] - 1 if i+1 < len(bookmarks) else len(doc.paragraphs) - 1
        
        logger.info(f"Processing Chapter {i+1}: '{title}' (Paragraphs {start_page} to {end_page})")
        
        # Extract the chapter content between the start and end paragraphs
        chapter_content = extract_content_from_docx(doc, start_page, end_page)
        
        # Store the chapter content with additional metadata
        chapter_contents[i+1] = {
            'start_page': start_page,
            'end_page': end_page,
            'title': title,
            'content': chapter_content
        }
        
        logger.info(f"Completed processing Chapter {i+1}")
    
    return chapter_contents

@router.post("/upload/", response_model=List[schemas.Book])
async def upload_books(
    language: Language = Query(..., description="Select language: hindi or english"),
    use_ocr: bool = Query(True, description="Use OCR for text extraction"),
    files: List[UploadFile] = File(...)
):
    logger.info(f"Received upload request for books in language: {language.value}")
    language_folder = f"/app/uploads/{language.value}"  # Match Docker volume path
    os.makedirs(language_folder, exist_ok=True)
    logger.info(f"Ensured language folder exists: {language_folder}")


    books = []
    
    for file in files:
        file_name_without_extension = get_file_name_without_extension(file.filename)
        safe_title = sanitize_filename(file_name_without_extension)        
        file_extension = os.path.splitext(file.filename)[1]
        file_location = os.path.join(language_folder, f"{safe_title}{file_extension}")
        logger.info(f"Saving file to: {file_location}")

        try:
            with open(file_location, "wb+") as file_object:
                shutil.copyfileobj(file.file, file_object)
            logger.info(f"File saved successfully: {file_location}")
        except Exception as e:
            logger.error(f"Error saving file: {str(e)}")
            raise HTTPException(status_code=500, detail="Error saving uploaded file")

        try:
            book = crud.create_book(
                BookCreate(
                    title=safe_title,
                    language=language.value,
                    original_filename=file.filename
                ), 
                file_location
            )
            books.append(book)
            logger.info(f"Book entry created in database with ID: {book.id}")
        except Exception as e:
            logger.error(f"Error creating book entry in database: {str(e)}")
            raise HTTPException(status_code=500, detail="Error creating book entry in database")
    
    return books

@router.post("/process-unprocessed/")
async def process_unprocessed_books():
    unprocessed_books = crud.get_unprocessed_books()
    
    if not unprocessed_books:
        logger.info("No unprocessed books found")
        return {"message": "No unprocessed books found"}

    for book in unprocessed_books:
        file_location = book.file_path  # Ensure this matches your storage scheme
        file_extension = os.path.splitext(file_location)[1].lower()  # Get file extension
        logger.info(f"Processing unprocessed book ID: {book.id}, file extension: {file_extension}")
        
        try:
            # Get existing chapters for this book from the database
            existing_chapters = {chapter.start_page for chapter in crud.get_chapters_by_book_id(book.id)}

            # Process the file based on its extension
            if file_extension == '.pdf':
                logger.info(f"Processing PDF file for book ID: {book.id}")
                chapter_info = process_pdf(file_location, use_ocr=True, language=book.language)

            elif file_extension == '.docx':
                logger.info(f"Processing DOCX file for book ID: {book.id}")
                chapter_info = extract_table_of_contents(file_location, book.language)

            else:
                logger.warning(f"Unsupported file type: {file_extension} for book ID: {book.id}")
                continue  # Skip unsupported file types


             # If chapters were extracted, save them to the database
            if chapter_info:
                for chapter_num, info in chapter_info.items():
                    # Check if this chapter has already been processed
                    if info['start_page'] not in existing_chapters:
                        logger.info(f"Creating chapter {chapter_num} for book ID: {book.id}")
                        crud.create_chapter(
                            schemas.ChapterCreate(
                                title=info['title'],
                                content=info['content'],
                                start_page=info['start_page'],
                                end_page=info['end_page'],
                            ),
                            book.id
                        )
                # Update processing status only if all chapters are processed
                crud.update_book_processing_status(book.id, True)
                logger.info(f"Updated processing status to complete for book ID: {book.id}")
            else:
                crud.update_book_processing_status(book.id, False)
                logger.info(f"Failed to process book ID: {book.id}")
        except Exception as e:
            logger.error(f"Error processing book ID {book.id}: {str(e)}")
            crud.update_book_processing_status(book.id, False)

    return {"message": "Processed all unprocessed books"}

@router.get("/")
async def get_books():
    books = crud.get_processed_books()
    return books


@router.get("/{book_id}/chapters", response_model=list[schemas.ChapterMinimal])
async def get_chapters_by_book_id(book_id: int):
    chapters = crud.get_chapters_by_book_id(book_id)
    if not chapters:
        raise HTTPException(status_code=404, detail="Chapters not found")
    return chapters

@router.get("/chapters/{chapter_id}", response_model=schemas.Chapter)
async def get_chapter_by_id(chapter_id: int):
    chapter = crud.get_chapter(chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return chapter

from fastapi.responses import FileResponse

@router.get("/download/{id}", response_class=FileResponse)
async def download_book_by_id(id: int):
    """
    Download the book by book_id.
    """
    # Fetch the book from the database using its ID
    book = crud.get_book(id)
    
    if not book:
        logger.error(f"Book with ID {id} not found")
        raise HTTPException(status_code=404, detail="Book not found")
    
    file_path = book.file_path  # Assuming file_path is stored in the database
    
    # Check if the file exists at the file_path
    if not os.path.exists(file_path):
        logger.error(f"File not found at path: {file_path}")
        raise HTTPException(status_code=404, detail="File not found")
    
    file_name = os.path.basename(file_path)
    logger.info(f"Returning file for download: {file_path}")
    
    # Serve the file as a downloadable response
    return FileResponse(path=file_path, filename=file_name, media_type='application/octet-stream')

@router.post("/upload")
async def upload_book(book_id: int, file: UploadFile = File(...)):
    # Validate book existence
    book = crud.get_book(book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    # Create a temporary file to save the uploaded file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as temp_file:
        temp_file_path = temp_file.name
        # Write the contents of the uploaded file to the temporary file
        temp_file.write(await file.read())

    # Extract content from the DOCX file
    try:
        doc = Document(temp_file_path)
        for chapter in book.chapters:
            start_page = int(chapter.start_page)
            end_page = int(chapter.end_page)
            content = extract_content_from_docx(doc, start_page, end_page)            
            crud.update_chapter(chapter.id, schemas.ChapterUpdate(title=chapter.title, content=content))

        # Update the book processing status
        crud.update_book_processing_status(book_id, True)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # Remove the temporary file
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)

    return {"detail": "Content extracted and updated successfully"}

def extract_content_from_docx(doc: Document, start_page: int, end_page: int) -> str:
    """Extract content from the DOCX file based on specified page ranges."""
    content = ""
    for i, paragraph in enumerate(doc.paragraphs):
        if start_page <= i <= end_page:
            content += paragraph.text + "\n"
    return content
