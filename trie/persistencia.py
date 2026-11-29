from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from trie.normalizacao import PalavraInvalidaError

if TYPE_CHECKING:
    from trie.arvore_trie import ArvoreTrie


@dataclass(frozen=True)
class ResultadoCarregamento:
    """Representa o resultado da tentativa de carga inicial do dicionário."""

    carregado_com_sucesso: bool
    palavras_carregadas: int
    arquivo_novo: bool
    erro: str | None = None


def carregar_dicionario(caminho: Path, trie: ArvoreTrie) -> ResultadoCarregamento:
    """Carrega palavras de um arquivo UTF-8 na Trie, sinalizando falhas de leitura."""
    if not caminho.exists():
        return ResultadoCarregamento(
            carregado_com_sucesso=True,
            palavras_carregadas=0,
            arquivo_novo=True,
        )

    try:
        with caminho.open("r", encoding="utf-8") as arquivo:
            linhas = arquivo.readlines()
    except (OSError, UnicodeDecodeError) as exc:
        return ResultadoCarregamento(
            carregado_com_sucesso=False,
            palavras_carregadas=0,
            arquivo_novo=False,
            erro=str(exc),
        )

    palavras_carregadas = 0
    for numero_linha, linha in enumerate(linhas, start=1):
        conteudo = linha.strip()
        if not conteudo:
            continue
        try:
            if trie.inserir(conteudo):
                palavras_carregadas += 1
        except PalavraInvalidaError as exc:
            return ResultadoCarregamento(
                carregado_com_sucesso=False,
                palavras_carregadas=0,
                arquivo_novo=False,
                erro=f"Linha {numero_linha}: {exc}",
            )

    return ResultadoCarregamento(
        carregado_com_sucesso=True,
        palavras_carregadas=palavras_carregadas,
        arquivo_novo=False,
    )


def salvar_dicionario(caminho: Path, trie: ArvoreTrie) -> None:
    """Grava o dicionário em arquivo temporário e substitui o destino atomicamente."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    palavras = trie.listar_todas()
    caminho_temporario: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=caminho.parent,
            prefix=f".{caminho.name}.",
            suffix=".tmp",
            delete=False,
        ) as arquivo_tmp:
            caminho_temporario = Path(arquivo_tmp.name)
            for palavra in palavras:
                arquivo_tmp.write(f"{palavra}\n")
            arquivo_tmp.flush()
            os.fsync(arquivo_tmp.fileno())

        os.replace(caminho_temporario, caminho)
    except Exception:
        if caminho_temporario is not None and caminho_temporario.exists():
            try:
                caminho_temporario.unlink()
            except OSError:
                pass
        raise
