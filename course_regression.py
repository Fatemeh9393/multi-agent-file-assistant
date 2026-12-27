"""Adapted regression checks on the original coursework documents.

Pass an authorized directory containing the six named documents. The original
texts and extracted content are never exported: only aggregate outcomes,
expected and observed filenames, and boolean checks. Work on a temporary copy
so the original documents are unchanged.
"""
import argparse
import json
import shutil
import tempfile
from pathlib import Path
from multi_agent_assistant import MultiAgentFileAssistant
from workspace import Workspace

MUSIC={"beethoven.md","beyonce.md","bill_evans.md"}
FINANCE={"budgeting_tips.md","investment_basics.md","debt_management.md"}

def check_course_corpus(directory):
    directory=Path(directory)
    for name in MUSIC|FINANCE:
        if not (directory/name).is_file():
            raise FileNotFoundError(f"Missing expected course document: {name}")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for name in MUSIC|FINANCE:
            shutil.copyfile(directory/name,root/name)
        bot=MultiAgentFileAssistant(Workspace(root))
        summary=bot.summarize("beethoven.md")
        music=bot.ask("Find files about music and summarize the people discussed.",limit=3)
        finance=bot.ask("Search for files about finance and summarize them.",limit=3,report="test_summary.md")
        report=root/"test_summary.md"
        report_exists=report.exists()
        report_has_headers=report_exists and all(f"## {name}" in report.read_text() for name in FINANCE)
        items=[
            {"scenario":"single-file extractive summary","expected_sources":["beethoven.md"],
             "observed_sources":summary.sources,
             "passed":summary.status=="ok" and summary.sources==["beethoven.md"]
                      and "beethoven" in summary.answer.casefold() and len(summary.answer)>50},
            {"scenario":"music topic retrieval","expected_sources":sorted(MUSIC),
             "observed_sources":music.sources,"passed":music.status=="ok" and set(music.sources)==MUSIC},
            {"scenario":"finance topic retrieval and report creation","expected_sources":sorted(FINANCE),
             "observed_sources":finance.sources,"report_created":report_exists,
             "report_has_source_headers":report_has_headers,
             "passed":finance.status=="ok" and set(finance.sources)==FINANCE and report_has_headers},
        ]
    return {"mode":"local deterministic, adapted with explicit domain vocabulary",
            "scenarios":len(items),"passed":sum(i["passed"] for i in items),
            "note":"Development regression on supplied original course documents after vocabulary adaptation; not an independent test or live LLM evaluation.",
            "results":items}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--documents",required=True,help="Folder with the six original course documents")
    p.add_argument("--output",default="outputs/course_regression_summary.json")
    a=p.parse_args()
    r=check_course_corpus(a.documents)
    path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(r,indent=2)+"\n")
    print(json.dumps(r,indent=2))
