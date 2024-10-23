
import os
import logging

from fastapi import FastAPI, Depends, HTTPException
from fastapi_sqlalchemy import db, DBSessionMiddleware
from fastapi.middleware.cors import CORSMiddleware
from db import models, opensearch_client, crud
from db.database import DATABASE_URL
from api import book_api, chapter_api, upload_api

logging.basicConfig(level=logging.INFO)

app = FastAPI()


# @app.on_event("startup")
# def on_startup():
#         opensearch_client.create_index()
        

# CORS configuration
origins = [
    "http://localhost:3000",  # Allow requests from this origin
]

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,  # List of origins that should be allowed
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods (GET, POST, etc.)
    allow_headers=["*"],  # Allow all headers
)

# Add the database middleware
app.add_middleware(DBSessionMiddleware, db_url=DATABASE_URL)

# Include the book API router
app.include_router(book_api.router, prefix="/api/books", tags=["books"])
app.include_router(chapter_api.router, prefix="/api/chapter", tags=["chapter"])
app.include_router(upload_api.router, prefix="/api/upload", tags=["zip"])

@app.get("/")
def root():
    return {"message": "hello world!"}  # Use a colon instead of a comma for key-value pairs

@app.get("/search/")
def search_books(q: str):
    
    print('\nSearch query:')

    print(q)

    query = {
        'size': 20,
        "query": {
            "bool": {
                "should": [
                    {
                        "match": {
                            "book_title": {
                                "query": q,
                                "analyzer": "english"
                            }
                        }
                    },
                    {
                        "match": {
                            "chapter_title": {
                                "query": q,
                                "analyzer": "custom_chapter_title_analyzer"
                            }
                        }
                    }
                ]
            }
        }
    }


    response = opensearch_client.search_book(query)
    print('\nSearch results:')
    print(response)
    return response

# Define the OpenSearch indexing function for each chapter
def index_chapter(book, chapter):
    document = {
        "book_title": book.title,
        "chapter_title": chapter.title
    }
    id = chapter.id  # Remove the comma here
    print(document)
    response = opensearch_client.index_book(
        id,
        document
    )
    print('\nAdding document:')
    print(response)

# Manual endpoint to trigger indexing of unprocessed books
@app.post("/index/books/")
def index_unprocessed_books():
    with db():
        unprocessed_books = crud.get_unprocessed_books()
        if not unprocessed_books:
            raise HTTPException(status_code=404, detail="No unprocessed books found.")
        
        for book in unprocessed_books:
            for chapter in book.chapters:
                index_chapter(book, chapter)
            # Mark book as processed in the database after all chapters are indexed
            crud.update_book_processing_status(book.id, True)
    
    return {"message": "Indexing complete"}
