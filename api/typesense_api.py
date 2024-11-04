from db import models, crud, typesense_client
import os
from fastapi import APIRouter, File, UploadFile, HTTPException, Query
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session
from db.typesense_client import add_or_update_document

import logging
from db import crud, schemas
from pydantic import BaseModel

router = APIRouter()

@router.post("/add-document")
async def add_document_endpoint():
    # Call the asynchronous function to get the documents
    documents = await crud.get_docs_for_index()  # Ensure this is an async function

    # Initialize a list to hold the responses for each document
    responses = []

    # Loop through each document and call add_or_update_document
    for document in documents:
        # Assuming document is already a dictionary
        response = await add_or_update_document(document)  # Pass the document

        # Check for errors in the response
        if "error" in response:
            raise HTTPException(status_code=500, detail=response["error"])
        
        # Append successful responses if needed
        responses.append(response)

    return {"message": "Documents processed successfully", "results": responses}
