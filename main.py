from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

try:
    import select
    import termios
    import tty
except ImportError:
    select = None  # type: ignore[assignment]
    termios = None  # type: ignore[assignment]
    tty = None  # type: ignore[assignment]

try:
    import msvcrt
except ImportError:
    msvcrt = None  # type: ignore[assignment]

from trie.arvore_trie import ArvoreTrie
from trie.normalizacao import PalavraInvalidaError
from trie.persistencia import carregar_dicionario, salvar_dicionario

LIMITE_SUGESTOES = 3


def obter_caminho_dicionario() -> Path:
    """Retorna o caminho de dicionario.txt ancorado na pasta deste script."""
    return Path(__file__).resolve().parent / "dicionario.txt"


def exibir_menu() -> None:
    """Exibe as opções principais da interface de terminal."""
    print("\n=== Autocompletar com Árvore Trie ===")
    print("1 - Cadastrar palavra")
    print("2 - Buscar / autocompletar")
    print("3 - Excluir palavra")
    print("0 - Sair")


def tratar_cadastro(trie: ArvoreTrie) -> None:
    """Lê e cadastra explicitamente uma palavra na Trie."""
    entrada = input("Digite a palavra para cadastrar: ")
    try:
        inserida = trie.inserir(entrada)
    except PalavraInvalidaError as exc:
        print(f"Entrada inválida: {exc}")
        return

    if inserida:
        print("Palavra cadastrada com sucesso.")
    else:
        print("Essa palavra já está cadastrada.")


def tratar_exclusao(trie: ArvoreTrie) -> None:
    """Lê e exclui uma palavra cadastrada na Trie, exibindo palavras existentes ao digitar."""
    if _terminal_interativo():
        entrada = _ler_busca_no_terminal(
            trie,
            instrucao=(
                "Digite a palavra para excluir "
                "(Enter confirma, Tab completa, Esc cancela):"
            ),
            rotulo="Excluir: ",
            rotulo_sugestoes="Palavras existentes: ",
            mensagem_vazio="(digite para ver palavras existentes)",
            mensagem_sem_sugestoes="(nenhuma palavra encontrada)",
            mensagem_cancelada="Exclusão cancelada.",
        )
        if entrada is None:
            return
    else:
        entrada = input("Digite a palavra para excluir: ")

    try:
        excluida = trie.excluir(entrada)
    except PalavraInvalidaError as exc:
        print(f"Entrada inválida: {exc}")
        return

    if excluida:
        print("Palavra excluída com sucesso.")
    else:
        print("Essa palavra não está cadastrada.")


def _terminal_interativo() -> bool:
    """Retorna True se stdin e stdout estiverem conectados a um terminal interativo."""
    try:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            return False
    except (AttributeError, OSError, ValueError):
        return False
    return (termios is not None and tty is not None) or msvcrt is not None


def _consultar_sugestoes_em_tempo_real(
    trie: ArvoreTrie, prefixo: str
) -> tuple[list[str], str | None]:
    """Consulta sugestões na Trie sem acionar o aprendizado automático."""
    if not prefixo:
        return [], None
    try:
        return trie.autocompletar(prefixo, limite=LIMITE_SUGESTOES), None
    except PalavraInvalidaError as exc:
        return [], str(exc)


def ler_prefixo_interativo(
    trie: ArvoreTrie,
    ler_tecla: Callable[[], str],
    saida: TextIO | None = None,
    *,
    instrucao: str = "Digite para buscar (Enter confirma, Tab completa, Esc cancela):",
    rotulo: str = "Prefixo: ",
    rotulo_sugestoes: str = "Sugestões: ",
    mensagem_vazio: str = "(digite para ver sugestões)",
    mensagem_sem_sugestoes: str = "(nenhuma — Enter para aprender)",
    mensagem_cancelada: str = "Busca cancelada.",
) -> str | None:
    """Lê teclas em tempo real e atualiza as sugestões da Trie a cada caractere."""
    stream = saida if saida is not None else sys.stdout
    buffer = ""

    stream.write(f"{instrucao}\n")
    # Reserva a linha inferior para evitar rolagem ao redesenhar as sugestões.
    stream.write("\n\x1b[1A")
    stream.flush()

    try:
        while True:
            sugestoes, erro = _consultar_sugestoes_em_tempo_real(trie, buffer)
            if not buffer:
                texto_sugestoes = mensagem_vazio
            elif erro is not None:
                texto_sugestoes = f"({erro})"
            elif sugestoes:
                texto_sugestoes = ", ".join(sugestoes)
            else:
                texto_sugestoes = mensagem_sem_sugestoes

            coluna = len(rotulo) + len(buffer)
            stream.write(
                f"\r\x1b[2K{rotulo}{buffer}\n"
                f"\r\x1b[2K{rotulo_sugestoes}{texto_sugestoes}"
                f"\x1b[1A\r\x1b[{coluna}C"
            )
            stream.flush()

            tecla = ler_tecla()
            if tecla in ("", "\x04"):
                raise EOFError
            if tecla == "\x03":
                raise KeyboardInterrupt
            if tecla in ("\r", "\n"):
                stream.write("\n\r\x1b[2K")
                stream.flush()
                return buffer
            if tecla == "\x1b":
                stream.write(f"\n\r\x1b[2K{mensagem_cancelada}\n")
                stream.flush()
                return None
            if tecla == "\t":
                if sugestoes:
                    buffer = sugestoes[0]
                continue
            if tecla in ("\x7f", "\x08"):
                buffer = buffer[:-1]
                continue
            if tecla.isprintable():
                buffer += tecla
    except (KeyboardInterrupt, EOFError):
        stream.write("\n\r\x1b[2K")
        stream.flush()
        raise


