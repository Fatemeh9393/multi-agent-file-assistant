"""Delegate evidence extraction to the summarizer specialist."""
from file_summarizer_agent import FileSummarizerAgent

class FileSummarizerTool:
    def __init__(self, agent: FileSummarizerAgent):
        self.agent=agent

    def handle(self, file_path, query=""):
        return self.agent.summarize(file_path,query)
