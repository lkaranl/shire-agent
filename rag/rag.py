#!/usr/bin/env python3
"""Motor RAG local hibrido (SQLite FTS5 BM25 + TF-IDF cosseno com trigramas) para o shire-agent."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = Path(__file__).resolve().parent / "index.db"

ALLOWED_EXTS = {
    ".md", ".yml", ".yaml", ".py", ".sh", ".conf", ".json",
    ".xml", ".service", ".timer", ".html", ".txt", ".example",
    ".link", ".network", ".rules",
}
ALLOWED_BASENAMES = {"fstab", "CLAUDE.md", "AGENTS.md", "README.md"}

IGNORED_DIRS = {
    ".git", "backups", "__pycache__", ".venv", "venv",
    "node_modules", "scratch", "rag_tmp",
}
IGNORED_FILES = {".env", ".DS_Store", "index.db"}

TOKEN_RE = re.compile(r"[a-z0-9_]+")
HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$")


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def tokenize_terms(text: str) -> list[str]:
    norm = strip_accents(text.lower())
    words = TOKEN_RE.findall(norm)
    terms: list[str] = []
    for w in words:
        terms.append(f"w:{w}")
        if len(w) >= 4:
            for i in range(len(w) - 2):
                terms.append(f"g:{w[i:i+3]}")
    return terms


def is_safe_repo_file(path: Path) -> bool:
    rel = path.relative_to(REPO_ROOT)
    for part in rel.parts[:-1]:
        if part in IGNORED_DIRS:
            return False
    name = path.name
    if name in IGNORED_FILES or name.startswith(".env"):
        if name != ".env.example":
            return False
    if path.suffix.lower() in {".db", ".sqlite", ".gz", ".tar", ".png", ".ico", ".svg"}:
        return False
    if name in ALLOWED_BASENAMES or path.suffix.lower() in ALLOWED_EXTS:
        return True
    return False


def iter_repo_files() -> list[Path]:
    files: list[Path] = []
    for root, dirs, filenames in os.walk(REPO_ROOT):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS)
        for fname in sorted(filenames):
            p = Path(root) / fname
            if is_safe_repo_file(p):
                files.append(p)
    return files


def chunk_markdown(rel_path: str, text: str, max_chars: int = 1200, overlap: int = 200) -> list[dict]:
    lines = text.splitlines()
    sections: list[tuple[str, int, int, list[str]]] = []
    cur_title = rel_path
    cur_start = 1
    cur_lines: list[str] = []

    for idx, line in enumerate(lines, start=1):
        m = HEADING_RE.match(line)
        if m and cur_lines:
            sections.append((cur_title, cur_start, idx - 1, cur_lines))
            cur_title = m.group(2).strip()
            cur_start = idx
            cur_lines = [line]
        else:
            if m and not cur_lines:
                cur_title = m.group(2).strip()
                cur_start = idx
            cur_lines.append(line)

    if cur_lines:
        sections.append((cur_title, cur_start, len(lines), cur_lines))

    chunks: list[dict] = []
    for title, s_line, e_line, sec_lines in sections:
        joined = "\n".join(sec_lines).strip()
        if not joined:
            continue
        if len(joined) <= max_chars:
            chunks.append({
                "path": rel_path,
                "title": title,
                "start_line": s_line,
                "end_line": e_line,
                "content": joined,
            })
        else:
            chunks.extend(chunk_lines(rel_path, title, sec_lines, s_line, max_chars, overlap))
    return chunks


def chunk_lines(
    rel_path: str,
    title: str,
    lines: list[str],
    base_line: int = 1,
    max_chars: int = 1000,
    overlap: int = 180,
) -> list[dict]:
    chunks: list[dict] = []
    n = len(lines)
    i = 0
    while i < n:
        buf: list[str] = []
        chars = 0
        j = i
        while j < n and (chars + len(lines[j]) + 1 <= max_chars or not buf):
            buf.append(lines[j])
            chars += len(lines[j]) + 1
            j += 1
        content = "\n".join(buf).strip()
        if content:
            chunks.append({
                "path": rel_path,
                "title": title,
                "start_line": base_line + i,
                "end_line": base_line + j - 1,
                "content": content,
            })
        if j >= n:
            break
        back_chars = 0
        next_i = j
        while next_i > i + 1 and back_chars < overlap:
            next_i -= 1
            back_chars += len(lines[next_i]) + 1
        i = next_i
    return chunks


def build_chunks(files: list[Path]) -> list[dict]:
    all_chunks: list[dict] = []
    for path in files:
        rel_path = str(path.relative_to(REPO_ROOT))
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not text.strip():
            continue
        if path.suffix.lower() == ".md":
            all_chunks.extend(chunk_markdown(rel_path, text))
        else:
            all_chunks.extend(chunk_lines(rel_path, rel_path, text.splitlines()))
    return all_chunks


def compute_tfidf_vectors(chunks: list[dict]) -> tuple[dict[str, float], list[dict[str, float]]]:
    n_docs = len(chunks)
    df: Counter[str] = Counter()
    tfs: list[Counter[str]] = []

    for ch in chunks:
        enriched = f"{ch['path']} {ch['title']}\n{ch['content']}"
        tokens = tokenize_terms(enriched)
        tf = Counter(tokens)
        tfs.append(tf)
        for term in tf:
            df[term] += 1

    idf = {
        term: math.log((1.0 + n_docs) / (1.0 + freq)) + 1.0
        for term, freq in df.items()
    }

    vectors: list[dict[str, float]] = []
    for tf in tfs:
        vec: dict[str, float] = {}
        norm_sq = 0.0
        for term, count in tf.items():
            weight = (1.0 + math.log(count)) * idf[term]
            vec[term] = weight
            norm_sq += weight * weight
        norm = math.sqrt(norm_sq) or 1.0
        for term in vec:
            vec[term] /= norm
        vectors.append(vec)

    return idf, vectors


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS chunks;
        DROP TABLE IF EXISTS chunks_fts;
        DROP TABLE IF EXISTS meta;

        CREATE TABLE chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL,
            title TEXT NOT NULL,
            start_line INTEGER NOT NULL,
            end_line INTEGER NOT NULL,
            content TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            vector_json TEXT NOT NULL
        );

        CREATE VIRTUAL TABLE chunks_fts USING fts5(
            path,
            title,
            content,
            tokenize='unicode61 remove_diacritics 2'
        );

        CREATE TABLE meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )


def index_repo(db_path: Path = DEFAULT_DB) -> dict:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    files = iter_repo_files()
    chunks = build_chunks(files)
    idf, vectors = compute_tfidf_vectors(chunks)

    conn = sqlite3.connect(db_path)
    try:
        init_schema(conn)
        for ch, vec in zip(chunks, vectors):
            digest = hashlib.sha256(ch["content"].encode("utf-8")).hexdigest()[:16]
            cur = conn.execute(
                """
                INSERT INTO chunks (path, title, start_line, end_line, content, sha256, vector_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ch["path"],
                    ch["title"],
                    ch["start_line"],
                    ch["end_line"],
                    ch["content"],
                    digest,
                    json.dumps(vec, separators=(",", ":")),
                ),
            )
            row_id = cur.lastrowid
            conn.execute(
                "INSERT INTO chunks_fts (rowid, path, title, content) VALUES (?, ?, ?, ?)",
                (row_id, ch["path"], ch["title"], ch["content"]),
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute("INSERT INTO meta (key, value) VALUES (?, ?)", ("indexed_at", now_iso))
        conn.execute("INSERT INTO meta (key, value) VALUES (?, ?)", ("doc_count", str(len(files))))
        conn.execute("INSERT INTO meta (key, value) VALUES (?, ?)", ("chunk_count", str(len(chunks))))
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?)",
            ("idf_json", json.dumps(idf, separators=(",", ":"))),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "db_path": str(db_path),
        "doc_count": len(files),
        "chunk_count": len(chunks),
        "indexed_at": now_iso,
    }


