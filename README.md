# Desafio final do Programa de Estágio FullStore: Escala 5x2

Repositório modelo do Bloco 3. Cada participante cria a sua cópia, privada, a partir dele.

**Comece pelo [BRIEFING.md](BRIEFING.md):** o problema, as regras da escala e o que entregar.

## Como começar

Faça isto antes de o tempo começar a contar:

1. Nesta página do GitHub, clique em **Use this template** e depois em **Create a new repository**.
2. Dê um nome ao repositório, marque **Private** e crie.
3. Em **Settings → Collaborators**, convide o usuário `rodrigoimenes`.
4. Clone o repositório, abra o terminal na pasta dele e rode `claude`.
5. Mande um primeiro pedido qualquer e confira se a pasta `prompts/claude-code/` apareceu.

## Regras

- Tudo vai para o repositório: código, o `DECISOES.md` e os prompts.
- Faça commits pequenos, cada um com uma ideia só, inclusive do que deu errado.
- Não apague nem reescreva o histórico: nada de squash, de `--amend` em commit já enviado ou de `push --force`.
- Use só os dados de `dados/`. São fictícios.
- A tecnologia é livre, entre as que estão instaladas neste notebook.
- Para encerrar, digite `/terminar` no Claude Code. Ele faz o commit final, envia tudo para o GitHub e confere se chegou.

## IA e prompts

O Claude Code está liberado e é esperado que você use. Tudo o que você pedir a ele é registrado e será lido pela banca:
queremos ver como você usa a IA, não só o resultado.

A cada mensagem, o prompt vai sozinho para `prompts/claude-code/<data>.md`. Não apague nem edite esses arquivos.

## Pastas

| Pasta ou arquivo | O que vai nela |
| --- | --- |
| `BRIEFING.md` | O problema, as regras e o que entregar |
| `CONTRATO.md` | Os dois formatos que o seu sistema precisa respeitar |
| `DECISOES.md` | As suas decisões, com as suas palavras |
| `dados/` | As lojas, os colaboradores, a cobertura mínima e as férias |
| `saida/` | A escala que o seu sistema gerar ou salvar |
| `prompts/` | O histórico dos prompts, preenchido sozinho |

## Como rodar o sistema

Precisa só do Python 3 (sem instalar dependências).

```text
python app/servidor.py
```

Abra <http://localhost:8000> no navegador. Para usar outra porta: `python app/servidor.py 8080`.

- **Colaboradores:** cadastra, edita e remove colaboradores, com regime (5x2 ou 4x3), folga fixa, afastamentos
  (atestado, licença) e a marcação de quem não pode ficar sem alguém experiente. A lista mostra, para cada pessoa, as restrições, os dias de trabalho por semana e as folgas.
- **Grade da escala:** uma linha por colaborador e uma coluna por dia. Clique numa célula para alternar entre
  trabalho (T) e folga (F). Folga fixa (FX), férias (FÉR), afastamento (AF) e dias antes da admissão ou depois do desligamento (—)
  ficam bloqueados. A última linha mostra quantas pessoas trabalham no dia e o mínimo da loja.
  **Salvar escala** grava em `saida/escala.json`, no formato do `CONTRATO.md`.

Na primeira execução, o cadastro é importado de `dados/colaboradores.csv` para `cadastro/colaboradores.json`,
já com as datas normalizadas, sem o Kaique duplicado e com as folgas fixas pedidas (Kaique segunda, Tatiane terça,
Bianca sábado). Depois disso, o sistema usa `cadastro/colaboradores.json`. Para reimportar, apague esse arquivo.

### Testes

```text
python -m unittest discover tests
```

Testam a leitura da planilha, a disponibilidade de cada pessoa e o cadastro, e conferem `saida/escala.json` contra
as regras 1 a 5 do briefing, as folgas fixas e o Lucas nunca sozinho.
