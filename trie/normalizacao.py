"""Normalização e validação de palavras e prefixos."""

from unicodedata import normalize


class PalavraInvalidaError(ValueError):
    """A entrada precisa ser um texto não vazio formado por letras."""


def normalizar(texto: str) -> str:
    """Remove espaços das pontas, usa minúsculas e preserva os acentos."""
    if not isinstance(texto, str):
        raise PalavraInvalidaError("Digite uma palavra ou um prefixo.")

    # NFC unifica, por exemplo, o á pronto e o a seguido do acento.
    palavra = normalize("NFC", texto.strip().lower())
    if not palavra.isalpha():
        raise PalavraInvalidaError(
            "Digite pelo menos uma letra, sem espaços internos, números ou pontuação."
        )
    return palavra
