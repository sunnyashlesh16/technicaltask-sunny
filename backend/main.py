"""
FastAPI Backend for Financial Detective Agent
"""
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import os
from dotenv import load_dotenv
import json
import asyncio
from datetime import datetime

from graph import FinancialDetectiveAgent
from tools import FinancialTools

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(
    title="Financial Detective API",
    description="AI-powered revenue leakage detection and resolution",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global agent instance
agent: Optional[FinancialDetectiveAgent] = None
tools: Optional[FinancialTools] = None


# Pydantic models
class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    conversation_id: str
    alerts: List[Dict[str, Any]] = []
    pending_proposals: List[Dict[str, Any]] = []
    applied_actions: List[Dict[str, Any]] = []
    error: Optional[str] = None


class ApproveProposalRequest(BaseModel):
    proposal_id: str


class Alert(BaseModel):
    alert_id: str
    severity: str
    plan_id: str
    customer_name: str
    issue_type: str
    description: str
    expected_amount: float
    actual_amount: float
    currency: str
    detected_at: str
    status: str


@app.on_event("startup")
async def startup_event():
    """Initialize agent on startup"""
    global agent, tools

    google_api_key = ""
    pinecone_api_key = ""
    data_dir = os.getenv("DATA_DIR", "./data")

    if not google_api_key or not pinecone_api_key:
        raise ValueError("GOOGLE_API_KEY and PINECONE_API_KEY must be set")

    print("Initializing Financial Detective Agent...")

    agent = FinancialDetectiveAgent(
        google_api_key=google_api_key,
        pinecone_api_key=pinecone_api_key,
        data_dir=data_dir,
        langfuse_public_key="",
        langfuse_secret_key="",
        langfuse_host= ""
    )

    tools = agent.tools

    print("Agent initialized successfully!")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Financial Detective API",
        "version": "1.0.0"
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Send a message to the agent and get a response
    """
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized")

    try:
        result = agent.chat(request.message)
        return ChatResponse(
            response=result.get("response", ""),
            conversation_id=request.conversation_id or "default",
            alerts=result.get("alerts", []),
            pending_proposals=result.get("pending_proposals", []),
            applied_actions=result.get("applied_actions", []),
            error=result.get("error")
        )
    except Exception as e:
        # helpful debug print for server logs
        print("Error in /chat endpoint:", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/alerts", response_model=List[Alert])
async def get_alerts():
    """
    Get all detected revenue leakage alerts
    """
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized")

    try:
        alerts = agent.get_alerts()
        return alerts

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/conversation-history")
async def get_conversation_history():
    """
    Get the current conversation history
    """
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized")

    try:
        history = agent.get_conversation_history()
        return {"messages": history}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/reset-conversation")
async def reset_conversation():
    """
    Reset the conversation state
    """
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized")

    try:
        agent.reset_conversation()
        return {"status": "success", "message": "Conversation reset"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/approve-proposal")
async def approve_proposal(request: ApproveProposalRequest):
    """
    Approve a pending proposal and apply it
    """
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized")

    try:
        pending_proposals = agent.conversation_state.get("pending_proposals", [])

        # Find the proposal
        proposal = None
        for p in pending_proposals:
            if p.get("action_id") == request.proposal_id:
                proposal = p
                break

        if not proposal:
            raise HTTPException(status_code=404, detail="Proposal not found")

        # Apply the action
        result = tools.apply_action(proposal)

        if result.get("success"):
            # Update state
            agent.conversation_state["applied_actions"].append(proposal)
            agent.conversation_state["pending_proposals"] = [
                p for p in pending_proposals if p.get("action_id") != request.proposal_id
            ]

            return {
                "status": "success",
                "message": "Proposal approved and applied",
                "result": result
            }
        else:
            raise HTTPException(status_code=400, detail=result.get("error", "Failed to apply proposal"))

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/plans")
async def get_plans():
    """
    Get all billing plans
    """
    if not tools:
        raise HTTPException(status_code=500, detail="Tools not initialized")

    try:
        return {"plans": tools.billing_plans}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/plans/{plan_id}")
async def get_plan(plan_id: str):
    """
    Get a specific billing plan
    """
    if not tools:
        raise HTTPException(status_code=500, detail="Tools not initialized")

    try:
        result = tools.load_plan(plan_id)

        if result.get("success"):
            return result["plan"]
        else:
            raise HTTPException(status_code=404, detail=result.get("error"))

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/invoices")
async def get_invoices(
    plan_id: Optional[str] = None,
    customer_name: Optional[str] = None,
    status: Optional[str] = None
):
    """
    Query invoices with filters
    """
    if not tools:
        raise HTTPException(status_code=500, detail="Tools not initialized")

    try:
        result = tools.query_invoices(
            plan_id=plan_id,
            customer_name=customer_name,
            status=status
        )

        return {
            "invoices": result.get("invoices", []),
            "count": result.get("count", 0)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/sandbox/audit-log")
async def get_audit_log():
    """
    Get the sandbox audit log
    """
    if not tools:
        raise HTTPException(status_code=500, detail="Tools not initialized")

    try:
        audit_log = tools._load_json("audit_log.json")
        return {"audit_log": audit_log}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/sandbox/make-good-invoices")
async def get_make_good_invoices():
    """
    Get all make-good invoices from sandbox
    """
    if not tools:
        raise HTTPException(status_code=500, detail="Tools not initialized")

    try:
        mg_invoices = tools._load_json("make_good_invoices.json")
        return {"make_good_invoices": mg_invoices}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/sandbox/credit-memos")
async def get_credit_memos():
    """
    Get all credit memos from sandbox
    """
    if not tools:
        raise HTTPException(status_code=500, detail="Tools not initialized")

    try:
        credit_memos = tools._load_json("credit_memos_applied.json")
        return {"credit_memos": credit_memos}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """
    WebSocket endpoint for streaming chat
    """
    await websocket.accept()

    try:
        while True:
            # Receive message
            data = await websocket.receive_text()
            message_data = json.loads(data)
            user_message = message_data.get("message", "")

            if not user_message:
                continue

            # Process with agent
            result = agent.chat(user_message)

            # Send response
            await websocket.send_json({
                "type": "response",
                "response": result["response"],
                "alerts": result.get("alerts", []),
                "pending_proposals": result.get("pending_proposals", []),
                "timestamp": datetime.now().isoformat()
            })

    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        print(f"WebSocket error: {e}")
        await websocket.close()


@app.get("/stats")
async def get_stats():
    """
    Get system statistics
    """
    if not tools:
        raise HTTPException(status_code=500, detail="Tools not initialized")

    try:
        total_plans = len(tools.billing_plans)
        total_invoices = len(tools.invoices)
        alerts = agent.get_alerts() if agent else []

        return {
            "total_plans": total_plans,
            "total_invoices": total_invoices,
            "total_alerts": len(alerts),
            "high_severity_alerts": len([a for a in alerts if a.get("severity") == "high"]),
            "medium_severity_alerts": len([a for a in alerts if a.get("severity") == "medium"]),
            "low_severity_alerts": len([a for a in alerts if a.get("severity") == "low"])
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/test/create-and-apply-action")
async def test_create_and_apply():
    """Test endpoint to create and apply a make-good invoice"""
    if not tools:
        raise HTTPException(status_code=503, detail="Tools not initialized")

    try:
        # Create a proposal
        proposal_result = tools.propose_make_good_invoice(
            plan_id="C-1001",
            amount=1000.00,
            reason="Test make-good invoice",
            currency="USD"
        )

        if not proposal_result.get("success"):
            return {"error": proposal_result.get("error")}

        proposal = proposal_result["proposal"]

        # Apply it immediately
        apply_result = tools.apply_action(proposal)

        return {
            "proposal": proposal,
            "apply_result": apply_result,
            "sandbox_files": {
                "make_good_invoices": tools._load_json("make_good_invoices.json"),
                "audit_log": tools._load_json("audit_log.json")
            }
        }

    except Exception as e:
        import traceback
        return {
            "error": str(e),
            "traceback": traceback.format_exc()
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)