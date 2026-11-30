from __future__ import annotations

import io
import os
import tempfile
import unicodedata
import unittest
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

import main
from trie.normalizacao import PalavraInvalidaError


@dataclass(frozen=True)
class _ResultadoBuscaFake:
    """Dublê de ResultadoBusca para testes isolados da CLI."""

    termo: str
    sugestoes: list[str]
    aprendida: bool


class _TrieFake:
    """Dublê da ArvoreTrie compatível com o contrato acordado para testes da CLI."""

    def __init__(self) -> None:
        self._palavras: set[str] = set()

    def _normalizar(self, texto: str) -> str:
        normalizada = unicodedata.normalize("NFC", texto.strip()).lower()
        if not normalizada or not normalizada.isalpha():
            raise PalavraInvalidaError("Digite apenas letras.")
        return normalizada

    def inserir(self, palavra: str) -> bool:
        normalizada = self._normalizar(palavra)
        if normalizada in self._palavras:
            return False
        self._palavras.add(normalizada)
        return True

    def excluir(self, palavra: str) -> bool:
        normalizada = self._normalizar(palavra)
        if normalizada not in self._palavras:
            return False
        self._palavras.remove(normalizada)
        return True

    def buscar_ou_aprender(self, termo: str, limite: int = 3) -> _ResultadoBuscaFake:
        normalizada = self._normalizar(termo)
        sugestoes = [
            p for p in sorted(self._palavras) if p.startswith(normalizada)
        ][:limite]
        if sugestoes:
            return _ResultadoBuscaFake(
                termo=normalizada,
                sugestoes=sugestoes,
                aprendida=False,
            )
        self._palavras.add(normalizada)
        return _ResultadoBuscaFake(
            termo=normalizada,
            sugestoes=[],
            aprendida=True,
        )

    def autocompletar(self, prefixo: str, limite: int = 3) -> list[str]:
        normalizada = self._normalizar(prefixo)
        return [
            p for p in sorted(self._palavras) if p.startswith(normalizada)
        ][:limite]

    def listar_todas(self) -> list[str]:
        return sorted(self._palavras)


