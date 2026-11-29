from __future__ import annotations

import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest.mock import patch

from trie.normalizacao import PalavraInvalidaError
from trie.persistencia import carregar_dicionario, salvar_dicionario


class _TrieFake:
    """Dublê da ArvoreTrie compatível com o contrato acordado para testes isolados."""

    def __init__(self) -> None:
        self._palavras: set[str] = set()

    def inserir(self, palavra: str) -> bool:
        normalizada = unicodedata.normalize("NFC", palavra.strip()).lower()
        if not normalizada or not normalizada.isalpha():
            raise PalavraInvalidaError("Apenas letras são permitidas.")
        if normalizada in self._palavras:
            return False
        self._palavras.add(normalizada)
        return True

    def listar_todas(self) -> list[str]:
        return sorted(self._palavras)


class TestPersistencia(unittest.TestCase):
    """Testes unitários para carga segura e salvamento atômico do dicionário."""

    def test_carregar_arquivo_inexistente_inicia_vazio_com_sucesso(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            trie = _TrieFake()

            resultado = carregar_dicionario(caminho, trie)

            self.assertTrue(resultado.carregado_com_sucesso)
            self.assertTrue(resultado.arquivo_novo)
            self.assertEqual(resultado.palavras_carregadas, 0)
            self.assertIsNone(resultado.erro)
            self.assertEqual(trie.listar_todas(), [])

    def test_carregar_arquivo_valido_preserva_acentos_e_ignora_linhas_vazias(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            caminho.write_text("amor\n\nARVORE\nárvore\nAMOR\n", encoding="utf-8")
            trie = _TrieFake()

            resultado = carregar_dicionario(caminho, trie)

            self.assertTrue(resultado.carregado_com_sucesso)
            self.assertFalse(resultado.arquivo_novo)
            self.assertEqual(resultado.palavras_carregadas, 3)
            self.assertEqual(trie.listar_todas(), ["amor", "arvore", "árvore"])

    def test_carregar_arquivo_utf8_invalido_falha_leitura(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            caminho.write_bytes(b"\xff\xfe\x00invalid-utf8")
            trie = _TrieFake()

            resultado = carregar_dicionario(caminho, trie)

            self.assertFalse(resultado.carregado_com_sucesso)
            self.assertFalse(resultado.arquivo_novo)
            self.assertIsNotNone(resultado.erro)

    def test_carregar_arquivo_com_palavra_invalida_falha_leitura(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            caminho.write_text("amor\ncasa2\nverde\n", encoding="utf-8")
            trie = _TrieFake()

            resultado = carregar_dicionario(caminho, trie)

            self.assertFalse(resultado.carregado_com_sucesso)
            self.assertIn("Linha 2", resultado.erro or "")

    def test_carregar_caminho_diretorio_falha_por_oserror(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir)
            trie = _TrieFake()

            resultado = carregar_dicionario(caminho, trie)

            self.assertFalse(resultado.carregado_com_sucesso)
            self.assertIsNotNone(resultado.erro)

    def test_salvar_dicionario_grava_utf8_sem_deixar_temporarios(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            trie = _TrieFake()
            for palavra in ("árvore", "arvore", "amor"):
                trie.inserir(palavra)

            salvar_dicionario(caminho, trie)

            self.assertEqual(
                caminho.read_text(encoding="utf-8"),
                "amor\narvore\nárvore\n",
            )
            arquivos_na_pasta = [p.name for p in Path(tmpdir).iterdir()]
            self.assertEqual(arquivos_na_pasta, ["dicionario.txt"])

    def test_falha_no_replace_preserva_arquivo_original_e_remove_temporario(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            caminho.write_text("original\n", encoding="utf-8")
            trie = _TrieFake()
            trie.inserir("nova")

            with patch("trie.persistencia.os.replace", side_effect=OSError("falha simulada")):
                with self.assertRaises(OSError):
                    salvar_dicionario(caminho, trie)

            self.assertEqual(caminho.read_text(encoding="utf-8"), "original\n")
            arquivos_na_pasta = [p.name for p in Path(tmpdir).iterdir()]
            self.assertEqual(arquivos_na_pasta, ["dicionario.txt"])


if __name__ == "__main__":
    unittest.main()
