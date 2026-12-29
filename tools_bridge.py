import os
import chromadb
from sentence_transformers import SentenceTransformer
from typing import Optional, List, Dict, Any
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

# Milestone 1 imports (make sure fs_tools.py is in your project root)
from fs_tools import read_file, list_files, write_file, search_in_file

load_dotenv()

# Load Milestone 2 local embedding model & ChromaDB once at startup
_EMBED_MODEL = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
_CHROMA_CLIENT = chromadb.PersistentClient(path="vector_db")


def get_openrouter_llm() -> ChatOpenAI:
    """Initializes ChatOpenAI pointed at your OpenRouter configuration."""
    return ChatOpenAI(
        model=os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
        api_key=os.getenv("OPENROUTER_API_KEY"),
        base_url="https://openrouter.ai/api/v1",
        temperature=0,
    )


# ==========================================
# MILESTONE 1: FILE SYSTEM TOOLS
# ==========================================
@tool
def tool_list_files(directory: str = "resumes", extension: Optional[str] = None) -> str:
    """List all resume files in a directory, optionally filtered by extension (.pdf, .docx, .txt)."""
    return str(list_files(directory=directory, extension=extension))


@tool
def tool_read_file(filepath: str) -> str:
    """Read and extract full text and metadata from a TXT, PDF, or DOCX resume file."""
    return str(read_file(filepath=filepath))


@tool
def tool_search_in_file(filepath: str, keyword: str) -> str:
    """Search a resume file case-insensitively for a keyword and return surrounding context."""
    return str(search_in_file(filepath=filepath, keyword=keyword))


@tool
def tool_write_file(filepath: str, content: str) -> str:
    """Save generated match reports or candidate summaries to a text/markdown file."""
    return str(write_file(filepath=filepath, content=content))


# ==========================================
# MILESTONE 2: RAG VECTOR SEARCH TOOL
# ==========================================
def retrieve_top_resumes(query: str, top_k: int = 10) -> List[Dict[str, Any]]:
    """Queries Milestone 2 ChromaDB collection and enriches top matches with full resume text."""
    collections = _CHROMA_CLIENT.list_collections()
    if not collections:
        raise RuntimeError("No ChromaDB collection found. Run 'python resume_rag.py' first.")

    collection = _CHROMA_CLIENT.get_collection(name=collections[0].name)
    query_vec = _EMBED_MODEL.encode([query]).tolist()

    # Fetch extra chunks so we can deduplicate down to top_k unique candidates
    results = collection.query(query_embeddings=query_vec, n_results=top_k * 3)

    candidates: Dict[str, Dict[str, Any]] = {}
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        path = meta.get("path") or meta.get("resume_path", "")
        if not path or path in candidates:
            continue

        # Use Milestone 1 read_file to fetch full resume text for Round 2 deep analysis
        full_text = str(read_file(path)) if os.path.exists(path) else doc
        candidates[path] = {
            "candidate_id": f"C{len(candidates) + 1:02d}",
            "name": meta.get("candidate") or meta.get("candidate_name") or os.path.basename(path),
            "resume_path": path,
            "rag_similarity": round(1 - dist, 3),
            "extracted_skills": meta.get("skills", ""),
            "experience": meta.get("experience", ""),
            "relevant_excerpt": doc,
            "full_resume_text": full_text[:3000],  # Bounded to keep LLM prompt fast
        }
        if len(candidates) >= top_k:
            break

    return list(candidates.values())


@tool
def rag_search_resumes(query: str, top_k: int = 10) -> List[Dict[str, Any]]:
    """Semantic vector search across indexed resumes in ChromaDB."""
    return retrieve_top_resumes(query=query, top_k=top_k)


ALL_AGENT_TOOLS = [
    tool_list_files,
    tool_read_file,
    tool_search_in_file,
    tool_write_file,
    rag_search_resumes,
]
