#!/usr/bin/env python3
"""Testes automatizados para o RAG local do shire-agent."""

import tempfile
import unittest
from pathlib import Path

from rag import get_stats, index_repo, search_rag


class TestShireRag(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_index.db"
        self.info = index_repo(self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_index_stats_and_security(self) -> None:
        stats = get_stats(self.db_path)
        self.assertTrue(stats["exists"])
        self.assertGreater(stats["doc_count"], 15)
        self.assertGreater(stats["chunk_count"], 30)

        # Garante que segredos (.env) ou backups nao foram indexados
        env_file = Path(__file__).resolve().parent.parent / ".env"
        secret_probe = "server 192.168"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                if line.startswith("pass="):
                    secret_probe = f"pass {line.split('=', 1)[1].strip()}"
                    break
        res_env = search_rag(secret_probe, top_k=10, db_path=self.db_path)
        paths = [r["path"] for r in res_env]
        self.assertNotIn(".env", paths)
        for p in paths:
            self.assertFalse(p.startswith("backups/"))

    def test_query_jellyfin_transcode(self) -> None:
        results = search_rag("transcodificacao hardware vaapi renderD128 jellyfin", top_k=3, db_path=self.db_path)
        self.assertTrue(results)
        joined_paths = " ".join(r["path"] for r in results)
        self.assertTrue(
            "jellyfin" in joined_paths or "architecture.md" in joined_paths,
            f"Esperava docs/architecture ou stacks/jellyfin, obteve: {joined_paths}",
        )

    def test_query_organizar_series(self) -> None:
        results = search_rag("organizador automatico series 60 segundos lsof", top_k=3, db_path=self.db_path)
        self.assertTrue(results)
        joined_paths = " ".join(r["path"] for r in results)
        self.assertTrue(
            "organizar-series" in joined_paths or "architecture.md" in joined_paths or "runbooks.md" in joined_paths,
            f"Resultados inesperados: {joined_paths}",
        )

    def test_query_qbittorrent_categories(self) -> None:
        results = search_rag("qbittorrent categorias Anime Filme Serie Outros", top_k=3, db_path=self.db_path)
        self.assertTrue(results)
        top_text = " ".join(r["content"] for r in results)
        self.assertIn("/midia/Filmes", top_text)

    def test_query_samba_macos(self) -> None:
        results = search_rag("samba macos finder Midia smb.conf", top_k=3, db_path=self.db_path)
        self.assertTrue(results)
        joined_paths = " ".join(r["path"] for r in results)
        self.assertTrue("smb.conf" in joined_paths or "runbooks.md" in joined_paths)


if __name__ == "__main__":
    unittest.main()
