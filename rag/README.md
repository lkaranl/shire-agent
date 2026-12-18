# RAG Local (`shire-agent`)

Motor de busca híbrida sem dependências externas (Python stdlib + SQLite FTS5).

## Como funciona
1. **Indexação segura:** Percorre `AGENTS.md`, `.agents/`, `docs/`, `stacks/`, `system/` e `scripts/`, ignorando automaticamente `.env`, `backups/`, bancos `.db`/`.sqlite` e arquivos binários.
2. **Chunking semântico:**
   - Markdown: segmentado por títulos (`#`..`####`) com fallback por janela deslizante e sobreposição.
   - YAML/Python/Conf/Systemd/XML: segmentado em blocos preservando número exato das linhas.
3. **Recuperação híbrida (RRF):**
   - **Léxica:** SQLite FTS5 com `unicode61 remove_diacritics 2` e ranking BM25.
   - **Vetorial local:** TF-IDF normalizado com unigramas de palavras e trigramas de caracteres (tolerante a variações morfológicas e acentuação em pt-BR).
   - **Fusão:** Reciprocal Rank Fusion (RRF) combinada com similaridade de cosseno.
