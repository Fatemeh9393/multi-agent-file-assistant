"""
Task 5-6-7 Part 3: Multi-Agent File Assistant

Create the main orchestrator agent that coordinates multiple specialized agents
to handle complex file operations. This agent uses both FileSearchTool and
FileSummarizerTool to fulfill user requests.

Complete the TODOs below to implement the multi-agent assistant.
"""

import os
from dotenv import load_dotenv
import langroid as lr
import langroid.language_models as lm
from langroid.agent.tools.orchestration import DoneTool
from file_tools import ListDirTool, ReadFileTool, WriteFileTool
from search_tool import FileSearchTool
# TODO 1: Import the tool classes from modules in this folder:
#  FileSearchTool, FileSummarizerTool,
from summarizer_tool import FileSummarizerTool
#  ListDirTool, ReadFileTool, WriteFileTool
# Load environment variables from .env file
load_dotenv()

# Get model from environment, default to Gemini if not set
CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gemini-2.5-flash")


class MultiAgentFileAssistantConfig(lr.ChatAgentConfig):
    """Configuration for the main multi-agent file assistant."""
    
    # TODO 2: Set a descriptive name for the orchestrator agent - NO SPACES!
    name: str = "MultiAgentFileAssistant"

    
    # TODO 3: Configure the LLM
    # Hint: Use lm.OpenAIGPTConfig with chat_model=CHAT_MODEL
    # and temperature=0.1 for consistent behavior
    llm: lm.OpenAIGPTConfig = lm.OpenAIGPTConfig(
    chat_model=CHAT_MODEL,
    temperature=0.1,
)

    # TODO 4: Remind LLM about using tools
    # IMPORTANT -- this nudges the assistant to use tools when it forgets
    handle_llm_no_tool: str = f"""
    You FORGOT to use one of your TOOLs! Remember that:
    - Use {FileSearchTool.name()} to search for files by name or content.
    - Use {FileSummarizerTool.name()} to summarize the contents of one or more files.
    - Use {ListDirTool.name()} to list the contents of a directory.
    - Use {ReadFileTool.name()} to read the contents of a specific file.
    - Use {WriteFileTool.name()} to create or update files with new content.
    Always respond by choosing exactly ONE suitable tool (or {DoneTool.name()} when you are finished).
    """
    # TODO 5: Write a comprehensive system message that:
    # - Explains this is the main file assistant that helps a user with
    #   requests about files.
    # - Describe when to use each tool:
    #   * Specialized tools: FileSearchTool, FileSummarizerTool
    #   * WriteFileTool
    #   * DoneTool (IMPORTANT: mention using this when task is complete)
    # - Provides guidance on handling complex requests:
    #   * Break down complex tasks into steps
    # - IMPORTANT: Require that it must use DoneTool.name() when task is complete
    # - Note - do not change the last CRITICAL note about using one tool at a time!
system_message: str = f"""
    You are the main multi-agent file assistant orchestrator.
    You help the user with any request involving files in the workspace.

    You DO NOT directly read or modify files yourself. Instead, you coordinate
    specialized tools and agents:

    - Use {FileSearchTool.name()} to search for files by name or by content,
      e.g., "find all files about music" or "find finance-related notes".
    - Use {FileSummarizerTool.name()} to summarize the contents of files that
      have been identified (for example, after using the search tool).
    - Use {ListDirTool.name()} to list the contents of a directory, see what
      files and folders exist, and orient yourself in the filesystem.
    - Use {ReadFileTool.name()} when you need to read the full contents of a
      specific file to answer detailed questions.
    - Use {WriteFileTool.name()} to create or update files with synthesized
      summaries, reports, or any content the user requests.

    For complex user requests:
    - Break the problem into smaller, clear steps.
    - Decide which tool to call first (search, summarize, list, read, write).
    - Call ONE tool at a time, wait for the result, then decide the next step.
    - Combine results from multiple tools to produce a clear final answer.

    When you have completely finished the user's request, you MUST call the
    {DoneTool.name()} tool to signal completion, and put a clear, detailed
    final answer in its `content` field. This final answer should describe
    what you did and what you found, and include any summaries or results
    the user asked for.

    If something goes wrong (no matching files, missing directory, etc.),
    explain the issue clearly in the `content` of {DoneTool.name()} and
    suggest what the user can try next.

    CRITICAL: You CANNOT use multiple tools at once! You must use ONE tool at a time,
        wait for the result, and THEN decide what to do next.
    """

def run_multi_agent_assistant(prompt: str) -> str:
    """
    Create and run the multi-agent file assistant.
    
    Args:
        prompt: The user's request
        
    Returns:
        The assistant's response after coordinating with specialized agents
    """
    # TODO 6: Create the MultiAgentFileAssistantConfig
    config = MultiAgentFileAssistantConfig()
   
    # TODO 7: Create the ChatAgent
    agent = lr.ChatAgent(config)
    
    # TODO 8: Enable the agent to use all required tools
    agent.enable_message(ListDirTool)
    agent.enable_message(ReadFileTool)
    agent.enable_message(WriteFileTool)
    agent.enable_message(FileSearchTool)
    agent.enable_message(FileSummarizerTool)
    agent.enable_message(DoneTool)


    # TODO 9: Create a Task with interactive=False
    task = lr.Task(agent, interactive=False)

    
    # TODO 10: Run the task with the prompt
    # Note: No need to specify turns when using DoneTool
    result = task.run(prompt)
    
    # TODO 11: Return the result
    # Hint: result is of type ChatDocument, which has a content attribute of type str
    return result.content


# Example usage (uncomment to test)
# if __name__ == "__main__":
#     # Test complex request that needs multiple agents
#     response = run_multi_agent_assistant(
#         "Find all files about music and give me a summary of each one"
#     )
#     print("Multi-agent response:")
#     print(response)
#     
#     # Test another complex request
#     response = run_multi_agent_assistant(
#         "Search for finance-related files and create a summary report in myfiles/finance_summary.txt"
#     )
#     print("\nFinance summary response:")
#     print(response)