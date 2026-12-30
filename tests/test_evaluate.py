"""Tests of evaluation logic only: no Gemini calls, no dataset modification."""
from src.evaluate import record, token_f1, dataset_rows

CASE = dict(test_id="T-X",scenario_type="in_domain",query="Barang retak.",
            expected_category="C03",expected_response="Mohon maaf barang rusak.",
            expected_source="DEF-003|GUIDE-003|RESP-011|RESP-012",expected_behavior="Draf respons.")

def test_valid_rag():
    r=record(CASE,dict(category="C03",intent="response",first_response="Mohon maaf barang rusak.",
                       source_ids=["RESP-011"],retrieved_ids=["DEF-003","RESP-011"],
                       response_time=1.2),"rag",2,"digest")
    assert r["correct_category"]==r["retrieval_hit"]==r["citation_valid"]==1
    assert r["expected_template_cited"]==r["response_behavior_pass"]==1
    assert r["token_f1"]==1 and r["response_time"]==1.2

def test_wrong_template_and_unverified_reference():
    r=record(CASE,dict(category="C03",intent="response",first_response="Mohon maaf.",
                       source_ids=["RESP-001"],retrieved_ids=["DEF-003"]),
             "rag",1,"digest")
    assert r["correct_category"]==1 and r["retrieval_hit"]==1
    assert r["citation_valid"]==r["expected_template_cited"]==r["response_behavior_pass"]==0

def test_ood_and_clarify():
    for label in ["OOD","CLARIFY"]:
        case={**CASE,"expected_category":label,"expected_source":""}
        r=record(case,dict(category=label,message="Mohon jelaskan.",intent="response"),"rag",1,"digest")
        assert r["response_behavior_pass"]==1 and r["citation_valid"]==""
        r=record(case,dict(category=label,first_response="Draf tidak sesuai",message="Mohon jelaskan."),"rag",1,"digest")
        assert r["response_behavior_pass"]==0

def test_error_and_baseline():
    r=record(CASE,{},"rag",1,"digest",RuntimeError("do not log confidential errors"))
    assert r["predicted_category"]=="ERROR" and r["correct_category"]==0
    assert "confidential" not in repr(r)
    r=record(CASE,dict(category="C03",intent="response",message="Kasus rusak"),"baseline",2,"digest")
    assert r["correct_category"]==1 and r["expected_template_cited"]==""
    assert r["response_behavior_pass"]==""

def test_token_f1_and_dataset():
    assert token_f1("a b","A B")==1
    assert token_f1("a","b")==0
    assert token_f1("a b","a")==.6667
    rows=dataset_rows()
    assert len(rows)==25
    for label in ["C01","C02","C03","OOD","CLARIFY"]:
        assert sum(r["expected_category"]==label for r in rows)==5
