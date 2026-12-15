"""BEIR datasets: corpus, queries and graded relevance labels (qrels).

SciFact is the default: 5,183 scientific abstracts and 300 test claims, each labelled with the
abstracts that support or refute it. Small enough to embed on a laptop, hard enough that
lexical and dense retrieval disagree.
"""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from .types import Document

HF_REPO = "BeIR/{name}"  # corpus/ and queries/ as parquet
HF_QRELS_REPO = "BeIR/{name}-qrels"  # test.tsv, train.tsv


@dataclass
class Dataset:
    name: str
    corpus: dict[str, Document]
    queries: dict[str, str]
    qrels: dict[str, dict[str, int]]  # query id -> {doc id: relevance grade}


def download(name: str, data_dir: Path, split: str = "test") -> Path:
    """Fetch a BEIR dataset from its Hugging Face mirror into data_dir/name in BEIR's own layout
    (corpus.jsonl, queries.jsonl, qrels/<split>.tsv)."""
    target = data_dir / name
    qrels_path = target / "qrels" / f"{split}.tsv"
    if (target / "corpus.jsonl").exists() and qrels_path.exists():
        return target

    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download

    print(f"downloading {name} from Hugging Face")
    qrels_path.parent.mkdir(parents=True, exist_ok=True)
    for part in ("corpus", "queries"):
        src = hf_hub_download(HF_REPO.format(name=name), f"{part}/{part}-00000-of-00001.parquet",
                              repo_type="dataset")
        with open(target / f"{part}.jsonl", "w") as out:
            out.writelines(json.dumps(row) + "\n" for row in pq.read_table(src).to_pylist())
    src = hf_hub_download(HF_QRELS_REPO.format(name=name), f"{split}.tsv", repo_type="dataset")
    shutil.copy(src, qrels_path)
    return target


def load(name: str, data_dir: Path, split: str = "test") -> Dataset:
    root = download(name, data_dir, split)

    corpus: dict[str, Document] = {}
    with open(root / "corpus.jsonl") as f:
        for line in f:
            row = json.loads(line)
            corpus[str(row["_id"])] = Document(str(row["_id"]), row.get("title", ""), row["text"])

    qrels: dict[str, dict[str, int]] = {}
    with open(root / "qrels" / f"{split}.tsv") as f:
        reader = csv.reader(f, delimiter="\t")
        next(reader)  # header
        for qid, did, grade in reader:
            if int(grade) > 0:
                qrels.setdefault(qid, {})[did] = int(grade)

    queries: dict[str, str] = {}
    with open(root / "queries.jsonl") as f:
        for line in f:
            row = json.loads(line)
            if str(row["_id"]) in qrels:
                queries[str(row["_id"])] = row["text"]

    return Dataset(name, corpus, queries, qrels)
