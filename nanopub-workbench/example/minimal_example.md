# 最小调用示例（示意输出，非真实案例结果）

## 输入 case.json

```json
{
  "case_id": "demo-np",
  "title": "Graph neural networks for catalysis",
  "authors": ["Smith, J.", "Lee, A."],
  "year": "2023",
  "doi": "10.1234/catalysis",
  "text": "Graph neural networks may improve accuracy by 12% [3]. The method outperforms the baseline, but the effect is limited to small samples.",
  "output_contract": {"schema": "np1"}
}
```

## 调用

```bash
python scripts/nanopub_workbench.py --case case.json \
  --out result.json --turtle-out nanopubs.ttl
```

## 示意输出（result.json 节选）

```json
{
  "case_id": "demo-np",
  "status": "ok",
  "schema": "np1",
  "result": {
    "source": {"paper_title": "Graph neural networks for catalysis",
               "year": "2023", "doi": "10.1234/catalysis",
               "source_uri": "doi:10.1234/catalysis"},
    "assertions": [
      {
        "assertion_uri": "urn:nanopub:assertion:a1b2c3d4e5",
        "text": "Graph neural networks may improve accuracy by 12% [3].",
        "subject": "Graph", "relation": "MEASURES",
        "qualifiers": ["may"],
        "numeric_values": ["12%"],
        "citation_markers": ["[3]"],
        "evidence": {"type": "direct_span",
                     "text": "Graph neural networks may improve accuracy by 12% [3].",
                     "location": {"sentence_index": 0, "clause_index": 0, "char_start": 0},
                     "evidence_status": "locatable"},
        "nanopub_uri": "doi:10.1234/catalysis-np-a1b2c3d4e5"
      },
      {
        "text": "The method outperforms the baseline",
        "relation": "OUTPERFORMS", "qualifiers": []
      },
      {
        "text": "the effect is limited to small samples",
        "relation": "REPORTS", "relation_basis": "default_conservative"
      }
    ],
    "statistics": {"assertion_count": 3, "with_qualifiers": 1, "errors": 0}
  },
  "note": "NANOPUBLICATION SKELETON. Subject/relation need Agent verification."
}
```

注意：复合句被拆成 3 条独立断言；`may` 限定词与 `12%` 完整保留；第二条关系由 `outperforms` 线索判为 OUTPERFORMS；无线索的第三条保守标 REPORTS 并待复核。

## 示意 Turtle（nanopubs.ttl 节选）

```turtle
@prefix np: <http://www.nanopub.org/nschema#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix ex: <http://example.org/nanopub/> .

<doi:10.1234/catalysis-np-a1b2c3d4e5> a np:Nanopublication ;
  np:hasAssertion <doi:10.1234/catalysis-np-a1b2c3d4e5#assertion> ;
  np:hasProvenance <doi:10.1234/catalysis-np-a1b2c3d4e5#provenance> ;
  np:hasPublicationInfo <doi:10.1234/catalysis-np-a1b2c3d4e5#pubinfo> .
```

> 以上输出均为示意，真实结果由平台固定案例运行产生。
