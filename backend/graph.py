"""
LangGraph Workflow for Financial Detective Agent
"""
from datetime import datetime
import traceback
from langgraph.graph import StateGraph, END
from typing import Dict, Any

from state import AgentState
from nodes import FinancialDetectiveNodes, should_continue
from tools import FinancialTools
from vector_store import FinancialVectorStore


def create_financial_detective_graph(
    tools: FinancialTools,
    vector_store: FinancialVectorStore,
    google_api_key: str,
    langfuse_public_key: str = None,
    langfuse_secret_key: str = None,
    langfuse_host: str = None
):
    """
    Create the LangGraph workflow for the Financial Detective Agent
    """

    # Initialize nodes
    nodes = FinancialDetectiveNodes(
        tools=tools,
        vector_store=vector_store,
        google_api_key=google_api_key,
        langfuse_public_key=langfuse_public_key,
        langfuse_secret_key=langfuse_secret_key,
        langfuse_host=langfuse_host
    )

    # Create the graph
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("understand_intent", nodes.understand_intent_node)
    workflow.add_node("execute_tools", nodes.execute_tools_node)
    workflow.add_node("investigate", nodes.investigate_node)
    workflow.add_node("propose", nodes.propose_action_node)
    workflow.add_node("apply", nodes.apply_action_node)
    workflow.add_node("generate_response", nodes.generate_response_node)

    # Set entry point
    workflow.set_entry_point("understand_intent")

    # Add conditional edges from understand_intent
    workflow.add_conditional_edges(
        "understand_intent",
        should_continue,
        {
            "investigate": "investigate",
            "propose": "propose",
            "apply": "apply",
            "execute_tools": "execute_tools",
            "generate_response": "generate_response",
            "end": END
        }
    )

    # Edges from other nodes
    workflow.add_edge("execute_tools", "generate_response")
    workflow.add_edge("investigate", "generate_response")
    workflow.add_edge("propose", "generate_response")
    workflow.add_edge("apply", "generate_response")
    workflow.add_edge("generate_response", END)

    # Compile the graph
    app = workflow.compile()

    return app


