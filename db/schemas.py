# db/schemas.py

from pydantic import BaseModel
from typing import List, Optional
class ChapterBase(BaseModel):
    title: str
    content: str
class ChapterMinimal(BaseModel):
    id: int
    title: str

    class Config:
        from_attributes = True

class ChapterCreate(ChapterBase):
    pass
class ChapterUpdate(BaseModel):
    title: str
    content: str
class Chapter(ChapterBase):
    id: int
    book_id: int
    class Config:
        from_attributes = True

class BookBase(BaseModel):
    title: str
    language: str


class BookCreate(BookBase):
    pass

class Book(BookBase):
    id: int
    file_path: str
    chapters: List[Chapter] = []

    class Config:
        from_attributes = True
class BookUpdate(BaseModel):
    title: str = None
    file_path: str = None
    language: str = None

    class Config:
        from_attributes = True