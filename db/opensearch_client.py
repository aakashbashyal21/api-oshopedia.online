import os
import logging
from dotenv import load_dotenv
from opensearchpy import OpenSearch

# Load environment variables
load_dotenv()

# Initialize OpenSearch client
opensearch_client = OpenSearch(
    hosts=[{'host': "opensearch", 'port': 9200}],
    http_auth=('admin', '0pen!Search432'),
    http_compress=True,  # Enables gzip compression for request bodies
    use_ssl=False,
    verify_certs=False,
    ssl_assert_hostname=False,
    ssl_show_warn=False
)

INDEX_NAME = "books"
def create_index():
    """Create an OpenSearch index with language-specific analyzers for Hindi and English."""
    if not opensearch_client.indices.exists(INDEX_NAME):
        opensearch_client.indices.create(
            INDEX_NAME,
            body={
                "settings": {
                    "analysis": {
                        "analyzer": {
                            "custom_chapter_title_analyzer": {
                                "type": "custom",
                                "tokenizer": "standard",
                                "filter": [
                                    "hindi_normalization",
                                    "indic_normalization",
                                    "word_delimiter_graph",  # Added to handle punctuation
                                ],
                            }
                        }
                    }
                },
                "mappings": {
                    "properties": {
                        "book_title": {"type": "text", "analyzer": "english"},
                        "chapter_title": {
                            "type": "text",
                            "analyzer": "custom_chapter_title_analyzer",
                        },
                    }
                },
            },
        )


def index_book(id, document ):
    """Index a book and its chapters in OpenSearch."""
    return opensearch_client.index(
        index = INDEX_NAME,
        body = document,
        id = id,
        refresh = True
    )    
def search_book(query):
    return opensearch_client.search(
        body=query,
        index=INDEX_NAME
    )