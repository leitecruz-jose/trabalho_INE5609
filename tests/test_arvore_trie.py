from __future__ import annotations

import unittest

from trie.arvore_trie import ArvoreTrie
from trie.normalizacao import PalavraInvalidaError


class TestArvoreTrie(unittest.TestCase):
    """Testes unitários das operações da Árvore Trie, incluindo exclusão e poda."""

    def test_excluir_palavra_unica_remove_nos_orfaos(self) -> None:
        trie = ArvoreTrie()
        trie.inserir("python")

        self.assertTrue(trie.excluir("python"))
        self.assertEqual(trie.total, 0)
        self.assertFalse(trie.contem("python"))
        self.assertEqual(trie.raiz.filhos, {})
        self.assertFalse(trie.buscar("p").prefixo_existe)

    def test_excluir_palavra_que_eh_prefixo_de_outra_preserva_derivada(self) -> None:
        trie = ArvoreTrie()
        trie.inserir("amar")
        trie.inserir("amarelo")

        self.assertTrue(trie.excluir("amar"))
        self.assertEqual(trie.total, 1)
        self.assertFalse(trie.contem("amar"))
        self.assertTrue(trie.contem("amarelo"))
        self.assertEqual(trie.autocompletar("am"), ["amarelo"])

    def test_excluir_palavra_derivada_poda_apenas_ramificacao_sem_uso(self) -> None:
        trie = ArvoreTrie()
        trie.inserir("amar")
        trie.inserir("amarelo")

        self.assertTrue(trie.excluir("amarelo"))
        self.assertEqual(trie.total, 1)
        self.assertTrue(trie.contem("amar"))
        self.assertFalse(trie.contem("amarelo"))
        self.assertFalse(trie.buscar("amare").prefixo_existe)
        self.assertEqual(trie.autocompletar("am"), ["amar"])

    def test_excluir_inexistente_ou_prefixo_nao_cadastrado_retorna_false(self) -> None:
        trie = ArvoreTrie()
        trie.inserir("amarelo")

        self.assertFalse(trie.excluir("amar"))
        self.assertFalse(trie.excluir("casa"))
        self.assertEqual(trie.total, 1)
        self.assertTrue(trie.contem("amarelo"))

    def test_excluir_normaliza_entrada_e_rejeita_invalida(self) -> None:
        trie = ArvoreTrie()
        trie.inserir("café")

        self.assertTrue(trie.excluir("  CAFÉ  "))
        self.assertFalse(trie.excluir("café"))
        self.assertEqual(trie.total, 0)

        with self.assertRaises(PalavraInvalidaError):
            trie.excluir("casa 2")


if __name__ == "__main__":
    unittest.main()
