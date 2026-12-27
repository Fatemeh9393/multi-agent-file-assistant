"""Repeatable local regression benchmark; this is not a live LLM accuracy evaluation."""
import argparse
import csv
import json
from pathlib import Path
import statistics
from multi_agent_assistant import MultiAgentFileAssistant, configure_logging
from workspace import Workspace

def evaluate(workspace="demo_documents",cases_path="evaluation/cases.json",output="outputs"):
    cases=json.loads(Path(cases_path).read_text())
    assistant=MultiAgentFileAssistant(Workspace(workspace))
    rows=[]
    for c in cases:
        result=assistant.ask(c["query"],limit=3)
        expected=c["expected_source"]
        top_one=bool(result.sources and result.sources[0]==expected) if expected else None
        retrieve=expected in result.sources if expected else None
        # Check expected terms within the evidence block of the expected source,
        # not across other documents.
        block=""
        if expected:
            block=next((part for part in result.answer.split("\n\n") if part.startswith(f"[{expected}]\n")),"")
        term_ok=all(t.casefold() in block.casefold() for t in c["expected_terms"]) if expected else None
        abstain=result.status=="no_match" and not result.sources if not expected else None
        passed=bool(retrieve and term_ok) if expected else bool(abstain)
        rows.append({"id":c["id"],"query":c["query"],"expected_source":expected,
                     "expected_terms":c["expected_terms"],"actual_sources":result.sources,
                     "top1_correct":top_one,"in_top3":retrieve,"evidence_terms_correct":term_ok,
                     "abstained":abstain,"passed":passed,"status":result.status,
                     "elapsed_ms":result.elapsed_ms,"answer":result.answer})
    positive=[r for r in rows if r["expected_source"]]
    negative=[r for r in rows if not r["expected_source"]]
    metrics={"mode":"local deterministic lexical search + extractive evidence",
             "cases":len(rows),"answerable_cases":len(positive),"unanswerable_cases":len(negative),
             "top1_hits":sum(r["top1_correct"] for r in positive),
             "top3_hits":sum(r["in_top3"] for r in positive),
             "evidence_term_hits":sum(r["evidence_terms_correct"] for r in positive),
             "correct_abstentions":sum(r["abstained"] for r in negative),
             "passed":sum(r["passed"] for r in rows),
             "top1_accuracy":sum(r["top1_correct"] for r in positive)/len(positive),
             "top3_recall":sum(r["in_top3"] for r in positive)/len(positive),
             "pass_rate":sum(r["passed"] for r in rows)/len(rows),
             "median_local_latency_ms":round(statistics.median(r["elapsed_ms"] for r in rows),3)}
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    (out/"evaluation_summary.json").write_text(json.dumps(metrics,indent=2)+"\n")
    (out/"evaluation_results.json").write_text(json.dumps(rows,indent=2)+"\n")
    with (out/"evaluation_results.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader()
        for row in rows:writer.writerow({k:json.dumps(v) if isinstance(v,list) else v for k,v in row.items()})
    return metrics

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace",default="demo_documents");p.add_argument("--cases",default="evaluation/cases.json");p.add_argument("--output",default="outputs")
    a=p.parse_args(); configure_logging()
    print(json.dumps(evaluate(a.workspace,a.cases,a.output),indent=2))
