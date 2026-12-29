AI Resume Matching Agent (LangGraph + RAG + File Tools)

An interactive, multi-round AI recruiting assistant built with LangGraph that combines file-system tools (Milestone 1) and ChromaDB semantic vector search (Milestone 2) to screen, rank, compare, and explain candidate matches.

Architecture & State Machine Diagram

The agent maintains persistent conversation state (AgentState) using LangGraph's MemorySaver checkpointer and pauses at HumanFeedbackLoop to support mid-conversation refinements, comparisons, and explainability queries.
Show Code
Download diagram SVG

Project Structure

Show Code
Download diagram SVG

Setup & Execution

1. Activate your Python 3.12 virtual environment:bash
.\.venv312\Scripts\Activate.ps1
Use code with caution.
2. Install dependencies:bash
pip install -r requirements.txt
Use code with caution.
3. Configure environment variables in .env:env
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL=openai/gpt-4o-mini
Use code with caution.
4. Build the vector index (if not already present):bash
python resume_rag.py
Use code with caution.
5. Run the conversational agent:bash
python matching_agent.py
Use code with caution.