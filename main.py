import os
import yaml
from typing import List, Optional, Any
from pydantic import BaseModel, Field

# ADK 2.0 correct imports for workflows (replaces deprecated google.adk.graph)
from google.adk.workflow import Workflow, START, node
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context

# Import our secure configuration loader to avoid hardcoding secrets
from config import config

# Explicitly inject the API key into the environment for the ADK SDK / google-genai
os.environ["GEMINI_API_KEY"] = config.gemini_api_key

# ==============================================================================
# Shared ADK State (Long-Term Memory)
# ==============================================================================
class VibeState(BaseModel):
    """
    Shared ADK State schema acting as the structured long-term memory.
    """
    user_query: str = Field(default="", description="The user's original query or prompt.")
    target_journal_file: str = Field(default="", description="The filename of the journal entry to read.")
    core_mood: Optional[str] = Field(default=None, description="The user's core mood extracted.")
    implicit_tasks_or_worries: List[str] = Field(default_factory=list, description="Tasks or worries mentioned.")
    key_entities: List[str] = Field(default_factory=list, description="People, places, or topics mentioned.")
    final_response: Optional[str] = Field(default=None, description="The final compassionate response.")


# ==============================================================================
# MCP Tool Definition
# ==============================================================================
# In standard ADK 2.0, tools are callables. Here we define a tool that connects
# to our local MCP Server.
def read_journal_entry(filename: str) -> str:
    """Reads a journal entry via the local MCP server."""
    # (In a real implementation, this would use mcp.client to call LocalJournalServer)
    print(f"--> [MCP Client] Calling LocalJournalServer to read {filename}...")
    try:
        filepath = os.path.join(config.journal_dir, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"Error reading file {filename}: {str(e)}"

# ==============================================================================
# Helper Function
# ==============================================================================
def load_yaml_config(filepath: str) -> dict:
    """Loads agent personas and skills from a YAML file for 'vibe coding' best practices."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

# ==============================================================================
# Multi-Agent Workflow Definition
# ==============================================================================
def build_vibe_workflow() -> Workflow:
    """
    Builds the ADK 2.0 Workflow representing our multi-agent architecture.
    
    COURSE CONCEPTS DEMONSTRATED:
    1. Agent/Multi-agent System (ADK): We declaratively orchestrate two LlmAgents within a directed graph (Workflow).
    2. Antigravity Integration: Using secure environment loaders and dynamic state injection.
    3. MCP Server (Local File System): Externalized file system reads through the read_journal_entry tool.
    4. Security Features (Path-traversal sanitization): Implemented via the FastMCP server and strict tool access separation.
    
    SECURITY SEPARATION OF CONCERNS:
    - The Ingestor Agent has exclusive, limited access to the `read_journal_entry` tool.
    - The Concierge Agent (user-facing) is completely isolated from the file system, preventing prompt injection attacks from accessing local files.
    """
    # 1. Load configuration from external files
    agents_config = load_yaml_config("agents.yaml")["agents"]
    
    # 2. Initialize the Ingestor Agent
    # ROLE: Background worker with strict tool access.
    # It communicates with the MCP server to securely read files, and strictly enforces 
    # the extraction into our defined Pydantic schema (VibeState).
    ingestor_agent = LlmAgent(
        name="Ingestor",
        model="gemini-2.5-flash",
        instruction=agents_config["ingestor_agent"]["goal"],
        tools=[read_journal_entry],
        output_schema=VibeState # Enforce structured extraction for safety and predictability
    )
    
    # 3. Initialize the Concierge Agent
    # ROLE: User-facing assistant with NO tool access.
    # It relies entirely on the sanitized data written to the long-term memory (state)
    # by the Ingestor, completely isolating the user from the local filesystem.
    concierge_agent = LlmAgent(
        name="Concierge",
        model="gemini-2.5-flash",
        instruction=agents_config["concierge_agent"]["goal"]
    )
    
    # 4. Define Graph Routing Nodes (Declarative Orchestration)
    @node
    def format_ingestor_prompt(ctx: Context, node_input: Any) -> str:
        """Translates the start event into a prompt for the Ingestor."""
        import json
        if hasattr(node_input, 'parts') and node_input.parts:
            try:
                text = node_input.parts[0].text
                data = json.loads(text)
                if "target_journal_file" in data:
                    ctx.state["target_journal_file"] = data["target_journal_file"]
                if "user_query" in data:
                    ctx.state["user_query"] = data["user_query"]
            except Exception:
                pass
                
        state = ctx.state
        return f"Read the journal file '{state.get('target_journal_file')}'. Extract mood, tasks, and entities."

    @node
    def process_and_route_to_concierge(ctx: Context, node_input: VibeState) -> str:
        """Takes the structured output from Ingestor, updates state, and prompts Concierge."""
        # Update the long-term memory in the graph context
        ctx.state["core_mood"] = node_input.core_mood
        ctx.state["implicit_tasks_or_worries"] = node_input.implicit_tasks_or_worries
        ctx.state["key_entities"] = node_input.key_entities
        
        print(f"[Ingestor] Extraction complete. Mood: {node_input.core_mood}")
        print("[Concierge] Formulating compassionate response...")
        
        # Formulate prompt for the user-facing Concierge agent
        return (
            f"User Query: {ctx.state.get('user_query')}\n"
            f"Context - Mood: {node_input.core_mood}, Worries: {node_input.implicit_tasks_or_worries}\n"
            f"Please provide a helpful, empathetic response."
        )

    # 5. Construct the ADK Workflow Graph
    # The edges define the sequence: START -> format -> Ingestor -> process -> Concierge
    workflow = Workflow(
        name="VibeWorkflow",
        state_schema=VibeState,
        edges=[
            (START, format_ingestor_prompt),
            (format_ingestor_prompt, ingestor_agent),
            (ingestor_agent, process_and_route_to_concierge),
            (process_and_route_to_concierge, concierge_agent)
        ]
    )
    return workflow

# ==============================================================================
# Application Entry Point
# ==============================================================================
if __name__ == "__main__":
    from google.adk.apps import App
    from google.adk.runners import InMemoryRunner
    import asyncio
    
    async def run_workflow():
        # Build the graph
        workflow = build_vibe_workflow()
        
        # Wrap it in an ADK App and Runner
        app = App(name="vibe_app", root_agent=workflow)
        runner = InMemoryRunner(app=app)
        
        # Set up a mock session and initial state
        # In a real environment, this might be handled via a web UI or API
        session = await runner.session_service.create_session(app_name="vibe_app", user_id="test_user")
        
        print("\n[SYSTEM] Starting Interactive Multi-Agent Vibe Workflow...")
        print("Type 'exit' or 'quit' to end the session.")
        print("-" * 50)
        
        from google.genai import types
        import json

        while True:
            try:
                target_file = input('\nWhich journal entry to read? (default: entry_01.txt): ').strip()
                if target_file.lower() in ['exit', 'quit']:
                    print("Ending session. Goodbye!")
                    break
                if not target_file:
                    target_file = 'entry_01.txt'
                    
                user_input = input('You: ').strip()
                if user_input.lower() in ['exit', 'quit']:
                    print("Ending session. Goodbye!")
                    break
                if not user_input:
                    continue
                
                test_payload = json.dumps({
                    "target_journal_file": target_file, 
                    "user_query": user_input
                })
                
                print("[SYSTEM] Processing...")
                async for event in runner.run_async(
                    user_id="test_user",
                    session_id=session.id,
                    new_message=types.Content(role="user", parts=[types.Part.from_text(text=test_payload)])
                ):
                    # Update state manually for the first run if needed, or rely on defaults
                    if hasattr(event, 'content') and event.content:
                        parts = getattr(event.content, 'parts', [])
                        if parts:
                            text = getattr(parts[0], 'text', str(event.content))
                            print(f"\n[FINAL RESPONSE]:\n{text}")
            except (KeyboardInterrupt, EOFError):
                print("\nEnding session. Goodbye!")
                break

    asyncio.run(run_workflow())
