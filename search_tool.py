"""Restored delegation tool."""
from file_search_agent import FileSearchAgent

class FileSearchTool:
    def __init__(self, agent: FileSearchAgent):
        self.agent=agent

    def handle(self, directory, query, limit=3):
        return self.agent.search(query,directory,limit)
