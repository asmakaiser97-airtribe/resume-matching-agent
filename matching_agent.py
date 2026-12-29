import json
import operator
from typing import Annotated, TypedDict, List, Dict, Any, Literal
from pydantic import BaseModel, Field

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from tools_bridge import (
    get_openrouter_llm,
    retrieve_top_resumes,
    tool_write_file,
)

# Initialize OpenRouter LLM
llm = get_openrouter_llm()

# ==========================================
# 1. AGENT STATE DESIGN (Part A)
# ==========================================
class JobRequirements(BaseModel):
    role_title: str = Field(default="")
    must_have_skills: List[str] = Field(default_factory=list)
    nice_to_have_skills: List[str] = Field(default_factory=list)
    min_experience_years: int = Field(default=0)
    custom_constraints: List[str] = Field(default_factory=list)

class CandidateEvaluation(BaseModel):
    candidate_id: str
    name: str
    match_score: float
    previous_rank: int | None = None
    current_rank: int
    decision: Literal["Strong Hire", "Hire", "Borderline", "No-Hire"]
    strengths: List[str]
    gaps: List[str]
    improvement_suggestions: List[str]
    reasoning: str

class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], operator.add]
    raw_jd: str
    requirements: Dict[str, Any]
    initial_top_10: List[Dict[str, Any]]
    shortlist: List[Dict[str, Any]]
    previous_rankings: Dict[str, int]
    final_report: str
    next_action: Literal["refine", "qa_tool", "end"]

# ==========================================
# 2. ASSIGNMENT-SPECIFIC TOOLS (Part A)
# ==========================================
@tool
def extract_requirements(jd: str) -> Dict[str, Any]:
    """Parse a job description into must-have vs nice-to-have skills and experience."""
    structured_llm = llm.with_structured_output(JobRequirements)
    prompt = f"Extract structured hiring requirements from this Job Description:\n\n{jd}"
    res = structured_llm.invoke(prompt)
    return res.model_dump()

@tool
def compare_candidates(candidate_ids: List[str], shortlist: List[Dict[str, Any]]) -> str:
    """Perform a head-to-head comparison of specified candidates."""
    selected = [c for c in shortlist if c["candidate_id"] in candidate_ids]
    prompt = (
        "Compare these candidates side-by-side in a clear Markdown table covering "
        "Experience, Must-Have Match, Strengths, Gaps, and Final Verdict:\n"
        f"{json.dumps(selected, indent=2)}"
    )
    return llm.invoke(prompt).content

@tool
def generate_interview_questions(
    candidate_id: str, shortlist: List[Dict[str, Any]], requirements: Dict[str, Any]
) -> str:
    """Create tailored technical and behavioral screening questions targeting a candidate's gaps."""
    candidate = next((c for c in shortlist if c["candidate_id"] == candidate_id), None)
    if not candidate:
        return f"Candidate {candidate_id} not found in current shortlist."
    prompt = (
        f"Generate 5 targeted screening interview questions for {candidate['name']} "
        f"based on the role requirements ({requirements}) and their specific gaps ({candidate['gaps']})."
    )
    return llm.invoke(prompt).content

# ==========================================
# 3. GRAPH NODES (Parts A, B & C)
# ==========================================
def parse_jd_node(state: AgentState) -> Dict[str, Any]:
    print("[Step 1/5] Parsing Job Description...")
    last_msg = state["messages"][-1].content
    raw_jd = state.get("raw_jd") or last_msg
    return {"raw_jd": raw_jd}

def extract_requirements_node(state: AgentState) -> Dict[str, Any]:
    print("[Step 2/5] Extracting must-have & nice-to-have requirements...")
    if state.get("next_action") == "refine":
        last_user_msg = state["messages"][-1].content
        prompt = (
            f"Current requirements: {json.dumps(state['requirements'])}\n"
            f"User adjustment: '{last_user_msg}'\n"
            "Return the updated JobRequirements JSON incorporating this feedback."
        )
        updated = llm.with_structured_output(JobRequirements).invoke(prompt).model_dump()
        return {"requirements": updated}

    reqs = extract_requirements.invoke({"jd": state["raw_jd"]})
    return {"requirements": reqs}

