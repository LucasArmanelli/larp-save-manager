# larp-save-manager

Gerenciador de saves do LARP, **independente de qualquer launcher**.

Este repositório começa com uma ferramenta de linha de comando em Python 3
(somente biblioteca padrão). A primeira entrega faz uma **varredura somente
leitura**: localiza as instalações, as pastas de saves e o conteúdo de cada
versão. Nada é criado, alterado, movido ou apagado dentro da pasta varrida.

Mais adiante a CLI deve listar saves, mostrar versões, fazer backup, restaurar
e copiar saves entre pastas de versão. Esses comandos já aparecem na ajuda,
mas ainda **não estão implementados**.

## Requisitos

- Python 3.9 ou mais recente
- Windows, Linux ou macOS
- Nenhuma dependência extra

## Como executar

Na pasta deste repositório:

```bat
python larp_save_manager.py "C:\Users\lucas\Downloads\GTA.6.Recomp-InsaneRamZes"
```

ou:

```bat
python -m larp_save_manager scan "C:\Users\lucas\Downloads\GTA.6.Recomp-InsaneRamZes"
```

Também é possível apontar direto para uma pasta de versão:

```bat
python -m larp_save_manager "C:\Users\lucas\Downloads\GTA.6.Recomp-InsaneRamZes\larp-more-better-v0.7.0-hotfix2"
```

Ajuda:

```bat
python -m larp_save_manager --help
```

## O que a varredura faz

1. Recebe a pasta raiz (ou a pasta de uma versão).
2. Detecta instalações pelos filhos da raiz: presença de `data\<título>\saves`
   ou nome que parece pasta de versão LARP.
3. Não falha se uma pasta irmã (`Game`, `Launcher`, `vodka-win64`, etc.) não
   tiver saves.
4. Para cada instalação, relata o caminho da pasta de saves e o conteúdo:
   título, usuário, config, contêineres e a versão `vN` mais alta.
5. Se a pasta ainda não tiver `data` ou `saves` (extração nova), relata
   **sem pasta de saves**.
6. Relata `storage`, `save-backups` e pastas afastadas (por exemplo
   `saves-antes-restauracao-...`) sem tratá-las como saves ativos.

A estrutura observada está documentada em
[docs/estrutura-de-saves.md](docs/estrutura-de-saves.md).

## Somente leitura

O scanner só lista diretórios e lê metadados (nome, tamanho, data). Ele não
abre arquivos de save para escrita e não cria pastas temporárias dentro da
raiz informada.

## O que este repositório não contém

Não há arquivos do jogo, executáveis, DLLs nem saves reais. Não versione
essas pastas.

## Licença

MIT. Veja [LICENSE](LICENSE).
