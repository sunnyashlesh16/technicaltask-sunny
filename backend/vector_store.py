"""
Pinecone Vector Store for Financial Detective
Stores billing plans and invoices for semantic search
"""
import os
from typing import List, Dict, Any
from pinecone import Pinecone, ServerlessSpec
from langchain_pinecone import PineconeVectorStore
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain.docstore.document import Document
import json
from pathlib import Path


class FinancialVectorStore:
    def __init__(self,
                 pinecone_api_key: str,
                 google_api_key: str,
                 index_name: str = "financial-detective",
                 dimension: int = 768):
        """Initialize Pinecone vector store"""
        self.index_name = index_name
        self.dimension = dimension

        # Initialize Pinecone
        self.pc = Pinecone(api_key=pinecone_api_key)

        # Initialize embeddings
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model="models/embedding-001",
            google_api_key=google_api_key
        )

        # Create or connect to index
        self._setup_index()

        # Initialize vector store
        self.vector_store = PineconeVectorStore(
            index_name=self.index_name,
            embedding=self.embeddings
        )

    def _setup_index(self):
        """Create Pinecone index if it doesn't exist"""
        existing_indexes = [index.name for index in self.pc.list_indexes()]

        if self.index_name not in existing_indexes:
            print(f"Creating Pinecone index: {self.index_name}")
            self.pc.create_index(
                name=self.index_name,
                dimension=self.dimension,
                metric="cosine",
                spec=ServerlessSpec(
                    cloud="aws",
                    region="us-east-1"
                )
            )
            print(f"Index {self.index_name} created successfully")
        else:
            print(f"Index {self.index_name} already exists")

    def index_billing_plans(self, data_dir: str = "./data"):
        """Index all billing plans into vector store"""
        data_path = Path(data_dir)
        plans_file = data_path / "billing_plans.json"

        if not plans_file.exists():
            print(f"Billing plans file not found: {plans_file}")
            return

        with open(plans_file, 'r') as f:
            plans = json.load(f)

        documents = []
        for plan in plans:
            # Create rich text representation
            text_content = f"""
            Plan ID: {plan.get('plan_id')}
            Customer: {plan.get('customer_name')}
            Total Value: {plan.get('total_value')} {plan.get('currency')}
            Cadence: {plan.get('cadence')}
            Start Date: {plan.get('start_date')}
            Entitlements: {', '.join(plan.get('entitlements', []))}
            Notes: {plan.get('notes', '')}
            """

            doc = Document(
                page_content=text_content,
                metadata={
                    "type": "billing_plan",
                    "plan_id": plan.get('plan_id'),
                    "customer_name": plan.get('customer_name'),
                    "currency": plan.get('currency'),
                    "total_value": plan.get('total_value'),
                    "cadence": plan.get('cadence')
                }
            )
            documents.append(doc)

        # Add to vector store
        if documents:
            self.vector_store.add_documents(documents)
            print(f"Indexed {len(documents)} billing plans")

    def index_invoices(self, data_dir: str = "./data"):
        """Index all invoices into vector store"""
        data_path = Path(data_dir)
        invoices_file = data_path / "invoices.json"

        if not invoices_file.exists():
            print(f"Invoices file not found: {invoices_file}")
            return

        with open(invoices_file, 'r') as f:
            invoices = json.load(f)

        documents = []
        for invoice in invoices:
            # Create rich text representation
            text_content = f"""
            Invoice ID: {invoice.get('invoice_id')}
            Plan ID: {invoice.get('plan_id')}
            Customer: {invoice.get('customer_name')}
            Amount: {invoice.get('amount_invoiced')} {invoice.get('currency')}
            Issue Date: {invoice.get('issue_date')}
            Due Date: {invoice.get('due_date')}
            Status: {invoice.get('status')}
            Description: {invoice.get('description', '')}
            """

            doc = Document(
                page_content=text_content,
                metadata={
                    "type": "invoice",
                    "invoice_id": invoice.get('invoice_id'),
                    "plan_id": invoice.get('plan_id'),
                    "customer_name": invoice.get('customer_name'),
                    "amount_invoiced": invoice.get('amount_invoiced'),
                    "currency": invoice.get('currency'),
                    "status": invoice.get('status'),
                    "issue_date": invoice.get('issue_date')
                }
            )
            documents.append(doc)

        # Add to vector store
        if documents:
            self.vector_store.add_documents(documents)
            print(f"Indexed {len(documents)} invoices")

    def search_plans_and_invoices(self, query: str, k: int = 5) -> List[Document]:
        """Search for relevant plans and invoices"""
        results = self.vector_store.similarity_search(query, k=k)
        return results

    def search_by_metadata(self,
                          filter_dict: Dict[str, Any],
                          k: int = 10) -> List[Document]:
        """Search with metadata filters"""
        results = self.vector_store.similarity_search(
            "",  # Empty query for pure metadata filtering
            k=k,
            filter=filter_dict
        )
        return results

    def delete_index(self):
        """Delete the entire index (use with caution)"""
        self.pc.delete_index(self.index_name)
        print(f"Index {self.index_name} deleted")

    def get_index_stats(self):
        """Get statistics about the index"""
        index = self.pc.Index(self.index_name)
        stats = index.describe_index_stats()
        return stats


def initialize_vector_store(pinecone_api_key: str,
                            google_api_key: str,
                            data_dir: str = "./data",
                            force_reindex: bool = False):
    """
    Initialize and populate the vector store

    Args:
        pinecone_api_key: Pinecone API key
        google_api_key: Google API key for embeddings
        data_dir: Directory containing data files
        force_reindex: If True, delete and recreate index
    """
    vector_store = FinancialVectorStore(
        pinecone_api_key=pinecone_api_key,
        google_api_key=google_api_key
    )

    if force_reindex:
        try:
            vector_store.delete_index()
            # Recreate
            vector_store = FinancialVectorStore(
                pinecone_api_key=pinecone_api_key,
                google_api_key=google_api_key
            )
        except Exception as e:
            print(f"Error during reindex: {e}")

    # Index data
    print("Indexing billing plans...")
    vector_store.index_billing_plans(data_dir)

    print("Indexing invoices...")
    vector_store.index_invoices(data_dir)

    # Print stats
    stats = vector_store.get_index_stats()
    print(f"\nVector store statistics:")
    print(f"Total vectors: {stats.get('total_vector_count', 0)}")

    return vector_store


if __name__ == "__main__":
    # Example usage
    from dotenv import load_dotenv
    load_dotenv()

    pinecone_key = os.getenv("PINECONE_API_KEY")
    google_key = os.getenv("GOOGLE_API_KEY")

    if pinecone_key and google_key:
        vector_store = initialize_vector_store(
            pinecone_api_key=pinecone_key,
            google_api_key=google_key,
            data_dir="./data",
            force_reindex=False
        )

        # Test search
        print("\nTesting search for 'ACME Corp monthly billing':")
        results = vector_store.search_plans_and_invoices("ACME Corp monthly billing", k=3)
        for i, doc in enumerate(results, 1):
            print(f"\n{i}. {doc.metadata.get('type')}")
            print(f"   {doc.page_content[:200]}...")
    else:
        print("Please set PINECONE_API_KEY and GOOGLE_API_KEY in .env file")