def cosine_sim(q_vec: dict[str, float], d_vec: dict[str, float]) -> float:
    if not q_vec or not d_vec:
        return 0.0
    if len(q_vec) > len(d_vec):
        q_vec, d_vec = d_vec, q_vec
    return sum(val * d_vec[k] for k, val in q_vec.items() if k in d_vec)


def build_query_vector(query: str, idf: dict[str, float]) -> dict[str, float]:
    tf = Counter(tokenize_terms(query))
    vec: dict[str, float] = {}
    norm_sq = 0.0
    for term, count in tf.items():
        if term not in idf:
            continue
        weight = (1.0 + math.log(count)) * idf[term]
        vec[term] = weight
        norm_sq += weight * weight
    norm = math.sqrt(norm_sq) or 1.0
    for term in vec:
        vec[term] /= norm
    return vec


def build_fts_query(query: str) -> str:
    words = TOKEN_RE.findall(strip_accents(query.lower()))
    clean = [w for w in words if len(w) >= 2]
    if not clean:
        return ""
    return " OR ".join(f'"{w}"*' if len(w) >= 4 else f'"{w}"' for w in clean)


def search_rag(query: str, top_k: int = 5, db_path: Path = DEFAULT_DB) -> list[dict]:
    if not db_path.exists():
        index_repo(db_path)

    conn = sqlite3.connect(db_path)
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        idf = json.loads(meta.get("idf_json", "{}"))
        q_vec = build_query_vector(query, idf)

        fts_ranks: dict[int, int] = {}
        fts_query = build_fts_query(query)
        if fts_query:
            rows = conn.execute(
                """
                SELECT rowid, bm25(chunks_fts, 2.0, 1.5, 1.0) AS score
                FROM chunks_fts
                WHERE chunks_fts MATCH ?
                ORDER BY score
                LIMIT 30
                """,
                (fts_query,),
            ).fetchall()
            for rank, (rowid, _) in enumerate(rows, start=1):
                fts_ranks[rowid] = rank

        all_rows = conn.execute(
            "SELECT id, path, title, start_line, end_line, content, vector_json FROM chunks"
        ).fetchall()

        vec_scored: list[tuple[int, float]] = []
        chunk_map: dict[int, tuple] = {}
        for row in all_rows:
            cid = row[0]
            chunk_map[cid] = row
            d_vec = json.loads(row[6])
            sim = cosine_sim(q_vec, d_vec)
            if sim > 0.0:
                vec_scored.append((cid, sim))

        vec_scored.sort(key=lambda x: x[1], reverse=True)
        vec_ranks = {cid: rank for rank, (cid, _) in enumerate(vec_scored[:30], start=1)}
        vec_sims = dict(vec_scored)

        candidates = set(fts_ranks) | set(vec_ranks)
        rrf_k = 60.0
        scored: list[tuple[int, float]] = []
        for cid in candidates:
            score = 0.0
            if cid in fts_ranks:
                score += 1.0 / (rrf_k + fts_ranks[cid])
            if cid in vec_ranks:
                score += 1.0 / (rrf_k + vec_ranks[cid])
            score += 0.35 * vec_sims.get(cid, 0.0)
            scored.append((cid, score))

        scored.sort(key=lambda x: x[1], reverse=True)

        results: list[dict] = []
        for cid, score in scored[:top_k]:
            _, path, title, start_line, end_line, content, _ = chunk_map[cid]
            results.append({
                "path": path,
                "title": title,
                "start_line": start_line,
                "end_line": end_line,
                "score": round(score, 4),
                "content": content,
            })
        return results
    finally:
        conn.close()


