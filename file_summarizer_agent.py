"""Extractive evidence specialist: local mode quotes source sentences verbatim."""
from __future__ import annotations
from dataclasses import dataclass
import logging
import re
from file_tools import read_file
from file_search_agent import tokens
from workspace import Workspace

LOG=logging.getLogger("file_assistant")

@dataclass(frozen=True)
class Summary:
    source: str
    excerpts: tuple[str,...]

class FileSummarizerAgent:
    def __init__(self, workspace: Workspace):
        self.workspace=workspace

    def summarize(self,path,query="",max_sentences=3):
        if not 1<=max_sentences<=5:
            raise ValueError("max_sentences must be 1–5")
        doc=read_file(self.workspace,path)
        # Retain literal text (except whitespace separators); quote rather than fabricate.
        sentences=[x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+",doc.text) if x.strip()]
        terms=tokens(query)
        ranked=sorted(range(len(sentences)),key=lambda i:(-len(terms&tokens(sentences[i])),i))
        chosen=sorted(ranked[:max_sentences])
        evidence=tuple(sentences[i][:500] for i in chosen)
        LOG.info("stage=summarize event=complete excerpts=%d",len(evidence))
        return Summary(doc.source,evidence)
