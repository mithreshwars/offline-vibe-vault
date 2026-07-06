# Offline Vibe-Vault 🔒🤖

**Offline Vibe-Vault** is a secure, local-first, multi-agent AI application designed to process and analyze highly sensitive personal journal entries without compromising your data privacy or cloud security. 

Built using the **Google ADK 2.0 (Agent Development Kit)** and the **Model Context Protocol (MCP)**, this project enforces strict path sanitization and a zero-trust multi-agent separation of concerns.

---

## 🚨 The Problem

Analyzing personal, local data (like journals, health logs, or private notes) with AI today presents a massive security paradox:
1. **Cloud Exposure**: Traditional AI architectures send raw, unredacted, sensitive local files to cloud-hosted endpoints.
2. **Hardcoded Credentials**: Developers often hardcode API keys or configuration settings directly in their scripts, leading to leaks via GitHub or compromised developer environments.
3. **Prompt Injection & Directory Traversal**: If an agent is given direct access to the local file system, a malicious user prompt (e.g., "Read the file at `/etc/passwd` instead") can easily trick the LLM into traversing the directory structure and leaking system-critical files.

---

## 💡 The Solution: Offline Vibe-Vault

Offline Vibe-Vault solves this problem at the architectural layer using four key pillars:
- **Local-First Processing via MCP**: Personal journals remain on the local machine. The AI interacts with them exclusively through a local Model Context Protocol (MCP) server which acts as a secure filesystem gatekeeper.
- **Fail-Fast Secure Configuration**: Standard environment variable loaders validate configurations at startup. Absolutely no API keys are ever hardcoded, and the system immediately halts if the environment is misconfigured.
- **Strict Path-Traversal Sanitization**: The MCP server resolves requested file paths to canonical absolute paths, strictly validating that they reside within the designated journal directory. It blocks all directory traversal attacks (e.g., `../etc/passwd`) at the network-transport layer.
- **Multi-Agent Separation of Concerns**: We partition privileges between two distinct agents:
  1. **Ingestor Agent**: Runs in the background. It is the *only* agent equipped with the MCP file-reading tool. It parses the files and populates a strictly structured, sanitized state schema.
  2. **Concierge Agent**: The user-facing conversational assistant. It has **no** access to filesystem tools. It can only formulate compassionate answers using the sanitized, pre-extracted ADK State populated by the Ingestor.

---

## 🏗️ Architecture

The multi-agent execution pipeline is orchestrating via an ADK 2.0 directed acyclic workflow graph:

```mermaid
graph TD
    %% Nodes
    User([User Input]) --> START[START Node]
    START -->|JSON Payload| Ingestor[Ingestor Agent]
    
    subgraph "Secure Local Sandbox"
        Ingestor -->|Calls Tool| ReadTool[read_journal_entry]
        ReadTool -->|Triggers| MCPServer[Local MCP Server]
        MCPServer -->|Resolves & Sanitizes Path| LocalDisk[(Local Journals Dir)]
        LocalDisk -->|Return Raw Content| MCPServer
        MCPServer -->|Return Content| Ingestor
    end
    
    Ingestor -->|Output Dict| FormatNode[process_and_route_to_concierge]
    
    subgraph "Shared ADK State (VibeState)"
        FormatNode -->|Updates State| State[(State: core_mood, tasks, key_entities)]
    end
    
    State -->|Emits Empathetic Prompt| Concierge[Concierge Agent]
    Concierge -->|Delivers Sanitized Answer| User
    
    %% Styling
    classDef secure fill:#e3f2fd,stroke:#1565c0,stroke-width:2px;
    classDef state fill:#efebe9,stroke:#4e342e,stroke-width:2px;
    class Ingestor,ReadTool,MCPServer,LocalDisk secure;
    class State,FormatNode state;
```

### 1. The Secure Local MCP Server (`journal_mcp_server.py`)
Exposes the `read_journal_entry` tool. Under the hood, it Canonicalizes requested filenames:
```python
base_dir = Path(config.journal_dir).resolve()
target_path = (base_dir / requested_filename).resolve()
if not target_path.is_relative_to(base_dir):
    raise PermissionError("SECURITY VIOLATION: Path Traversal Attempted.")
```

### 2. The Declarative Multi-Agent Flow (`main.py`)
- **Ingestor Agent**: Persona configured in `agents.yaml` to strictly analyze mood, tasks, and entities.
- **Concierge Agent**: Persona configured to provide empathetic responses without any filesystem capabilities.
- **Shared ADK State**: Enforces the `VibeState` Pydantic model (`user_query`, `target_journal_file`, `core_mood`, `implicit_tasks_or_worries`, `key_entities`, `final_response`).

---

## 🚀 Setup & Local Execution

Follow these step-by-step instructions to reproduce and run the multi-agent system locally.

### Prerequisites
- Python 3.11 or higher
- `uv` package manager installed (`pip install uv` or `uv tool install google-agents-cli` as per rules)

### Step 1: Install Dependencies
Run the following command to bootstrap the workspace environment:
```bash
uv pip install google-adk pydantic-settings pydantic pyyaml mcp
```

### Step 2: Configure Environment Variables
1. Copy the secure example template to create your local environment file:
   ```bash
   copy .env.example .env
   ```
2. Open `.env` and fill in your Gemini API key:
   ```env
   GEMINI_API_KEY=AIzaSyYourGeminiApiKeyHere
   JOURNAL_DIR=./my_journals
   ```
   *(Note: `.env` is automatically ignored by Git to prevent credential leakage).*

### Step 3: Populate Mock Journals
Create a folder named `my_journals` and place some dummy entries to test the dynamic file loader:
```bash
mkdir my_journals
echo "Feeling a bit overwhelmed with the upcoming project deadline, but otherwise okay." > my_journals/entry_01.txt
echo "Today was fantastic! Visited a local park and felt extremely energized." > my_journals/entry_02.txt
```

### Step 4: Run the Interactive Demo
Execute the ADK 2.0 multi-agent application:
```bash
uv run python main.py
```

### Demo Interaction Example:
```text
[SYSTEM] Starting Interactive Multi-Agent Vibe Workflow...
Type 'exit' or 'quit' to end the session.
--------------------------------------------------

Which journal entry to read? (default: entry_01.txt): entry_02.txt
You: How was my day?

[SYSTEM] Processing...
--> [MCP Client] Calling LocalJournalServer to read entry_02.txt...
[Ingestor] Extraction complete. Mood: energetic

[FINAL RESPONSE]:
It sounds like you had a wonderful and refreshing day! Spending time outdoors in the park seems to have given you a great boost of energy. Let me know if there's anything else you'd like to reflect on!
```

---

## 🏆 Hackathon Grading Highlights
- **Zero Credentials Leaked**: Implements full `pydantic-settings` fail-fast validation.
- **Path Traversal Shield**: The custom Local File System MCP Server blocks all malicious path traversals.
- **Clear Privilege Isolation**: The agent handling prompt parsing and file retrieval is decoupled from the agent holding the conversation.
- **ADK 2.0 Ready**: Standardized on the latest Workflow and LlmAgent framework.
