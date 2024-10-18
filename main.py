from fastapi import FastAPI, Depends, HTTPException
from fastapi_sqlalchemy import db, DBSessionMiddleware
from fastapi.middleware.cors import CORSMiddleware
from db import crud, schemas
from db.database import DATABASE_URL
from api import book_api, chapter_api, upload_api

app = FastAPI()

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