class FinancialDetectiveAgent:
    """
    Main agent class for handling conversations
    """
    def __init__(self,
                 google_api_key: str,
                 pinecone_api_key: str,
                 data_dir: str = "./data",
                 sandbox_dir: str = "./data/sandbox",
                 langfuse_public_key: str = None,
                 langfuse_secret_key: str = None,
                 langfuse_host: str = None):
        """Initialize the Financial Detective Agent"""

        print(f"[DEBUG] Initializing FinancialDetectiveAgent...")

        # Initialize tools
        self.tools = FinancialTools(data_dir=data_dir, sandbox_dir=sandbox_dir)
        print(f"[DEBUG] Tools initialized")

        # Initialize vector store
        self.vector_store = FinancialVectorStore(
            google_api_key=google_api_key,
            pinecone_api_key=pinecone_api_key
        )
        print(f"[DEBUG] Vector store initialized")

        # Create graph
        self.graph = create_financial_detective_graph(
            tools=self.tools,
            vector_store=self.vector_store,
            google_api_key=google_api_key,
            langfuse_public_key=langfuse_public_key,
            langfuse_secret_key=langfuse_secret_key,
            langfuse_host=langfuse_host
        )
        print(f"[DEBUG] Graph created")

        # Initialize state for conversation
        self.conversation_state = {
            "messages": [],
            "current_query": "",
            "tool_calls": [],
            "tool_results": [],
            "active_plan_ids": [],
            "loaded_plans": {},
            "loaded_invoices": {},
            "pending_proposals": [],
            "applied_actions": [],
            "alerts": [],
            "next_action": "answer",
            "needs_approval": False,
            "agent_response": "",
            "error": None,
            "conversation_id": "",
            "iteration_count": 0
        }
        print(f"[DEBUG] FinancialDetectiveAgent initialization complete")

    def chat(self, user_message: str) -> Dict[str, Any]:
        """
        Process a user message and return agent response

        Args:
            user_message: User's input message

        Returns:
            Dict containing agent response and updated state
        """
        print(f"\n{'='*60}")
        print(f"[DEBUG] chat() called with message: {user_message}")
        print(f"{'='*60}\n")

        try:
            # Add user message to conversation
            user_msg = {
                "role": "user",
                "content": user_message,
                "timestamp": datetime.now().isoformat()
            }

            # Update state
            self.conversation_state["messages"].append(user_msg)
            self.conversation_state["current_query"] = user_message

            print(f"[DEBUG] Invoking graph with state...")
            print(f"[DEBUG] State before invoke: loaded_plans = {list(self.conversation_state.get('loaded_plans', {}).keys())}")

            # Run the graph
            result = self.graph.invoke(self.conversation_state)

            print(f"\n[DEBUG] Graph returned!")
            print(f"[DEBUG] Result keys: {result.keys()}")
            print(f"[DEBUG] loaded_plans in result: {list(result.get('loaded_plans', {}).keys())}")
            print(f"[DEBUG] agent_response present: {'agent_response' in result}")

            if result.get("agent_response"):
                print(f"[DEBUG] Agent response: {result['agent_response'][:200]}...")
            else:
                print(f"[WARNING] No agent_response in result!")

            # CRITICAL: Update conversation state with result
            # Merge loaded_plans explicitly
            if result.get("loaded_plans"):
                if "loaded_plans" not in self.conversation_state:
                    self.conversation_state["loaded_plans"] = {}
                self.conversation_state["loaded_plans"].update(result.get("loaded_plans"))
                print(f"[DEBUG] Merged loaded_plans: {list(self.conversation_state['loaded_plans'].keys())}")

            # Update other fields
            for key in ["loaded_invoices", "alerts", "pending_proposals", "applied_actions"]:
                if key in result:
                    self.conversation_state[key] = result[key]

            # Add assistant message to history
            if result.get("agent_response"):
                assistant_msg = {
                    "role": "assistant",
                    "content": result.get("agent_response"),
                    "timestamp": datetime.now().isoformat()
                }
                self.conversation_state["messages"].append(assistant_msg)

            response_dict = {
                "response": result.get("agent_response", "I apologize, but I couldn't generate a response."),
                "alerts": result.get("alerts", []),
                "pending_proposals": result.get("pending_proposals", []),
                "applied_actions": result.get("applied_actions", []),
                "error": result.get("error")
            }

            print(f"\n[DEBUG] Returning response to API")
            print(f"{'='*60}\n")
            return response_dict

        except Exception as e:
            error_msg = f"An error occurred: {str(e)}"
            print(f"\n[ERROR] Error in chat method:")
            print(traceback.format_exc())
            print(f"{'='*60}\n")
            return {
                "response": error_msg,
                "alerts": [],
                "pending_proposals": [],
                "applied_actions": [],
                "error": str(e)
            }

    async def chat_stream(self, user_message: str):
        """
        Stream agent response (for real-time UI updates)

        Args:
            user_message: User's input message

        Yields:
            Chunks of agent response
        """
        # For now, return the full response
        # In production, you'd implement true streaming with LangGraph
        result = self.chat(user_message)
        yield result

    def get_conversation_history(self) -> list:
        """Get the full conversation history"""
        return self.conversation_state.get("messages", [])

    def get_alerts(self) -> list:
        """Get all detected alerts"""
        return self.tools.get_all_alerts()

    def reset_conversation(self):
        """Reset the conversation state"""
        self.conversation_state = {
            "messages": [],
            "current_query": "",
            "tool_calls": [],
            "tool_results": [],
            "active_plan_ids": [],
            "loaded_plans": {},
            "loaded_invoices": {},
            "pending_proposals": [],
            "applied_actions": [],
            "alerts": [],
            "next_action": "answer",
            "needs_approval": False,
            "agent_response": "",
            "error": None,
            "conversation_id": "",
            "iteration_count": 0
        }


if __name__ == "__main__":
    from dotenv import load_dotenv
    import os

    load_dotenv()

    # Initialize agent
    agent = FinancialDetectiveAgent(
        google_api_key=os.getenv("GOOGLE_API_KEY"),
        pinecone_api_key=os.getenv("PINECONE_API_KEY"),
        data_dir="./data",
        langfuse_public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
        langfuse_secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
        langfuse_host=os.getenv("LANGFUSE_HOST")
    )

    # Test conversation
    print("Financial Detective Agent initialized!\n")

    test_queries = [
        "Can you check plan C-1001 for any issues?",
        "What currency is that plan in?",
        "Show me all alerts"
    ]

    for query in test_queries:
        print(f"\nUser: {query}")
        result = agent.chat(query)
        print(f"Agent: {result['response']}")

        if result.get("alerts"):
            print(f"\nAlerts: {len(result['alerts'])} found")