def _ler_busca_no_terminal(trie: ArvoreTrie, **opcoes: str) -> str | None:
    """Configura o terminal em modo caractere-a-caractere e lê o prefixo."""
    if msvcrt is not None and termios is None:
        def _ler_tecla_windows() -> str:
            tecla = msvcrt.getwch()
            if tecla in ("\x00", "\xe0"):
                msvcrt.getwch()
                return "\x00"
            return tecla

        return ler_prefixo_interativo(trie, _ler_tecla_windows, **opcoes)

    assert termios is not None and tty is not None
    fd = sys.stdin.fileno()
    config_original = termios.tcgetattr(fd)

    def _ler_tecla_posix() -> str:
        tecla = sys.stdin.read(1)
        if tecla == "\x1b" and select is not None:
            # Descarta sequências de escape (ex.: setas) para não cancelar a operação.
            if select.select([fd], [], [], 0.02)[0]:
                while select.select([fd], [], [], 0.01)[0]:
                    sys.stdin.read(1)
                return "\x00"
        return tecla

    try:
        tty.setcbreak(fd)
        return ler_prefixo_interativo(trie, _ler_tecla_posix, **opcoes)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, config_original)


def tratar_busca(trie: ArvoreTrie) -> None:
    """Busca sugestões por prefixo ou aprende automaticamente se não houver sugestões."""
    if _terminal_interativo():
        entrada = _ler_busca_no_terminal(trie)
        if entrada is None:
            return
    else:
        entrada = input("Digite o prefixo ou palavra para buscar: ")

    try:
        resultado = trie.buscar_ou_aprender(entrada, limite=LIMITE_SUGESTOES)
    except PalavraInvalidaError as exc:
        print(f"Entrada inválida: {exc}")
        return

    if resultado.aprendida:
        print(
            f"Nenhuma sugestão encontrada. Termo '{resultado.termo}' "
            "aprendido automaticamente."
        )
        return

    print("Sugestões:")
    for sugestao in resultado.sugestoes:
        print(f"- {sugestao}")


def executar_aplicacao(
    caminho_dicionario: Path | None = None,
    trie: ArvoreTrie | None = None,
) -> int:
    """Executa o ciclo principal da aplicação com carga inicial e salvamento seguro."""
    caminho = (
        caminho_dicionario
        if caminho_dicionario is not None
        else obter_caminho_dicionario()
    )
    arvore = trie if trie is not None else ArvoreTrie()

    resultado_carga = carregar_dicionario(caminho, arvore)
    permitir_salvamento = resultado_carga.carregado_com_sucesso

    if not permitir_salvamento:
        print(
            f"Aviso: falha ao ler '{caminho}' ({resultado_carga.erro}). "
            "O arquivo original não será sobrescrito ao sair."
        )
    elif resultado_carga.arquivo_novo:
        print(f"Dicionário '{caminho.name}' não encontrado. Iniciando vazio.")
    else:
        print(
            f"Dicionário carregado com {resultado_carga.palavras_carregadas} palavra(s)."
        )

    try:
        while True:
            exibir_menu()
            opcao = input("Escolha uma opção: ").strip()

            if opcao == "1":
                tratar_cadastro(arvore)
            elif opcao == "2":
                tratar_busca(arvore)
            elif opcao == "3":
                tratar_exclusao(arvore)
            elif opcao == "0":
                print("Encerrando...")
                break
            else:
                print("Opção inválida. Escolha 1, 2, 3 ou 0.")
    except KeyboardInterrupt:
        print("\nEncerrando (Ctrl+C)...")
    except EOFError:
        print("\nEncerrando (fim da entrada)...")
    finally:
        if permitir_salvamento:
            try:
                salvar_dicionario(caminho, arvore)
                print("Dicionário salvo com sucesso.")
            except OSError as exc:
                print(f"Erro ao salvar o dicionário: {exc}")
        else:
            print("Salvamento ignorado para preservar o arquivo cuja leitura falhou.")

    return 0


if __name__ == "__main__":
    raise SystemExit(executar_aplicacao())
