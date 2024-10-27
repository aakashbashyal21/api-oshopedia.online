# db/models.py

from sqlalchemy import Column, Integer, String, Text, ForeignKey, Boolean, UnicodeText
from sqlalchemy.orm import relationship
from .database import Base

class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    volume = Column(Integer)
    hindi_title = Column(String)
    language = Column(String, index=True)
    file_path = Column(String)
    is_processed = Column(Boolean, default=False)
    chapters = relationship("Chapter", back_populates="book")

class Chapter(Base):
    __tablename__ = "chapters"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    content = Column(UnicodeText)  # Explicit Unicode handling
    chapter_no = Column(Integer)
    file_path = Column(String)
    is_index = Column(Boolean, default=False)
    is_sync = Column(Boolean, default=False)
    book_id = Column(Integer, ForeignKey("books.id"))
    book = relationship("Book", back_populates="chapters")