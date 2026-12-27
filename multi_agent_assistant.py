"""File assistant coordinator. The local path is deterministic and requires no API key."""
from __future__ import annotations
import argparse
from dataclasses import asdict, dataclass, field
import json
import logging
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from workspace import Workspace, WorkspaceError
from file_search_agent import FileSearchAgent
from file_summarizer_agent import FileSummarizerAgent
from search_tool import FileSearchTool
from summarizer_tool import FileSummarizerTool
from file_tools import write_file

LOG=logging.getLogger("file_assistant")

@dataclass
class Answer:
    request_id: str
    status: str
    answer: str
    sources: list[str] = field(default_factory=list)
    skipped: dict[str,int] = field(default_factory=dict)
    elapsed_ms: float = 0.0
    error_code: str | None = None

class MultiAgentFileAssistant:
    def __init__(self, workspace: Workspace):
        self.workspace=workspace
        self.search_tool=FileSearchTool(FileSearchAgent(workspace))
        self.summarizer_tool=FileSummarizerTool(FileSummarizerAgent(workspace))

    def ask(self, query, directory=".", limit=3, report=None):
        start=perf_counter(); rid=uuid4().hex[:12]
        LOG.info("request=%s event=start mode=local",rid)
        try:
            result=self.search_tool.handle(directory,query,limit)
            if not result.matches:
                answer=Answer(rid,"no_match","No matching documents found within the readable workspace.",
                              skipped=result.skipped)
            else:
                parts=[]; sources=[]; skipped=dict(result.skipped)
                for match in result.matches:
                    try:
                        summary=self.summarizer_tool.handle(match.source,query)
                    except WorkspaceError as exc:
                        skipped[exc.code]=skipped.get(exc.code,0)+1
                        LOG.warning("request=%s stage=summarize code=%s",rid,exc.code)
                        continue
                    if summary.excerpts:
                        sources.append(summary.source)
                        parts.append(f"[{summary.source}]\n"+"\n".join("- "+e for e in summary.excerpts))
                status="partial" if skipped else "ok"
                if not sources:
                    status="no_match"
                answer=Answer(rid,status,"\n\n".join(parts) if parts else "No readable evidence found.",
                              sources,skipped)
                if report and sources:
                    # The CLI caller, not an LLM, chooses the new destination.
                    report_content="# File assistant report\n\n"+"\n\n".join(
                        f"## {part.split(chr(10),1)[0][1:-1]}\n"+part.split(chr(10),1)[1]
                        for part in parts
                    )
                    write_file(self.workspace,report,report_content)
        except WorkspaceError as exc:
            answer=Answer(rid,"error",exc.message,error_code=exc.code)
            LOG.warning("request=%s event=error code=%s",rid,exc.code)
        answer.elapsed_ms=round((perf_counter()-start)*1000,3)
        LOG.info("request=%s event=end status=%s sources=%d elapsed_ms=%.3f",
                 rid,answer.status,len(answer.sources),answer.elapsed_ms)
        return answer

    def summarize(self,path,query=""):
        start=perf_counter();rid=uuid4().hex[:12]
        try:
            summary=self.summarizer_tool.handle(path,query)
            text=f"[{summary.source}]\n"+"\n".join("- "+e for e in summary.excerpts)
            result=Answer(rid,"ok" if summary.excerpts else "no_match",text,
                          [summary.source] if summary.excerpts else [])
        except WorkspaceError as exc:
            result=Answer(rid,"error",exc.message,error_code=exc.code)
            LOG.warning("request=%s event=error code=%s",rid,exc.code)
        result.elapsed_ms=round((perf_counter()-start)*1000,3)
        return result

def run_multi_agent_assistant(prompt: str, workspace="demo_documents", **kwargs) -> str:
    """Compatibility entry point for local use. Optional Langroid mode is a separate CLI option."""
    return MultiAgentFileAssistant(Workspace(workspace)).ask(prompt,**kwargs).answer

def configure_logging(log_path=None):
    # No raw queries, document contents, absolute paths, or keys in application logs.
    handlers=[logging.StreamHandler()]
    if log_path:
        handlers.append(logging.FileHandler(log_path,encoding="utf-8"))
    LOG.setLevel(logging.INFO)
    LOG.propagate=False
    LOG.handlers.clear()
    formatter=logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for h in handlers:
        h.setFormatter(formatter);LOG.addHandler(h)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace",default="demo_documents")
    p.add_argument("--mode",choices=["local","langroid"],default="local")
    p.add_argument("--query")
    p.add_argument("--summarize")
    p.add_argument("--directory",default=".")
    p.add_argument("--limit",type=int,default=3)
    p.add_argument("--report",help="Optional new relative .txt/.md report path; local mode only.")
    p.add_argument("--log",help="Optional application log file chosen by caller.")
    p.add_argument("--allow-remote",action="store_true",help="Consent to sending permitted demo excerpts to configured LLM.")
    args=p.parse_args()
    if bool(args.query)==bool(args.summarize):
        p.error("provide exactly one of --query and --summarize")
    configure_logging(args.log)
    try:
        ws=Workspace(args.workspace)
        if args.mode=="langroid":
            if not args.allow_remote or args.summarize or args.report or args.directory!="." or args.limit!=3:
                p.error("Langroid mode requires --query and --allow-remote; report, directory and other overrides are unavailable.")
            from langroid_integration import run_langroid
            result=run_langroid(ws,args.query)
            print(json.dumps(result,indent=2));return 0 if result.get("status")!="error" else 2
        assistant=MultiAgentFileAssistant(ws)
        if args.summarize and args.report:
            p.error("--report is supported only with --query")
        result=assistant.summarize(args.summarize) if args.summarize else assistant.ask(
            args.query,args.directory,args.limit,args.report)
        print(json.dumps(asdict(result),indent=2));return 2 if result.status=="error" else 0
    except WorkspaceError as exc:
        print(json.dumps({"status":"error","error_code":exc.code,"answer":exc.message}));return 2

if __name__=="__main__":
    raise SystemExit(main())
