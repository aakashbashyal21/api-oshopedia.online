import typesense
from typesense.exceptions import TypesenseClientError, ObjectNotFound
from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

# Get the API key from environment variables
api_key = os.getenv("TYPESENSE_API_KEY")

client = typesense.Client({
    'api_key': api_key,
    'nodes': [{'host': 'typesense', 'port': '8108', 'protocol': 'http'}],
    'connection_timeout_seconds': 2
})

async def create_index():
    try:
        # Define and create the collection
        response = await client.collections.create({
            "name": "documents",
            "fields": [
                { "name": "document_id", "type": "int32" },
                { "name": "title", "type": "string", "facet": True, "index": True },
                { "name": "language", "type": "string" },
                { "name": "chapter_name", "type": "string" },
                { "name": "chapter_number", "type": "string", "facet": True },
                { "name": "content", "type": "string", "optional": True, "index": True }
            ],
            "default_sorting_field": "document_id"
        })
        return response
    except TypesenseClientError as e:
        print(f"Error creating index: {e}")


async def add_or_update_document(document):
    try:
        
        client.collections['documents'].documents.upsert(document)
    
    except ObjectNotFound:
        # If the document does not exist, create it
        return client.collections['documents'].documents.create(document)
    
    except TypesenseClientError as e:
        # Handle any other Typesense client error
        return {"error": str(e)}
