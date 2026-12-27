"""Deterministic lexical search specialist; shared by local and Langroid modes."""
from __future__ import annotations
import re
from dataclasses import dataclass
import logging
from file_tools import list_files, read_file
from workspace import Workspace, WorkspaceError

LOG=logging.getLogger("file_assistant")
STOP=set("a an and are as at be been by can could did do does for from had has have how i in is it me of on or please should show summarize summary tell that the their them these this to was were what when where which who why will with would you your find file files document documents about all give want need list information related".split())

# Explicit, small domain vocabulary expansion; not an embedding or general semantic model.
TOPIC_TERMS={
    "music": {"musical","musician","jazz","pianist","piano","composer","singer","album","orchestra"},
    "finance": {"financial","budget","budgeting","debt","investment","investing","savings","expenses","spending"},
}

def tokens(s):
    return set(re.findall(r"[a-z0-9]+", s.lower()))-STOP

@dataclass(frozen=True)
class Match:
    source: str
    score: int
    matched_terms: tuple[str,...]

@dataclass
class SearchResult:
    matches: list[Match]
    skipped: dict[str,int]
    examined: int

class FileSearchAgent:
    def __init__(self, workspace: Workspace):
        self.workspace=workspace

    def search(self, query, directory=".", limit=3):
        terms=tokens(query)
        if not terms or len(query)>500 or not 1<=limit<=10:
            raise WorkspaceError("INVALID_QUERY","Provide a 1–500 character meaningful query and 1–10 results.")
        expanded=set().union(*(TOPIC_TERMS.get(t,set()) for t in terms)) - terms
        matches,skipped,examined=[],{},0
        for path in list_files(self.workspace,directory):
            try: doc=read_file(self.workspace,path)
            except WorkspaceError as exc:
                skipped[exc.code]=skipped.get(exc.code,0)+1
                LOG.warning("stage=search event=skip code=%s",exc.code)
                continue
            examined+=1
            title=tokens(path.replace("_"," ").replace("-"," "))
            body=tokens(doc.text)
            common=terms & (title|body)
            related=expanded & (title|body)
            # Exact query matches get higher weight than topic expansions.
            score=3*len(common)+2*len(terms&title)+len(related)
            if score:
                matches.append(Match(doc.source,score,tuple(sorted(common|related))))
        matches.sort(key=lambda x:(-x.score,x.source))
        LOG.info("stage=search event=complete examined=%d matches=%d skipped=%d",examined,len(matches),sum(skipped.values()))
        return SearchResult(matches[:limit],skipped,examined)
