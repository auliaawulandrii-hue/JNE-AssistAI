"""Evaluasi retrieval lokal terpisah (tanpa panggilan Gemini)."""
import json
import time
from src.config import COMPLAINT_CATEGORIES, EVALUATION_DIR
from src.evaluate import dataset_rows, atomic_csv
from src.retriever import search_category_evidence, retrieve_category_context

FIELDS = ["test_id","query","expected_category","retrieval_top1_category","retrieval_top1_correct",
          "category_hit_at_5","category_precision_at_5","category_evidence_ids","expected_category_context_ids",
          "expected_template_hit","context_precision","retrieval_time_s","error_type"]

def main():
    rows=[]
    for case in dataset_rows():
        expected=case["expected_category"]
        if expected not in COMPLAINT_CATEGORIES:
            continue
        start=time.perf_counter()
        row={k:"" for k in FIELDS}
        row.update(test_id=case["test_id"],query=case["query"],expected_category=expected)
        try:
            evidence=search_category_evidence(case["query"])
            # Oracle category: tests the second retrieval component in isolation,
            # not a prediction and not the end-to-end RAG pipeline.
            context=retrieve_category_context(case["query"],expected)
            allowed=set(case["expected_source"].split("|"))
            hits=[e["category_id"]==expected for e in evidence]
            relevant=[e["id"] in allowed for e in context]
            row.update(retrieval_top1_category=evidence[0]["category_id"] if evidence else "",
                       retrieval_top1_correct=int(bool(hits) and hits[0]),
                       category_hit_at_5=int(any(hits)),
                       category_precision_at_5=round(sum(hits)/len(hits),4) if hits else 0,
                       category_evidence_ids="|".join(e["id"] for e in evidence),
                       expected_category_context_ids="|".join(e["id"] for e in context),
                       expected_template_hit=int(any(e["id"] in allowed and e["id"].startswith("RESP-") for e in context)),
                       context_precision=round(sum(relevant)/len(relevant),4) if relevant else 0)
        except Exception as exc:
            row["error_type"]=type(exc).__name__
        row["retrieval_time_s"]=round(time.perf_counter()-start,3)
        rows.append(row)
        atomic_csv(EVALUATION_DIR/"retrieval_evaluation.csv",FIELDS,rows)
        print(case["test_id"],"TOP1",row["retrieval_top1_category"],"HIT@5",row["category_hit_at_5"],"TEMPLATE",row["expected_template_hit"],row["error_type"],flush=True)
    def mean(k):
        return round(sum(float(r[k] or 0) for r in rows)/len(rows),4) if rows else None
    summary={"cases":len(rows),"errors":sum(bool(r["error_type"]) for r in rows),
             "top1_category_accuracy":mean("retrieval_top1_correct"),
             "category_hit_at_5":mean("category_hit_at_5"),
             "category_precision_at_5":mean("category_precision_at_5"),
             "oracle_category_template_hit":mean("expected_template_hit"),
             "oracle_category_context_precision":mean("context_precision"),
             "notes":"15 in-domain cases only. Oracle stage-2 category is supplied from expected label; not end-to-end classification. All templates from expected category are accepted. No Gemini calls."}
    (EVALUATION_DIR/"retrieval_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2),flush=True)

if __name__=="__main__":
    main()