def get_stats(db_path: Path = DEFAULT_DB) -> dict:
    if not db_path.exists():
        return {"exists": False, "db_path": str(db_path)}
    conn = sqlite3.connect(db_path)
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
        return {
            "exists": True,
            "db_path": str(db_path),
            "size_bytes": db_path.stat().st_size,
            "doc_count": int(meta.get("doc_count", 0)),
            "chunk_count": int(meta.get("chunk_count", 0)),
            "indexed_at": meta.get("indexed_at"),
        }
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="RAG local do shire-agent")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Caminho do banco SQLite")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("index", help="Indexa ou reindexa os arquivos do repositorio")
    sub.add_parser("stats", help="Exibe estatisticas do indice")

    q_parser = sub.add_parser("query", help="Consulta a base indexada")
    q_parser.add_argument("text", help="Pergunta ou termos de busca")
    q_parser.add_argument("-k", "--top-k", type=int, default=5, help="Quantidade de trechos")
    q_parser.add_argument("--json", action="store_true", help="Saida em JSON")

    args = parser.parse_args()

    if args.cmd == "index":
        info = index_repo(args.db)
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "stats":
        print(json.dumps(get_stats(args.db), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "query":
        results = search_rag(args.text, top_k=args.top_k, db_path=args.db)
        if args.json:
            print(json.dumps(results, indent=2, ensure_ascii=False))
            return 0
        if not results:
            print("Nenhum resultado encontrado.")
            return 0
        for idx, r in enumerate(results, start=1):
            print(f"[{idx}] {r['path']}:{r['start_line']}-{r['end_line']} (score={r['score']}) | {r['title']}")
            print(r["content"])
            print("-" * 60)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
