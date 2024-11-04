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

# Set up logging configuration
logging.basicConfig(level=logging.INFO)  # You can set the level to DEBUG for more detailed logs
logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/add-document")
async def add_document_endpoint():
    logger.info("Starting to add documents...")  # Log the start of the process

    offset = 0
    limit = 100  # Number of documents to process in each batch
    all_responses = []

    while True:
        # Fetch a batch of documents
        documents = await crud.get_docs_for_index(offset, limit)

        if not documents:  # If no more documents are returned, break the loop
            break

        # Initialize a list to hold the responses for each document
        responses = []

        # Loop through each document and call add_or_update_document
        for document in documents:
            logger.info(f"Processing document: {document}")  # Log the current document being processed
            
            # Assuming document is already a dictionary
            response = await add_or_update_document(document)  # Pass the document
            
            # Update the document index status
            update_response = await crud.update_document_index_status(document["document_id"], True)  # Access the key directly
            logger.info(f"Updated index status for document ID {document['document_id']}: {update_response}")  # Log the update response

            # Check for errors in the response
            if "error" in response:
                logger.error(f"Error processing document ID {document['document_id']}: {response['error']}")  # Log the error
                raise HTTPException(status_code=500, detail=response["error"])
            
            # Append successful responses if needed
            responses.append(response)

        all_responses.extend(responses)  # Collect responses from this batch
        offset += limit  # Move to the next batch

    logger.info("All documents processed successfully.")  # Log completion of the process
    return {"message": "Documents processed successfully", "results": all_responses}

