# Estrutura de saves do LARP (observada)

Este documento registra o que foi observado numa instalação portátil do LARP.
O scanner **descobre** a árvore em vez de depender só destes nomes.

## Saves ficam ao lado da instalação

Pacotes portáteis do LARP guardam os saves junto da pasta da versão. O script
do launcher define o diretório de dados como `<install>\data`. Instalações
**não compartilham** saves automaticamente.

Uma extração nova (por exemplo `larp-more-better-v0.6.3`) pode ainda não ter
pasta `data`. Isso é normal: o scanner relata **sem pasta de saves**, sem
tratar como erro.

Pastas irmãs como `Game`, `Launcher` e `vodka-win64` não são necessariamente
instalações com saves. A detecção usa a presença de `data\<título>\saves` ou
o fato de a pasta parecer uma versão LARP. Irmãs sem saves são listadas e
ignoradas.

## Layout

```
<install>\data\<title_id>\saves\<user folder>\<config folder>\<container>~<hash>\v<N>\
```

Exemplo ativo observado:

```
...\larp-more-better-v0.7.0-hotfix2\data\7952987A\saves
```

### Identificadores observados

| Nível | Valor observado | Notas |
| --- | --- | --- |
| title id | `7952987A` | Também visto `data\00000000` na pasta antiga `Larp` |
| user folder | `0009000000000001` | |
| config folder | `00000000-0000-0000-0000-00007952987a` | |

### Contêineres

Os nomes seguem o padrão `Nome~<hash>`:

- `Player~<hash>`
- `SARC0000~<hash>`
- `SARC0001~<hash>`
- `SARC0002~<hash>`
- `SARC0015~<hash>`
- `SettingsProfileSettings~<hash>`

Cada contêiner tem diretórios de versão `vN`. O maior `N` é a versão mais
recente.

Na última conferência da 0.7.0:

- `SARC0015` mais recente: `v1524` (18:22 de 2026-12-18)
- `Player` mais recente: `v58`

A pasta antiga `...\Larp\data\7952987A\saves` tinha progresso mais antigo, de
2026-12-17.

## Pastas ao lado de `saves`

Dentro de `data\<title_id>\` também aparecem:

- `storage` — armazenamento local persistente
- `save-backups\<timestamp>\saves` — saves substituídos por uma importação
- pastas afastadas, por exemplo `saves-antes-restauracao-20261218`

O scanner relata backups e pastas afastadas **sem** tratá-los como os saves
ativos.

## Raiz de exemplo (Windows)

```
C:\Users\lucas\Downloads\GTA.6.Recomp-InsaneRamZes
  Game\
  Larp\
  larp-more-better-v0.7.0-hotfix2\
  larp-more-better-v0.6.3\
  LarpNeo\
  Launcher\
  vodka-win64\
  README-NEO.txt
```
