"""
State definitions for the Financial Detective Agent
"""
from typing import TypedDict, List, Dict, Any, Optional, Annotated
from datetime import datetime
import operator


class Message(TypedDict):
    """Single message in conversation"""
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: str


class ActionProposal(TypedDict):
    """Proposed action that needs approval"""
    action_id: str
    action_type: str  # 'make_good_invoice', 'credit_memo', 'plan_amendment'
    plan_id: Optional[str]
    details: Dict[str, Any]
    reason: str
    status: str  # 'pending', 'approved', 'rejected', 'applied'
    created_at: str


class Alert(TypedDict):
    """Revenue leakage alert"""
    alert_id: str
    severity: str  # 'high', 'medium', 'low'
    plan_id: str
    customer_name: str
    issue_type: str  # 'missing_invoice', 'overbilling', 'underbilling', 'currency_mismatch'
    description: str
    expected_amount: float
    actual_amount: float
    currency: str
    detected_at: str
    status: str  # 'open', 'investigating', 'resolved'


class AgentState(TypedDict):
    """Complete state for the Financial Detective Agent"""
    # Conversation history
    messages: Annotated[List[Message], operator.add]

    # Current user query
    current_query: str

    # Tool calls and results
    tool_calls: Annotated[List[Dict[str, Any]], operator.add]
    tool_results: Annotated[List[Dict[str, Any]], operator.add]

    # Investigation context
    active_plan_ids: List[str]  # Plans currently being investigated
    loaded_plans: Dict[str, Dict[str, Any]]  # Cached plan data
    loaded_invoices: Dict[str, List[Dict[str, Any]]]  # Cached invoices by plan_id

    # Proposals and actions
    pending_proposals: List[ActionProposal]
    applied_actions: List[ActionProposal]

    # Alerts
    alerts: Annotated[List[Alert], operator.add]

    # Agent decision
    next_action: str  # 'investigate', 'propose', 'apply', 'answer', 'end'
    needs_approval: bool

    # Response to user
    agent_response: str

    # Error handling
    error: Optional[str]

    # Metadata
    conversation_id: str
    iteration_count: int


class ToolInput(TypedDict):
    """Input for tool execution"""
    tool_name: str
    arguments: Dict[str, Any]


class ToolOutput(TypedDict):
    """Output from tool execution"""
    tool_name: str
    success: bool
    result: Any
    error: Optional[str]
    timestamp: str