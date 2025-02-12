
import os
import logging
import requests
import re

from fastapi import FastAPI, Depends, HTTPException
from fastapi_sqlalchemy import db, DBSessionMiddleware
from fastapi.middleware.cors import CORSMiddleware
from db import models, crud, typesense_client
from db.database import DATABASE_URL
from api import book_api, chapter_api, upload_api,typesense_api, backup_api


logging.basicConfig(level=logging.INFO)

app = FastAPI()


# @app.on_event("startup")
# async def on_startup():
#     await typesense_client.create_index()
        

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
#app.include_router(book_api.router, prefix="/api/books", tags=["books"])
# app.include_router(chapter_api.router, prefix="/api/chapter", tags=["chapter"])
# app.include_router(upload_api.router, prefix="/api/upload", tags=["zip"])
app.include_router(typesense_api.router, prefix="/api/typesense", tags=["typesense"])
app.include_router(backup_api.router, prefix="/api/backup_api", tags=["backup_api"])

@app.get("/")
def root():
    return {"message": "hello world!"}  # Use a colon instead of a comma for key-value pairs

# @app.get("/search/")
# def search_books(q: str):
    
#     print('\nSearch query:')

#     print(q)

#     query = {
#         'size': 20,
#         "query": {
#             "bool": {
#                 "should": [
#                     {
#                         "match": {
#                             "book_title": {
#                                 "query": q,
#                                 "analyzer": "english"
#                             }
#                         }
#                     },
#                     {
#                         "match": {
#                             "chapter_title": {
#                                 "query": q,
#                                 "analyzer": "custom_chapter_title_analyzer"
#                             }
#                         }
#                     }
#                 ]
#             }
#         }
#     }


#     response = opensearch_client.search_book(query)
#     print('\nSearch results:')
#     print(response)
#     return response

@app.get("/search/")
def search_books(q: str, page: int = 1, pageSize:int=25):
    url = "https://paperless.oshopedia.online/api/documents/"
    params = {
        "page": page,  # Use the page parameter
        "page_size": pageSize,
        "ordering": "-archive_serial_number",
        "truncate_content": "false",
        "title_content": q  # Use the q parameter as title_content
    }
    
    # Retrieve the Authorization token from environment variables
    PAPERLESS_TOKEN = os.getenv("PAPERLESS_TOKEN")  # Get token from environment variable
    if not PAPERLESS_TOKEN:
        raise HTTPException(status_code=500, detail="PAPERLESS_TOKEN environment variable not set.")
    
    headers = {
        "Authorization": f"Token {PAPERLESS_TOKEN}"
    }

    # Make the API call
    response = requests.get(url, headers=headers, params=params)

    # Check if the request was successful
    if response.status_code == 200:
        data = response.json()
        
        # Extract the desired fields from the results
        results = data.get("results", [])
        extracted_data = []
        
        for result in results:
            custom_fields = result.get("custom_fields", [])
            discourse_title = next((field['value'] for field in custom_fields if field['field'] == 8), None)
            chapter_no = next((field['value'] for field in custom_fields if field['field'] == 6), None)
            volume = next((field['value'] for field in custom_fields if field['field'] == 9), None)

            
            # Get the content to search for the query
            content = result.get("content", "")

            # Highlight the matching query in the content
            highlighted_content = highlight_query_in_content(content, q)

            # If there are highlighted paragraphs, append them to the extracted data
            if highlighted_content:
                # Check if volume is not empty or None
                if volume:
                    discourse_name = f"{discourse_title} - (Vol {volume})"  # Concatenate volume
                else:
                    discourse_name = discourse_title  # Just use discourse_title if volume is empty or None
                
                extracted_data.append({
                    "chapter_title": result.get("title"),
                    "discourse_name": discourse_name,
                    "discourse_no": chapter_no,
                    "highlight": highlighted_content  # Include highlighted content
                })
        
        return {
            "query": q,  # Include the original query
            "results": extracted_data,
            "page": page,  # Include current page
            "pageSize":pageSize,
            "total_count": data.get("count"),  # Include total count of results
            "next_page": data.get("next")  # URL for the next page, if available
        }
    else:
        raise HTTPException(status_code=response.status_code, detail=response.text)

def highlight_query_in_content(content: str, query: str):
    # Escape special characters in the query for regex
    escaped_query = re.escape(query)
    print(escaped_query)
    # Use regex to find all paragraphs and highlight the matching query
    paragraphs = content.strip().split('\n')  # Split on single new line
    highlighted_paragraphs = []
    
    for paragraph in paragraphs:
        
        # Highlight the matching query using HTML <mark> tags
        highlighted_paragraph = re.sub(f'({escaped_query})', r'<mark>\1</mark>', paragraph, flags=re.IGNORECASE)

        # Log the highlighted paragraph

        # Add to the result if the paragraph contains the highlighted query
        if highlighted_paragraph != paragraph:
            logging.info(f"Highlighted paragraph: {highlighted_paragraph}")
            highlighted_paragraphs.append(highlighted_paragraph)
    
    return highlighted_paragraphs if highlighted_paragraphs else None


# Define the OpenSearch indexing function for each chapter
def index_chapter(book, chapter):
    document = {
        "book_title": book.title,
        "chapter_title": chapter.title
    }
    id = chapter.id  # Remove the comma here
    print(document)
    response = typesense_client.index_book(
        id,
        document
    )
    print('\nAdding document:')
    print(response)

# Manual endpoint to trigger indexing of unprocessed books
# @app.post("/index/books/")
# def index_unprocessed_books():
#     with db():
#         unprocessed_books = crud.get_unprocessed_books()
#         if not unprocessed_books:
#             raise HTTPException(status_code=404, detail="No unprocessed books found.")
        
#         for book in unprocessed_books:
#             for chapter in book.chapters:
#                 index_chapter(book, chapter)
#             # Mark book as processed in the database after all chapters are indexed
#             crud.update_book_processing_status(book.id, True)
    
#     return {"message": "Indexing complete"}
