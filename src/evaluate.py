"""Tahap 8: evaluasi aktual RAG dan baseline Gemini tanpa retrieval."""
import argparse
import csv
import hashlib
import json
import os
import re
import time
from collections import Counter
from pathlib import Path
from src.config import (TEST_DATASET_PATH, EVALUATION_RESULTS_PATH, EVALUATION_DIR,
                        COMPLAINT_CATEGORIES, GEMINI_MODEL, EMBEDDING_MODEL)

LABELS = [*COMPLAINT_CATEGORIES, "OOD", "CLARIFY"]
BASELINE_PATH = EVALUATION_DIR / "baseline_results.csv"
RAG_CHECKPOINT = EVALUATION_DIR / "rag_checkpoint.csv"
FIELDS = [
    "test_id", "scenario_type", "query", "expected_category", "predicted_category",
    "correct_category", "expected_behavior", "intent", "expected_response",
    "actual_response", "explanation", "information_needed", "expected_source",
    "source_ids", "retrieved_ids", "retrieval_hit", "citation_valid",
    "expected_template_cited", "response_behavior_pass", "token_f1",
    "response_time", "error_type", "error_code", "mode", "model", "dataset_sha256",
]

def dataset_rows():
    with TEST_DATASET_PATH.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    required = {"test_id","scenario_type","query","expected_category","expected_response","expected_source","expected_behavior"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("Dataset pengujian tidak valid.")
    if len(set(r["test_id"] for r in rows)) != len(rows):
        raise ValueError("ID pengujian duplikat.")
    if any(r["expected_category"] not in LABELS or not r["query"].strip() for r in rows):
        raise ValueError("Label atau query pengujian tidak valid.")
    return rows

def tokenize(s):
    return Counter(re.findall(r"\w+", str(s).lower(), flags=re.UNICODE))

def token_f1(actual, expected):
    a,b = tokenize(actual),tokenize(expected)
    if not a or not b:
        return 0.0
    return round(2*sum((a & b).values())/(sum(a.values())+sum(b.values())), 4)

def atomic_csv(path, fields, rows):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    for i in range(5):
        try:
            os.replace(tmp,path)
            return
        except PermissionError:
            if i == 4: raise
            time.sleep(.3)

def record(case, answer, mode, elapsed, digest, exc=None):
    row = {k:"" for k in FIELDS}
    for k in ("test_id","scenario_type","query","expected_category","expected_behavior","expected_response","expected_source"):
        row[k] = case[k]
    row.update(mode=mode, model=GEMINI_MODEL, dataset_sha256=digest,
               response_time=round(elapsed,3))
    expected = case["expected_category"]
    if exc is not None:
        row.update(predicted_category="ERROR", correct_category=0,
                   error_type=type(exc).__name__, error_code=str(getattr(exc,"code","") or ""),
                   response_behavior_pass=0 if mode=="rag" else "")
        return row
    pred = answer.get("category")
    if pred not in LABELS:
        raise ValueError("Kategori keluaran tidak valid.")
    row.update(predicted_category=pred, correct_category=int(pred==expected),intent=answer.get("intent",""))
    draft = str(answer.get("first_response") or "").strip()
    message = str(answer.get("message") or "").strip()
    actual = draft or message
    row["actual_response"] = actual
    if mode == "baseline":
        return row
    row["response_time"] = answer.get("response_time",round(elapsed,3))
    row["explanation"] = answer.get("explanation","")
    row["information_needed"] = " | ".join(answer.get("information_needed",[]))
    refs = set(answer.get("source_ids",[]))
    retrieved = set(answer.get("retrieved_ids",[]))
    allowed = set(filter(None,case["expected_source"].split("|")))
    row["source_ids"] = "|".join(answer.get("source_ids",[]))
    row["retrieved_ids"] = "|".join(answer.get("retrieved_ids",[]))
    row["token_f1"] = token_f1(actual,case["expected_response"])
    if expected in COMPLAINT_CATEGORIES:
        row["retrieval_hit"] = int(bool(allowed & retrieved))
        row["citation_valid"] = int(bool(refs) and refs <= retrieved)
        row["expected_template_cited"] = int(any(x.startswith("RESP-") for x in refs & allowed))
        row["response_behavior_pass"] = int(pred==expected and answer.get("intent")=="response" and bool(draft)
            and bool(refs) and refs <= retrieved and refs <= allowed and row["expected_template_cited"]==1)
    else:
        row["response_behavior_pass"] = int(pred==expected and bool(message) and not draft and not refs)
    return row

def read_checkpoint(path,digest,cases,mode):
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    valid_ids={c["test_id"] for c in cases}
    if any(r.get("dataset_sha256")!=digest or r.get("model")!=GEMINI_MODEL or
           r.get("mode")!=mode or r.get("test_id") not in valid_ids for r in rows):
        raise RuntimeError(f"Checkpoint berbeda dengan konfigurasi saat ini: {path.name}")
    if len({r["test_id"] for r in rows})!=len(rows):
        raise RuntimeError("Checkpoint berisi ID duplikat.")
    return {r["test_id"]:r for r in rows}

def evaluate(mode, cases, digest, retry_errors=False, pause=.5):
    if mode=="rag":
        from src.rag_pipeline import ask
        run=ask
        path=RAG_CHECKPOINT
    else:
        from src.llm import generate_json
        from src.prompts import CATEGORY_PROMPT
        # Identical model and classification instructions; remove evidence only.
        def run(query):
            return generate_json(CATEGORY_PROMPT,{"query":query,"evidence":[]})
        path=BASELINE_PATH
    saved=read_checkpoint(path,digest,cases,mode)
    for case in cases:
        ident=case["test_id"]
        if ident in saved and not (retry_errors and saved[ident]["predicted_category"]=="ERROR"):
            continue
        start=time.perf_counter()
        exc=None
        try:
            result=run(case["query"])
            row=record(case,result,mode,time.perf_counter()-start,digest)
        except Exception as err:
            exc=err
            row=record(case,{},mode,time.perf_counter()-start,digest,err)
        saved[ident]=row
        atomic_csv(path,FIELDS,[saved[c["test_id"]] for c in cases if c["test_id"] in saved])
        print(f"{mode.upper()} {len(saved):02d}/{len(cases)} {ident} expected={case['expected_category']} predicted={row['predicted_category']} {row['response_time']}s"+(f" ERROR {row['error_type']} {row['error_code']}" if exc else ""),flush=True)
        # Do not hammer API if authorization, quota, network, or model availability fails.
        if exc and (str(getattr(exc,"code","")) in {"400","401","403","404","429","500","503"} or
                    isinstance(exc,(ConnectionError,TimeoutError))):
            if str(getattr(exc,"code",""))=="429":
                # Report only an allowlisted quota hint, never raw API errors.
                detail=str(exc).lower()
                daily=any(x in detail for x in ("per day","perday","per_day","requestsperday","rpd"))
                minute=any(x in detail for x in ("per minute","perminute","per_minute","requestsperminute","rpm"))
                print("QUOTA_SCOPE:", "daily" if daily else "minute" if minute else "unknown", flush=True)
            print("Evaluasi dijeda karena kendala layanan. Gunakan --retry-errors setelah kendala diatasi.",flush=True)
            return False
        time.sleep(pause)
    return True

def metric_rate(rows,key,denominator=None):
    eligible=[r for r in rows if r.get(key,"")!=""]
    d=len(eligible) if denominator is None else denominator
    return round(sum(float(r[key]) for r in eligible)/d,4) if d else None

def summarize(path,mode,cases,digest):
    from sklearn.metrics import precision_recall_fscore_support, confusion_matrix
    saved=read_checkpoint(path,digest,cases,mode)
    rows=[saved[c["test_id"]] for c in cases if c["test_id"] in saved]
    if not rows: return None
    expected=[r["expected_category"] for r in rows]
    predicted=[r["predicted_category"] for r in rows]
    passed=[r for r in rows if r["predicted_category"]!="ERROR"]
    p,r,f,s=precision_recall_fscore_support(expected,predicted,labels=LABELS,zero_division=0)
    per=[dict(category=c,precision=round(float(a),4),recall=round(float(b),4),f1=round(float(x),4),support=int(n))
         for c,a,b,x,n in zip(LABELS,p,r,f,s)]
    cm_labels=LABELS+(["ERROR"] if "ERROR" in predicted else [])
    cm=confusion_matrix(expected,predicted,labels=cm_labels)
    atomic_csv(EVALUATION_DIR/f"{mode}_classification_report.csv",["category","precision","recall","f1","support"],per)
    atomic_csv(EVALUATION_DIR/f"{mode}_confusion_matrix.csv",["expected",*cm_labels],
               [{"expected":label,**{c:int(n) for c,n in zip(cm_labels,row)}} for label,row in zip(cm_labels,cm)])
    durations=[float(x["response_time"]) for x in passed]
    in_domain=[x for x in rows if x["expected_category"] in COMPLAINT_CATEGORIES]
    stats=dict(mode=mode,total_cases=len(cases),attempted=len(rows),successful=len(passed),
               errors=len(rows)-len(passed),coverage=round(len(rows)/len(cases),4),
               accuracy=metric_rate(rows,"correct_category"),
               macro_precision=round(float(p.mean()),4),macro_recall=round(float(r.mean()),4),
               macro_f1=round(float(f.mean()),4),response_time_mean_s=round(sum(durations)/len(durations),3) if durations else None,
               response_time_min_s=min(durations) if durations else None,response_time_max_s=max(durations) if durations else None,
               per_category=per,complete=len(rows)==len(cases))
    if mode=="rag":
        stats.update(retrieval_hit_rate=metric_rate(in_domain,"retrieval_hit",len(in_domain)),
                     citation_valid_rate=metric_rate(in_domain,"citation_valid",len(in_domain)),
                     expected_template_citation_rate=metric_rate(in_domain,"expected_template_cited",len(in_domain)),
                     behavior_pass_rate=metric_rate(rows,"response_behavior_pass"),
                     token_f1_mean=metric_rate(rows,"token_f1",len(rows)),
                     in_domain_cases=len(in_domain),
                     clarification_accuracy=metric_rate([x for x in rows if x["expected_category"]=="CLARIFY"],"correct_category"),
                     ood_accuracy=metric_rate([x for x in rows if x["expected_category"]=="OOD"],"correct_category"))
    return stats

def report(cases,digest):
    results={m:s for m,path in (("rag",RAG_CHECKPOINT),("baseline",BASELINE_PATH))
             if (s:=summarize(path,m,cases,digest)) is not None}
    # The existing UI reads only a complete evaluation, not a partial API outage.
    if results.get("rag",{}).get("complete"):
        saved=read_checkpoint(RAG_CHECKPOINT,digest,cases,"rag")
        atomic_csv(EVALUATION_RESULTS_PATH,FIELDS,[saved[c["test_id"]] for c in cases])
    payload={"dataset_sha256":digest,"model":GEMINI_MODEL,"embedding":EMBEDDING_MODEL,
             "metrics":results,"notes":[
        "Accuracy end-to-end menghitung ERROR sebagai salah; coverage adalah proporsi skenario yang telah dicoba. Hasil parsial bukan nilai akhir.",
        "Macro dihitung pada lima label; hasil parsial belum dapat dibandingkan secara final.",
        "Baseline hanya klasifikasi: prompt dan model identik, evidence kosong; tidak mengukur kualitas draf.",
        "Waktu RAG mencakup retrieval dan generasi; baseline hanya klasifikasi. Rata-rata hanya keluaran sukses; cold start dapat memengaruhi.",
        "Hit retrieval = minimal 1 ID yang diharapkan ditemukan; bukan recall seluruh dokumen.",
        "Validitas sitasi = sitasi terdapat dalam retrieval, bukan validasi fakta oleh manusia.",
        "Behavior pass adalah pemeriksaan struktur/label/sumber, bukan penilaian semantik atau validasi CS.",
        "Token F1 adalah kemiripan leksikal dengan satu respons acuan; parafrasa sah dapat memperoleh skor rendah.",
        "Dataset sintetis kecil dan seimbang; evaluasi eksploratif, tidak membuktikan kesiapan operasional."]}
    path=EVALUATION_DIR/"evaluation_summary.json"
    tmp=path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    os.replace(tmp,path)
    print(json.dumps(results,ensure_ascii=False,indent=2),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=["rag","baseline","both","summary"],default="both")
    parser.add_argument("--retry-errors",action="store_true")
    parser.add_argument("--pause",type=float,default=.5)
    args=parser.parse_args()
    cases=dataset_rows()
    digest=hashlib.sha256(TEST_DATASET_PATH.read_bytes()).hexdigest()
    EVALUATION_DIR.mkdir(exist_ok=True,parents=True)
    print(f"TAHAP 8: {len(cases)} skenario; model={GEMINI_MODEL}; mode={args.mode}",flush=True)
    try:
        if args.mode in ("rag","both"):
            if not evaluate("rag",cases,digest,args.retry_errors,args.pause):
                return
        if args.mode in ("baseline","both"):
            evaluate("baseline",cases,digest,args.retry_errors,args.pause)
    finally:
        report(cases,digest)

if __name__=="__main__":
    main()
