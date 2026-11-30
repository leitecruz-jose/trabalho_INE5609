"""Trie N-ária clássica para armazenar palavras e consultar prefixos."""

from __future__ import annotations

from dataclasses import dataclass

from .normalizacao import normalizar


LIMITE_SUGESTOES = 3


class NoTrie:
    """Guarda as ligações para os filhos e o marcador de palavra completa."""

    def __init__(self) -> None:
        self.filhos: dict[str, NoTrie] = {}
        self.eh_fim_de_palavra = False


@dataclass
class ResultadoBusca:
    """Resultado da consulta e indicação de aprendizado automático."""

    prefixo: str
    prefixo_existe: bool
    palavra_exata: bool
    sugestoes: list[str]
    aprendida: bool = False

    @property
    def termo(self) -> str:
        """Retorna o texto normalizado para exibição no terminal."""
        return self.prefixo


class ArvoreTrie:
    """Compartilha o caminho entre palavras que começam pelas mesmas letras."""

    def __init__(self) -> None:
        self.raiz = NoTrie()
        self.total = 0

    def inserir(self, palavra: str) -> bool:
        """Insere uma palavra válida e retorna True se ela era nova."""
        palavra = normalizar(palavra)
        no = self.raiz
        for letra in palavra:
            if letra not in no.filhos:
                no.filhos[letra] = NoTrie()
            no = no.filhos[letra]

        if no.eh_fim_de_palavra:
            return False
        no.eh_fim_de_palavra = True
        self.total += 1
        return True

    def excluir(self, palavra: str) -> bool:
        """Remove uma palavra cadastrada, podando nós sem uso, e retorna True se existia."""
        palavra = normalizar(palavra)
        no = self.raiz
        caminho: list[tuple[NoTrie, str]] = []
        for letra in palavra:
            filho = no.filhos.get(letra)
            if filho is None:
                return False
            caminho.append((no, letra))
            no = filho

        if not no.eh_fim_de_palavra:
            return False

        no.eh_fim_de_palavra = False
        self.total -= 1

        for pai, letra in reversed(caminho):
            filho = pai.filhos[letra]
            if filho.eh_fim_de_palavra or filho.filhos:
                break
            del pai.filhos[letra]

        return True

    def _localizar(self, texto: str) -> NoTrie | None:
        """Segue o caminho do texto normalizado e retorna seu último nó."""
        no = self.raiz
        for letra in texto:
            filho = no.filhos.get(letra)
            if filho is None:
                return None
            no = filho
        return no

    def contem(self, palavra: str) -> bool:
        """Verifica se o caminho termina em uma palavra cadastrada."""
        no = self._localizar(normalizar(palavra))
        return no is not None and no.eh_fim_de_palavra

    def _coletar(
        self, no: NoTrie, caminho: str, limite: int | None = None
    ) -> list[str]:
        """Coleta palavras completas em profundidade, na ordem do Unicode."""
        resultado = []
        if limite == 0:
            return resultado

        pilha = [(no, caminho)]
        while pilha:
            atual, texto = pilha.pop()
            if atual.eh_fim_de_palavra:
                resultado.append(texto)
                if len(resultado) == limite:
                    break

            # O último item empilhado sai primeiro, então a menor letra entra por último.
            for letra in sorted(atual.filhos, reverse=True):
                pilha.append((atual.filhos[letra], texto + letra))
        return resultado

    def buscar(self, prefixo: str, limite: int = LIMITE_SUGESTOES) -> ResultadoBusca:
        """Consulta um prefixo e retorna sua situação e até três sugestões."""
        prefixo = normalizar(prefixo)
        if not isinstance(limite, int):
            raise TypeError("O limite de sugestões deve ser um número inteiro.")
        limite = min(LIMITE_SUGESTOES, max(0, limite))

        no = self._localizar(prefixo)
        if no is None:
            return ResultadoBusca(prefixo, False, False, [])
        return ResultadoBusca(
            prefixo, True, no.eh_fim_de_palavra, self._coletar(no, prefixo, limite)
        )

    def buscar_ou_aprender(
        self, termo: str, limite: int = LIMITE_SUGESTOES
    ) -> ResultadoBusca:
        """Consulta o termo e o cadastra se o caminho do prefixo estiver ausente."""
        resultado = self.buscar(termo, limite)
        if not resultado.prefixo_existe:
            resultado.aprendida = self.inserir(resultado.termo)
        return resultado

    def autocompletar(self, prefixo: str, limite: int = LIMITE_SUGESTOES) -> list[str]:
        """Retorna apenas as sugestões da busca por prefixo."""
        return self.buscar(prefixo, limite).sugestoes

    def palavras(self) -> list[str]:
        """Lista todas as palavras cadastradas para a persistência."""
        return self._coletar(self.raiz, "")

    def listar_todas(self) -> list[str]:
        """Retorna o vocabulário completo para gravar o dicionário."""
        return self.palavras()