class TestCli(unittest.TestCase):
    """Testes da interface de terminal, sinais de saída e localização do arquivo."""

    def test_obter_caminho_dicionario_independe_do_diretorio_atual(self) -> None:
        esperado = Path(main.__file__).resolve().parent / "dicionario.txt"
        cwd_original = Path.cwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                os.chdir(tmpdir)
                self.assertEqual(main.obter_caminho_dicionario(), esperado)
            finally:
                os.chdir(cwd_original)

    def test_menu_cadastro_e_busca_salva_ao_sair_normalmente(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            caminho.write_text("amarelo\namigo\namor\namora\n", encoding="utf-8")
            trie = _TrieFake()
            entradas = iter(
                [
                    "2",
                    "am",
                    "1",
                    "am",
                    "1",
                    "am",
                    "1",
                    "casa 2",
                    "2",
                    "abacaxi",
                    "0",
                ]
            )
            saida = io.StringIO()

            with patch("builtins.input", side_effect=lambda _: next(entradas)):
                with redirect_stdout(saida):
                    codigo = main.executar_aplicacao(caminho, trie=trie)

            texto_saida = saida.getvalue()
            self.assertEqual(codigo, 0)
            self.assertIn("- amarelo", texto_saida)
            self.assertIn("- amigo", texto_saida)
            self.assertIn("- amor", texto_saida)
            self.assertNotIn("- amora", texto_saida)
            self.assertIn("Palavra cadastrada com sucesso.", texto_saida)
            self.assertIn("Essa palavra já está cadastrada.", texto_saida)
            self.assertIn("Entrada inválida:", texto_saida)
            self.assertIn("Termo 'abacaxi' aprendido automaticamente.", texto_saida)
            self.assertEqual(
                caminho.read_text(encoding="utf-8"),
                "abacaxi\nam\namarelo\namigo\namor\namora\n",
            )

    def test_salva_ao_receber_ctrl_c(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            trie = _TrieFake()
            chamadas = iter(["1", "verde"])

            def input_com_ctrl_c(_: str) -> str:
                try:
                    return next(chamadas)
                except StopIteration as exc:
                    raise KeyboardInterrupt from exc

            saida = io.StringIO()
            with patch("builtins.input", side_effect=input_com_ctrl_c):
                with redirect_stdout(saida):
                    codigo = main.executar_aplicacao(caminho, trie=trie)

            self.assertEqual(codigo, 0)
            self.assertIn("Ctrl+C", saida.getvalue())
            self.assertEqual(caminho.read_text(encoding="utf-8"), "verde\n")

    def test_salva_ao_encerrar_entrada_eof(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            trie = _TrieFake()
            chamadas = iter(["1", "azeite"])

            def input_com_eof(_: str) -> str:
                try:
                    return next(chamadas)
                except StopIteration as exc:
                    raise EOFError from exc

            saida = io.StringIO()
            with patch("builtins.input", side_effect=input_com_eof):
                with redirect_stdout(saida):
                    codigo = main.executar_aplicacao(caminho, trie=trie)

            self.assertEqual(codigo, 0)
            self.assertIn("fim da entrada", saida.getvalue())
            self.assertEqual(caminho.read_text(encoding="utf-8"), "azeite\n")

    def test_nao_sobrescreve_arquivo_cuja_leitura_falhou(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            conteudo_corrompido = b"\xff\xfe\x00corrompido"
            caminho.write_bytes(conteudo_corrompido)
            trie = _TrieFake()
            entradas = iter(["1", "amor", "0"])
            saida = io.StringIO()

            with patch("builtins.input", side_effect=lambda _: next(entradas)):
                with redirect_stdout(saida):
                    codigo = main.executar_aplicacao(caminho, trie=trie)

            self.assertEqual(codigo, 0)
            self.assertIn("não será sobrescrito", saida.getvalue())
            self.assertIn("Salvamento ignorado", saida.getvalue())
            self.assertEqual(caminho.read_bytes(), conteudo_corrompido)

    def test_busca_interativa_atualiza_sugestoes_por_tecla_sem_aprender_antes_do_enter(
        self,
    ) -> None:
        trie = _TrieFake()
        for palavra in ("amor", "amarelo", "aviao"):
            trie.inserir(palavra)

        # Digita 'a', 'v', 'x' (não existe), apaga 'x' (backspace), confirma com Enter
        teclas = iter(["a", "v", "x", "\x7f", "\r"])
        saida = io.StringIO()

        resultado = main.ler_prefixo_interativo(trie, lambda: next(teclas), saida=saida)

        texto = saida.getvalue()
        self.assertEqual(resultado, "av")
        self.assertIn("Sugestões: amarelo, amor, aviao", texto)
        self.assertIn("Sugestões: aviao", texto)
        self.assertIn("Sugestões: (nenhuma — Enter para aprender)", texto)
        # 'avx' nunca deve ter sido aprendido durante a digitação
        self.assertNotIn("avx", trie.listar_todas())

    def test_busca_interativa_tab_completa_e_esc_cancela(self) -> None:
        trie = _TrieFake()
        for palavra in ("amor", "amarelo", "aviao"):
            trie.inserir(palavra)

        teclas_tab = iter(["a", "v", "\t", "\r"])
        saida_tab = io.StringIO()
        self.assertEqual(
            main.ler_prefixo_interativo(trie, lambda: next(teclas_tab), saida=saida_tab),
            "aviao",
        )

        teclas_esc = iter(["z", "\x1b"])
        saida_esc = io.StringIO()
        self.assertIsNone(
            main.ler_prefixo_interativo(trie, lambda: next(teclas_esc), saida=saida_esc)
        )
        self.assertIn("Busca cancelada.", saida_esc.getvalue())
        self.assertNotIn("z", trie.listar_todas())

    def test_menu_exclusao_remove_palavra_e_salva_dicionario(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "dicionario.txt"
            caminho.write_text("amarelo\namor\n", encoding="utf-8")
            trie = _TrieFake()
            entradas = iter(["3", "amor", "3", "amor", "3", "casa 2", "0"])
            saida = io.StringIO()

            with patch("builtins.input", side_effect=lambda _: next(entradas)):
                with redirect_stdout(saida):
                    codigo = main.executar_aplicacao(caminho, trie=trie)

            texto_saida = saida.getvalue()
            self.assertEqual(codigo, 0)
            self.assertIn("Palavra excluída com sucesso.", texto_saida)
            self.assertIn("Essa palavra não está cadastrada.", texto_saida)
            self.assertIn("Entrada inválida:", texto_saida)
            self.assertEqual(caminho.read_text(encoding="utf-8"), "amarelo\n")

    def test_exclusao_interativa_exibe_palavras_existentes_e_completa_com_tab(
        self,
    ) -> None:
        trie = _TrieFake()
        for palavra in ("amor", "amarelo", "aviao"):
            trie.inserir(palavra)

        teclas = iter(["a", "v", "\t", "\r"])
        saida = io.StringIO()

        resultado = main.ler_prefixo_interativo(
            trie,
            lambda: next(teclas),
            saida=saida,
            rotulo="Excluir: ",
            rotulo_sugestoes="Palavras existentes: ",
            mensagem_vazio="(digite para ver palavras existentes)",
            mensagem_sem_sugestoes="(nenhuma palavra encontrada)",
            mensagem_cancelada="Exclusão cancelada.",
        )

        texto = saida.getvalue()
        self.assertEqual(resultado, "aviao")
        self.assertIn("Palavras existentes: amarelo, amor, aviao", texto)
        self.assertIn("Palavras existentes: aviao", texto)


if __name__ == "__main__":
    unittest.main()
