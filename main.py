from __future__ import annotations

from pathlib import Path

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


def tratar_busca(trie: ArvoreTrie) -> None:
    """Busca sugestões por prefixo ou aprende automaticamente se não houver sugestões."""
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
            elif opcao == "0":
                print("Encerrando...")
                break
            else:
                print("Opção inválida. Escolha 1, 2 ou 0.")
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
