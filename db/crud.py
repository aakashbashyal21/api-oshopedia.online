from sqlalchemy.orm import Session
from . import models, schemas
from fastapi_sqlalchemy import db
from sqlalchemy import desc, asc

def create_book(book: schemas.BookCreate, file_path: str):
    db_book = models.Book(
        title=book.title, 
        language=book.language, 
        file_path=file_path,
    )
    db.session.add(db_book)
    db.session.commit()
    db.session.refresh(db_book)
    return db_book

def get_books(db: Session):
    return db.session.query(models.Book).filter(models.Book.is_processed == False).all()

def create_chapter(chapter: schemas.ChapterCreate, book_id: int, chapter_no: int):
    db_chapter = models.Chapter(**chapter.model_dump(), book_id=book_id, chapter_no=chapter_no)
    db.session.add(db_chapter)
    db.session.commit()
    db.session.refresh(db_chapter)
    return db_chapter

def get_book_by_title(title: str):
    """
    Fetches a book from the database by its title.

    :param db: SQLAlchemy session to query the database
    :param title: The title of the book to search for
    :return: The book object if found, else None
    """
    return db.session.query(models.Book).filter(models.Book.title == title).first()
def get_book( book_id: int):
    return db.session.query(models.Book).filter(models.Book.id == book_id).first()

def get_book_chapter():
    chapters = (
        db.session.query(models.Chapter)
        .join(models.Book)
        .all()
    )

    return [
        {
            "book_id": chapter.book_id,
            "chapter_id": chapter.id,
            "chapter_title": chapter.title,
            "chapter_no": chapter.chapter_no,  # Include the chapter number in the response
            "book_name": chapter.book.title
        }
        for chapter in chapters
    ]

def get_chapter():
    return db.session.query(models.Chapter).all()

def update_book(book_id: int, book_update: schemas.BookUpdate):
    db_book = db.session.query(models.Book).filter(models.Book.id == book_id).first()
    
    if not db_book:
        return None  # Handle case where the book doesn't exist

    # Update the fields that are provided in the book_update object
    if book_update.title:
        db_book.title = book_update.title
    if book_update.file_path:
        db_book.file_path = book_update.file_path
    if book_update.language:
        db_book.language = book_update.language
    
    db.session.commit()
    db.session.refresh(db_book)
    
    return db_book

def update_book_processing_status(book_id: int, status: bool):
    db_book = db.session.query(models.Book).filter(models.Book.id == book_id).first()
    if db_book is None:
        return None
    db_book.is_processed = status
    db.session.commit()
    db.session.refresh(db_book)
    return db_book

def get_unprocessed_books():
    return db.session.query(models.Book).filter(models.Book.is_processed == False).all()

def get_processed_books():
    return db.session.query(models.Book).order_by(models.Book.title).all()

def get_chapters_by_book_id(book_id: int):
    return db.session.query(models.Chapter).filter(models.Chapter.book_id == book_id).all()

def get_chapter_by_chapter_id(chapter_id: int):
    chapter = (
        db.session.query(models.Chapter)
        .filter(models.Chapter.id == chapter_id)
        .join(models.Book)
        .first()
    )

    if chapter is None:
        return None

    return {
        "book_id": chapter.book_id,
        "id": chapter.id,
        "title": chapter.title,
        "chapter_no": chapter.chapter_no,  # Include the chapter number in the response
        "book_name": chapter.book.title,
        "content": chapter.content
    }

def update_chapter(chapter_id: int, chapter_data: schemas.ChapterUpdate):
    chapter = db.session.query(models.Chapter).filter(models.Chapter.id == chapter_id).first()

    if chapter is None:
        return None

    chapter.title = chapter_data.title
    chapter.content = chapter_data.content
    db.session.commit() 
    db.session.refresh(chapter)

    return {
        "id": chapter.id,
        "title": chapter.title,
        "chapter_no": chapter.chapter_no,  # Ensure the chapter number remains unchanged
        "content": chapter.content
    }
    
def get_chapter_by_title_and_book_id(title: str, book_id: int):
    return db.session.query(models.Chapter).filter(models.Chapter.title == title, models.Chapter.book_id == book_id).first()

async def get_docs_for_index(offset: int = 0, limit: int = 100):
    # Query the Books and related Chapters, sorted by Book ID and Chapter ID
    books_data = (
        db.session.query(models.Book, models.Chapter)
        .join(models.Chapter, models.Book.id == models.Chapter.book_id)
        .filter(models.Chapter.is_index == False)  # Add this line
        .order_by(desc(models.Book.id), asc(models.Chapter.id))
        .offset(offset)  # Use offset for pagination
        .limit(limit)    # Use limit for pagination
        .all()
    )

    # Process the query result to match the DocumentIndexModel structure
    document_index_data = []
    for book, chapter in books_data:
        title = (
            f"{book.hindi_title}, भाग {chapter.volume}"
            if book.language == "hin" and chapter.volume
            else book.hindi_title if book.language == "hin"
            else book.title
        )
        chapter_number = (
            f"अध्याय {chapter.chapter_no}" if book.language == "hin" else str(chapter.chapter_no)
        )

        document = {
            "document_id": chapter.id,
            "title": title,
            "language": book.language,
            "chapter_number": chapter_number,
            "content": chapter.content,  # Raw content as string
            "chapter_name": chapter.title,
            "volume": chapter.volume
        }
        
        document_index_data.append(document)
    
    return document_index_data


async def update_document_index_status(document_id: int, status: bool):
    document = db.session.query(models.Chapter).filter(models.Chapter.id == document_id).first()
    if document is None:
        return None
    document.is_index = status
    db.session.commit()
    db.session.refresh(document)
    return document