def search_resumes_node(state: AgentState) -> Dict[str, Any]:
    print("[Step 3/5] Round 1 Screening: Searching ChromaDB for top 10 resumes...")
    reqs = state["requirements"]
    query = (
        f"{reqs.get('role_title', '')} "
        f"{' '.join(reqs.get('must_have_skills', []))} "
        f"{' '.join(reqs.get('nice_to_have_skills', []))}"
    ).strip()
    top_10 = retrieve_top_resumes(query=query, top_k=10)
    return {"initial_top_10": top_10}

def rank_candidates_node(state: AgentState) -> Dict[str, Any]:
    print("[Step 4/5] Round 2 & 3 Screening: Deep analysis & ranking candidates...")
    reqs = state["requirements"]
    candidates = state["initial_top_10"]
    prev_ranks = state.get("previous_rankings", {})

    class RankingBatch(BaseModel):
        evaluations: List[CandidateEvaluation]

    prompt = f"""
    Perform Round 2 (Deep Analysis) and Round 3 (Final Recommendation) on these candidates.
    Requirements: {json.dumps(reqs)}
    Candidates: {json.dumps(candidates)}

    Rules:
    1. Score from 0-100 based strictly on must-have skills, experience, and nice-to-haves.
    2. Assign decision: 'Strong Hire', 'Hire', 'Borderline', or 'No-Hire'.
    3. Explicitly list strengths, gaps, and actionable improvement suggestions for Borderline candidates.
    4. Rank from 1 (highest) to N.
    """
    structured_eval = llm.with_structured_output(RankingBatch).invoke(prompt)
    sorted_evals = sorted(structured_eval.evaluations, key=lambda x: x.match_score, reverse=True)

    new_shortlist = []
    new_rank_map = {}
    for idx, ev in enumerate(sorted_evals, start=1):
        ev_dict = ev.model_dump()
        ev_dict["current_rank"] = idx
        ev_dict["previous_rank"] = prev_ranks.get(ev.candidate_id)
        new_shortlist.append(ev_dict)
        new_rank_map[ev.candidate_id] = idx

    return {
        "shortlist": new_shortlist,
        "previous_rankings": new_rank_map,
    }

def generate_report_node(state: AgentState) -> Dict[str, Any]:
    print("[Step 5/5] Generating final explainable report...")
    shortlist = state["shortlist"]
    is_refinement = state.get("next_action") == "refine"

    prompt = f"""
    Create a clear, structured Recruiting Match Report from these evaluations:
    {json.dumps(shortlist, indent=2)}

    Include:
    - Ranked summary table (Rank, ID, Name, Score, Decision)
    - Detailed Strengths & Gaps per candidate
    - Specific Improvement Suggestions for any 'Borderline' candidates
    {"- IMPORTANT: Explain how and why candidate rankings shifted compared to previous_rank based on the updated criteria." if is_refinement else ""}
    """
    report = llm.invoke(prompt).content

    try:
        tool_write_file.invoke({"filepath": "output/latest_match_report.md", "content": report})
    except Exception:
        pass

    return {
        "final_report": report,
        "messages": [AIMessage(content=report)],
        "next_action": "end",
    }

def human_feedback_router_node(state: AgentState) -> Dict[str, Any]:
    last_msg = state["messages"][-1].content
    prompt = f"""
    Classify the recruiter's message into one of three intents:
    - 'refine': User is changing job requirements, weights, or filters (e.g., 'Actually require 5+ years', 'Make Java a must-have').
    - 'qa_tool': User is asking a question about current results, comparing candidates, asking why X ranked higher than Y, or asking for interview questions.
    - 'end': User is satisfied, saying thanks, or ending the session.

    Message: "{last_msg}"
    Respond with ONLY one word: refine, qa_tool, or end.
    """
    intent = llm.invoke(prompt).content.strip().lower()
    if intent not in ("refine", "qa_tool", "end"):
        intent = "qa_tool"
    print(f"[Router] Intent classified as: {intent}")
    return {"next_action": intent}

