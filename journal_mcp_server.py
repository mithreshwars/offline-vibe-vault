import os
from pathlib import Path
from mcp.server.fastmcp import FastMCP
# Import our secure configuration loader to retrieve JOURNAL_DIR securely
from config import config

# ==============================================================================
# MCP Server Initialization
# ==============================================================================
# We initialize the MCP (Model Context Protocol) server. This server acts as a 
# bridge between our AI agents and the local file system. By running locally, 
# it ensures that highly sensitive personal data (like journal entries) never 
# leaves the host machine unless explicitly requested and processed by the agent.
# The FastMCP wrapper simplifies the registration of tools and resources.
mcp = FastMCP("LocalJournalServer")

# ==============================================================================
# Path Sanitization and Security Architecture
# ==============================================================================
def sanitize_path(requested_filename: str) -> Path:
    """
    Sanitizes the requested filename and ensures it strictly resides within the 
    configured JOURNAL_DIR. This prevents Path Traversal attacks (e.g., passing
    '../../../etc/passwd' or '..\\..\\Windows\\System32\\config\\SAM').

    Security Rubric Checkpoints:
    1. Base Directory Resolution: We resolve the configured JOURNAL_DIR to its 
       absolute, canonical path.
    2. Target Resolution: We resolve the requested filename relative to the 
       base directory to its absolute, canonical path.
    3. Strict Prefix Checking: We verify that the resolved target path is 
       strictly a child of the base directory. 

    Args:
        requested_filename (str): The untrusted filename requested by the client.

    Returns:
        Path: The validated and sanitized absolute Path object.

    Raises:
        PermissionError: If a path traversal is detected.
        FileNotFoundError: If the file does not exist.
    """
    # 1. Base Directory Resolution
    # We use pathlib to resolve the JOURNAL_DIR from our secure config.
    # resolve() makes the path absolute and resolves any symlinks.
    base_dir = Path(config.journal_dir).resolve()

    # Create the base directory if it doesn't exist, to prevent errors on first run.
    if not base_dir.exists():
        base_dir.mkdir(parents=True, exist_ok=True)

    # 2. Target Resolution
    # We construct the target path by joining the base directory with the requested filename.
    # We then call resolve() to evaluate any '../' or './' components.
    target_path = (base_dir / requested_filename).resolve()

    # 3. Strict Prefix Checking (Anti-Traversal)
    # We check if the target_path is relative to the base_dir.
    # If the user passed '../../some_other_folder/file', the target_path 
    # would resolve outside of base_dir, and is_relative_to will return False.
    if not target_path.is_relative_to(base_dir):
        # SECURITY VIOLATION: We throw a clear, descriptive error that blocks execution
        # without revealing the underlying system path structure.
        raise PermissionError(
            f"SECURITY VIOLATION: Attempted Path Traversal. Access to paths outside "
            f"the designated journal directory is strictly prohibited."
        )
    
    # Optional: Ensure it's a file, not a directory
    if target_path.is_dir():
        raise PermissionError(
            f"SECURITY VIOLATION: Requested path is a directory, not a file."
        )

    return target_path


# ==============================================================================
# MCP Tool Registration
# ==============================================================================
# The @mcp.tool decorator registers this function as an accessible tool for 
# the AI agents communicating via the MCP protocol. The type hints and docstring
# are automatically parsed by FastMCP to inform the agent on how to use the tool.
@mcp.tool()
def read_journal_entry(filename: str) -> str:
    """
    Reads the contents of a specific private journal entry from the local file system.
    This tool has built-in path sanitization to prevent path traversal attacks.

    Args:
        filename: The name of the journal file to read (e.g., '2026-07-05.txt').
                  Do not include absolute paths; only provide the filename.

    Returns:
        The text content of the requested journal entry.
    """
    try:
        # Step 1: Securely resolve and sanitize the path
        safe_path = sanitize_path(filename)
        
        # Step 2: Verify file existence before reading
        if not safe_path.exists():
            return f"Error: Journal entry '{filename}' does not exist."
            
        # Step 3: Read and return the contents
        # We explicitly specify utf-8 encoding to prevent cross-platform decoding issues.
        with open(safe_path, 'r', encoding='utf-8') as f:
            return f.read()

    except PermissionError as pe:
        # Catch our custom security violations and return them as an error string
        # so the agent understands the failure reason.
        return str(pe)
    except Exception as e:
        # Catch unexpected errors to prevent the MCP server from crashing
        return f"An unexpected error occurred while reading the journal: {str(e)}"

# ==============================================================================
# Server Execution
# ==============================================================================
if __name__ == "__main__":
    # Start the FastMCP server utilizing stdio for communication.
    # This is the standard method for running local MCP servers as subprocesses.
    print("[SECURITY INFO] Starting LocalJournalServer MCP with strict path sanitization...", flush=True)
    mcp.run(transport='stdio')
