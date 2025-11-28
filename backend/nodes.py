"""
LangGraph Nodes for Financial Detective Agent (Fixed Response)
"""
from typing import Dict, Any
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.prompts import ChatPromptTemplate
from langfuse.callback import CallbackHandler
import json
from datetime import datetime
import os

from state import AgentState, Message
from tools import FinancialTools
from vector_store import FinancialVectorStore


class FinancialDetectiveNodes:
    def __init__(
        self,
        tools: FinancialTools,
        vector_store: FinancialVectorStore,
        google_api_key="",
        langfuse_public_key="",
        langfuse_secret_key="",
        langfuse_host=""
    ):
        self.tools = tools
        self.vector_store = vector_store

        # Gemini
        self.llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash-exp",
            google_api_key=google_api_key,
            temperature=0.1
        )

        self.langfuse_handler = None
        if all([langfuse_public_key, langfuse_secret_key, langfuse_host]):
            self.langfuse_handler = CallbackHandler(
                public_key=langfuse_public_key,
                secret_key=langfuse_secret_key,
                host=langfuse_host
            )

        # Tool mapping
        self.tool_functions = {
            "load_plan": self.tools.load_plan,
            "query_invoices": self.tools.query_invoices,
            "fx_convert": self.tools.fx_convert,
            "propose_make_good_invoice": self.tools.propose_make_good_invoice,
            "propose_credit_memo": self.tools.propose_credit_memo,
            "propose_plan_amendment": self.tools.propose_plan_amendment,
            "apply_action": self.tools.apply_action,
            "rollback_action": self.tools.rollback_action,
            "search_plans": self._search_plans,
            "get_alerts": self.tools.get_all_alerts
        }

    # ------------------------------------------------------------
    # 🔥 UNIVERSAL JSON-SAFE SERIALIZER
    # ------------------------------------------------------------

    def make_json_safe(self, value):
        """Convert all node outputs to JSON-serializable structures."""
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, Exception):
            return str(value)
        if hasattr(value, "__dict__"):
            return {k: self.make_json_safe(v) for k, v in value.__dict__.items()}
        if isinstance(value, dict):
            return {k: self.make_json_safe(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.make_json_safe(v) for v in value]
        return value

    # ------------------------------------------------------------
    # Tools
    # ------------------------------------------------------------

    def _search_plans(self, query: str, k: int = 5):
        results = self.vector_store.search_plans_and_invoices(query, k=k)
        data = {
            "success": True,
            "results": [
                {"content": doc.page_content, "metadata": self.make_json_safe(doc.metadata)}
                for doc in results
            ]
        }
        return self.make_json_safe(data)

    # ------------------------------------------------------------
    # Nodes
    # ------------------------------------------------------------

    def understand_intent_node(self, state: AgentState) -> Dict[str, Any]:
        print("[DEBUG] understand_intent_node called")
        conversation_history = state.get("messages", [])
        current_query = state.get("current_query", "")
        loaded_plans = state.get("loaded_plans", {})
        pending_proposals = state.get("pending_proposals", [])

        context_parts = []
        if loaded_plans:
            context_parts.append(f"Currently loaded plans: {', '.join(loaded_plans.keys())}")
        if pending_proposals:
            context_parts.append(f"Pending proposals: {len(pending_proposals)}")

        context = "\n".join(context_parts) if context_parts else "No active context"

        history_text = "\n".join([
            f"{msg['role']}: {msg['content']}" for msg in conversation_history[-5:]
        ])

        prompt = f"""You are a Financial Detective AI that helps analyze billing plans and detect revenue leakage.

Current Context:
{context}

Recent Conversation:
{history_text}

User Query: {current_query}

CRITICAL: You MUST use tools to get actual data. Never make up or hallucinate data.

Analyze the query and decide the action:

EXAMPLES:
- "What's the total value of plan C-1001?" → MUST use investigate with load_plan
- "Check plan C-1001" → MUST use investigate with load_plan  
- "Tell me about plan XYZ" → MUST use investigate with load_plan
- "Show me alerts" → MUST use get_alerts
- "Find plans for customer" → MUST use search
- "What currency is plan C-1001?" → If C-1001 is already loaded, use answer. Otherwise use investigate.

Rules:
1. If asking about a SPECIFIC plan ID that is NOT in loaded_plans, use "investigate"
2. If asking about alerts/issues, use "get_alerts"
3. If searching/finding plans, use "search"
4. ONLY use "answer" if the data is already in loaded_plans or for general questions

Respond with ONLY valid JSON (no markdown, no extra text):
{{
 "intent": "what the user wants",
 "next_action": "investigate|search|get_alerts|answer",
 "required_tools": [
   {{"name": "load_plan", "arguments": {{"plan_id": "C-1001"}}}}
 ],
 "reasoning": "why this action"
}}
"""

        callbacks = [self.langfuse_handler] if self.langfuse_handler else None
        response = self.llm.invoke(prompt, config={"callbacks": callbacks})

        try:
            content = response.content.strip()

            # Remove markdown code blocks if present
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            decision = json.loads(content)
            next_action = decision.get("next_action", "answer")

            # OVERRIDE: If query mentions a specific plan ID and it's not loaded, force investigate
            import re
            plan_id_match = re.search(r'\b([A-Z]-\d{4})\b', current_query)
            if plan_id_match and next_action == "answer":
                plan_id = plan_id_match.group(1)
                if plan_id not in loaded_plans:
                    print(f"[DEBUG] OVERRIDE: Detected plan {plan_id} not loaded, forcing investigate")
                    next_action = "investigate"
                    decision["next_action"] = "investigate"
                    decision["required_tools"] = [{"name": "load_plan", "arguments": {"plan_id": plan_id}}]

            print(f"[DEBUG] Intent decision: {decision}")
            print(f"[DEBUG] Next action: {next_action}")

            return self.make_json_safe({
                "next_action": next_action,
                "tool_calls": [{
                    "intent": decision.get("intent"),
                    "required_tools": decision.get("required_tools", []),
                    "reasoning": decision.get("reasoning")
                }],
                "iteration_count": state.get("iteration_count", 0) + 1
            })

        except Exception as e:
            print(f"[ERROR] Error in understand_intent_node: {e}")
            print(f"[ERROR] Raw response: {response.content}")

            # Fallback: try to extract plan ID and load it
            import re
            plan_id_match = re.search(r'\b([A-Z]-\d{4})\b', current_query)
            if plan_id_match:
                plan_id = plan_id_match.group(1)
                print(f"[DEBUG] Fallback: Extracting plan {plan_id} from query")
                return self.make_json_safe({
                    "next_action": "investigate",
                    "tool_calls": [{
                        "intent": "load plan details",
                        "required_tools": [{"name": "load_plan", "arguments": {"plan_id": plan_id}}],
                        "reasoning": "Fallback: detected plan ID in query"
                    }],
                    "error": str(e),
                    "iteration_count": state.get("iteration_count", 0) + 1
                })

            # Default to answer mode if JSON parsing fails
            return self.make_json_safe({
                "next_action": "answer",
                "tool_calls": [{
                    "intent": "general query",
                    "required_tools": [],
                    "reasoning": f"Failed to parse intent, defaulting to answer. Error: {str(e)}"
                }],
                "error": str(e),
                "iteration_count": state.get("iteration_count", 0) + 1
            })

    # ------------------------------------------------------------

    def execute_tools_node(self, state: AgentState) -> Dict[str, Any]:
        print("[DEBUG] execute_tools_node called")
        tool_calls = state.get("tool_calls", [])
        if not tool_calls:
            return self.make_json_safe({
                "tool_results": [],
                "next_action": "answer"
            })

        last_call = tool_calls[-1]
        required_tools = last_call.get("required_tools", [])
        results = []

        for spec in required_tools:
            try:
                if isinstance(spec, str):
                    tool_name = spec
                    args = {}
                else:
                    tool_name = spec.get("name")
                    args = spec.get("arguments", {})

                print(f"[DEBUG] Executing tool: {tool_name} with args: {args}")

                if tool_name in self.tool_functions:
                    result = self.tool_functions[tool_name](**args)

                    print(f"[DEBUG] Tool {tool_name} returned: {str(result)[:200]}...")

                    results.append({
                        "tool_name": tool_name,
                        "arguments": args,
                        "result": result,
                        "timestamp": datetime.now().isoformat()
                    })

                    # Update state based on tool type
                    if tool_name == "load_plan" and result.get("success"):
                        plan_id = args.get("plan_id")
                        return self.make_json_safe({
                            "tool_results": results,
                            "loaded_plans": {plan_id: result.get("plan")},
                            "next_action": "answer"
                        })

                    if tool_name == "get_alerts" and result:
                        return self.make_json_safe({
                            "tool_results": results,
                            "alerts": result if isinstance(result, list) else [result],
                            "next_action": "answer"
                        })

            except Exception as e:
                print(f"[ERROR] Tool execution error: {e}")
                results.append({
                    "tool_name": tool_name,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                })

        return self.make_json_safe({
            "tool_results": results,
            "next_action": "answer"
        })

    # ------------------------------------------------------------

    def generate_response_node(self, state: AgentState) -> Dict[str, Any]:
        print("[DEBUG] generate_response_node called")
        print(f"[DEBUG] State keys: {state.keys()}")

        current_query = state.get("current_query", "")
        tool_results = state.get("tool_results", [])
        loaded_plans = state.get("loaded_plans", {})
        loaded_invoices = state.get("loaded_invoices", {})
        pending_proposals = state.get("pending_proposals", [])
        alerts = state.get("alerts", [])
        history = state.get("messages", [])

        print(f"[DEBUG] Current query: {current_query}")
        print(f"[DEBUG] Loaded plans: {list(loaded_plans.keys())}")
        print(f"[DEBUG] Loaded invoices: {list(loaded_invoices.keys())}")
        print(f"[DEBUG] Alerts count: {len(alerts)}")
        print(f"[DEBUG] Tool results count: {len(tool_results)}")

        # If we have NO context at all, return a helpful message
        if not loaded_plans and not tool_results and not alerts:
            print("[WARNING] No context available for response generation!")
            return self.make_json_safe({
                "agent_response": "I apologize, but I wasn't able to retrieve the data needed to answer your question. This might be due to the plan not existing or a system issue. Could you please try again or ask about a different plan?"
            })

        # Build conversation history
        history_text = "\n".join([
            f"{msg['role']}: {msg['content']}" for msg in history[-5:]
        ])

        # Build comprehensive context - THIS IS CRITICAL
        context_parts = []

        # Add tool results with full details
        if tool_results:
            context_parts.append("=== TOOL EXECUTION RESULTS ===")
            for result in tool_results:
                tool_name = result.get('tool_name', 'unknown')
                tool_data = result.get('result', {})
                context_parts.append(f"\nTool: {tool_name}")
                context_parts.append(f"Result: {json.dumps(tool_data, indent=2)}")

        # Add loaded plans with FULL DETAILS - THIS IS WHERE THE DATA LIVES
        if loaded_plans:
            context_parts.append("\n=== BILLING PLAN DATA ===")
            for plan_id, plan_data in loaded_plans.items():
                context_parts.append(f"\n📋 Plan ID: {plan_id}")
                context_parts.append(f"Customer: {plan_data.get('customer_name', 'N/A')}")
                context_parts.append(f"Total Value: {plan_data.get('total_value', 0)} {plan_data.get('currency', 'USD')}")
                context_parts.append(f"Currency: {plan_data.get('currency', 'N/A')}")
                context_parts.append(f"Billing Frequency: {plan_data.get('billing_frequency', 'N/A')}")
                context_parts.append(f"Cadence: {plan_data.get('cadence', 'N/A')}")
                context_parts.append(f"Status: {plan_data.get('status', 'N/A')}")
                context_parts.append(f"Start Date: {plan_data.get('start_date', 'N/A')}")
                context_parts.append(f"End Date: {plan_data.get('end_date', 'N/A')}")

                # Add line items
                if plan_data.get('line_items'):
                    context_parts.append("\nLine Items:")
                    for idx, item in enumerate(plan_data['line_items'], 1):
                        context_parts.append(f"  {idx}. {item.get('description', 'N/A')}: {item.get('amount', 0)} {plan_data.get('currency', '')}")

                # Add ALL other fields from plan
                context_parts.append(f"\nComplete Plan Data:")
                context_parts.append(json.dumps(plan_data, indent=2))

        # Add invoices
        if loaded_invoices:
            context_parts.append("\n=== ASSOCIATED INVOICES ===")
            for plan_id, invoices in loaded_invoices.items():
                context_parts.append(f"\nPlan {plan_id} has {len(invoices)} invoices:")
                for inv in invoices:
                    context_parts.append(f"  - Invoice {inv.get('invoice_id')}: {inv.get('amount_invoiced')} {inv.get('currency')} ({inv.get('status')})")
                    context_parts.append(f"    Date: {inv.get('issue_date')}")

        # Add alerts
        if alerts:
            context_parts.append("\n=== DETECTED ALERTS ===")
            for alert in alerts:
                context_parts.append(f"\n⚠️ {alert.get('severity', 'info').upper()}: {alert.get('issue_type', 'Unknown')}")
                context_parts.append(f"   {alert.get('description', 'No description')}")
                context_parts.append(f"   Expected: {alert.get('expected_amount')} vs Actual: {alert.get('actual_amount')}")

        # Add pending proposals
        if pending_proposals:
            context_parts.append(f"\n=== PENDING PROPOSALS ===")
            context_parts.append(f"{len(pending_proposals)} action(s) awaiting approval")

        context = "\n".join(context_parts) if context_parts else "No additional context available"

        print(f"[DEBUG] Context being sent to LLM (first 500 chars):")
        print(context[:500])

        prompt = f"""You are a Financial Detective assistant helping with billing plans and revenue leakage analysis.

=== CONVERSATION HISTORY ===
{history_text}

=== AVAILABLE DATA & CONTEXT ===
{context}

=== USER'S CURRENT QUESTION ===
{current_query}

=== INSTRUCTIONS ===
CRITICAL: You have been provided with ACTUAL DATA above in the "AVAILABLE DATA & CONTEXT" section.

1. Answer the user's question using ONLY the data provided above
2. Quote specific numbers, amounts, and details from the context
3. If asked about total value, currency, dates, etc. - find it in the BILLING PLAN DATA section
4. DO NOT make up or guess any values
5. If the data is missing, say so clearly
6. Be precise and reference the actual data fields

Example good answers:
- "The total value of plan C-1001 is $120,000 USD according to the plan data."
- "Plan C-1001 uses USD currency and has a monthly billing cadence."
- "Based on the plan data, the customer is Acme Corp and the plan started on 2024-01-01."

Generate your response now using the actual data above:
"""

        callbacks = [self.langfuse_handler] if self.langfuse_handler else None
        response = self.llm.invoke(prompt, config={"callbacks": callbacks})
        agent_response = response.content

        print(f"[DEBUG] LLM generated response: {agent_response[:200]}...")

        # Return the response directly in the state
        return self.make_json_safe({
            "agent_response": agent_response
        })

    # ------------------------------------------------------------

    def investigate_node(self, state: AgentState) -> Dict[str, Any]:
        print("[DEBUG] investigate_node called")
        query = state.get("current_query", "")
        tool_calls = state.get("tool_calls", [])

        # Check if we have explicit tool calls with plan_id
        plan_id = None
        if tool_calls:
            last_call = tool_calls[-1]
            required_tools = last_call.get("required_tools", [])
            for tool in required_tools:
                if isinstance(tool, dict) and tool.get("name") == "load_plan":
                    plan_id = tool.get("arguments", {}).get("plan_id")
                    break

        # If no plan_id from tools, try to extract from query
        if not plan_id:
            print("[DEBUG] No plan_id in tools, extracting from query")
            import re
            plan_id_match = re.search(r'\b([A-Z]-\d{4})\b', query)
            if plan_id_match:
                plan_id = plan_id_match.group(1)
                print(f"[DEBUG] Extracted plan_id: {plan_id}")

        results = {}

        if plan_id:
            print(f"[DEBUG] Loading plan: {plan_id}")
            plan_result = self.tools.load_plan(plan_id)

            if plan_result.get("success"):
                plan = plan_result["plan"]
                results["loaded_plans"] = {plan_id: plan}
                print(f"[DEBUG] Plan loaded successfully: {plan_id}")

                # Load associated invoices
                invoices_result = self.tools.query_invoices(plan_id=plan_id)
                if invoices_result.get("success"):
                    results["loaded_invoices"] = {
                        plan_id: invoices_result["invoices"]
                    }
                    print(f"[DEBUG] Loaded {len(invoices_result['invoices'])} invoices for {plan_id}")

                # Check for alerts
                alerts = self.tools._detect_plan_issues(plan)
                if alerts:
                    results["alerts"] = alerts
                    print(f"[DEBUG] Found {len(alerts)} alerts for {plan_id}")
            else:
                print(f"[DEBUG] Failed to load plan: {plan_result.get('error')}")
                results["error"] = plan_result.get("error")
        else:
            print("[DEBUG] No plan_id found, cannot investigate")
            results["error"] = "Could not identify plan ID to investigate"

        results["next_action"] = "answer"
        return self.make_json_safe(results)

    # ------------------------------------------------------------

    def propose_action_node(self, state: AgentState) -> Dict[str, Any]:
        print("[DEBUG] propose_action_node called")
        return self.make_json_safe({
            "next_action": "answer",
            "needs_approval": True
        })

    # ------------------------------------------------------------

    def apply_action_node(self, state: AgentState) -> Dict[str, Any]:
        print("[DEBUG] apply_action_node called")
        proposals = state.get("pending_proposals", [])

        if not proposals:
            return self.make_json_safe({
                "error": "No pending proposals.",
                "next_action": "answer"
            })

        proposal = proposals[-1]
        result = self.tools.apply_action(proposal)

        if result.get("success"):
            return self.make_json_safe({
                "applied_actions": [proposal],
                "pending_proposals": [
                    p for p in proposals if p["action_id"] != proposal["action_id"]
                ],
                "next_action": "answer"
            })

        return self.make_json_safe({
            "error": result.get("error"),
            "next_action": "answer"
        })


# Router
def should_continue(state: AgentState) -> str:
    action = state.get("next_action", "end")
    print(f"[DEBUG] Router: next_action = {action}")

    if state.get("iteration_count", 0) > 10:
        print("[DEBUG] Router: Max iterations reached, ending")
        return "end"

    route_map = {
        "investigate": "investigate",
        "propose": "propose",
        "apply": "apply",
        "search": "execute_tools",
        "get_alerts": "execute_tools",
        "answer": "generate_response",
        "execute_tools": "execute_tools"
    }

    route = route_map.get(action, "generate_response")

    print(f"[DEBUG] Router: routing to {route}")
    return route