def interactive_qa_node(state: AgentState) -> Dict[str, Any]:
    print("[QA] Generating answer from candidate shortlist...")
    last_msg = state["messages"][-1].content
    shortlist = state["shortlist"]
    reqs = state["requirements"]

    prompt = f"""
    You are an expert AI Recruiting Assistant. Answer the user's question using the evaluated candidate shortlist.
    - If asked to compare candidates, produce a structured side-by-side Markdown comparison table.
    - If asked why one candidate ranked higher than another, cite exact score drivers, must-have coverage, and gaps.
    - If asked for interview questions, generate 5 tailored screening questions targeting the candidate's gaps.

    Requirements: {json.dumps(reqs)}
    Shortlist: {json.dumps(shortlist, indent=2)}
    User Query: {last_msg}
    """
    response = llm.invoke(prompt).content
    return {"messages": [AIMessage(content=response)]}

def route_after_feedback(state: AgentState) -> str:
    action = state.get("next_action", "end")
    if action == "refine":
        return "ExtractRequirements"
    elif action == "qa_tool":
        return "InteractiveQA"
    return END

# ==========================================
# 4. BUILD GRAPH WORKFLOW (Part A)
# ==========================================
def build_matching_graph():
    builder = StateGraph(AgentState)

    builder.add_node("ParseJD", parse_jd_node)
    builder.add_node("ExtractRequirements", extract_requirements_node)
    builder.add_node("SearchResumes", search_resumes_node)
    builder.add_node("RankCandidates", rank_candidates_node)
    builder.add_node("GenerateReport", generate_report_node)
    builder.add_node("HumanFeedbackLoop", human_feedback_router_node)
    builder.add_node("InteractiveQA", interactive_qa_node)

    builder.add_edge(START, "ParseJD")
    builder.add_edge("ParseJD", "ExtractRequirements")
    builder.add_edge("ExtractRequirements", "SearchResumes")
    builder.add_edge("SearchResumes", "RankCandidates")
    builder.add_edge("RankCandidates", "GenerateReport")
    builder.add_edge("GenerateReport", "HumanFeedbackLoop")

    builder.add_conditional_edges(
        "HumanFeedbackLoop",
        route_after_feedback,
        {
            "ExtractRequirements": "ExtractRequirements",
            "InteractiveQA": "InteractiveQA",
            END: END,
        },
    )
    builder.add_edge("InteractiveQA", "HumanFeedbackLoop")

    memory = MemorySaver()
    return builder.compile(
        checkpointer=memory,
        interrupt_before=["HumanFeedbackLoop"],
    )

# ==========================================
# 5. CLI CHAT INTERFACE (Part B)
# ==========================================
if __name__ == "__main__":
    app = build_matching_graph()
    config = {"configurable": {"thread_id": "recruiter-session-1"}}

    print("=== AI Resume Matching Agent (Type 'exit' to quit) ===")
    first_input = ""
    while not first_input.strip():
        first_input = input("\nPaste Job Description or search query:\n> ")

    for _ in app.stream({"messages": [HumanMessage(content=first_input)]}, config, stream_mode="values"):
        pass

    current_state = app.get_state(config)
    print("\n" + current_state.values["messages"][-1].content)

    while True:
        user_msg = input("\nFollow-up (compare, explain rank, refine criteria, or 'exit'):\n> ").strip()
        if not user_msg:
            continue
        if user_msg.lower() in {"exit", "quit"}:
            print("Session ended.")
            break

        prev_msg_count = len(app.get_state(config).values["messages"])

        app.update_state(
            config,
            {"messages": [HumanMessage(content=user_msg)]},
            as_node="GenerateReport",
        )
        for _ in app.stream(None, config, stream_mode="values"):
            pass

        updated_state = app.get_state(config)
        new_messages = updated_state.values["messages"][prev_msg_count:]
        for msg in new_messages:
            if isinstance(msg, AIMessage):
                print("\n" + msg.content)
