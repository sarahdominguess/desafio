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

- **Colaboradores:** a lista de quem está cadastrado, com as restrições, os dias de trabalho por semana e as folgas
  de cada pessoa. Daqui se edita (abre a aba Cadastrar já preenchida) e se remove.
- **Cadastrar:** o formulário para cadastrar ou editar, com regime (5x2 ou 4x3), folga fixa, afastamentos
  (atestado, licença) e a marcação de quem não pode ficar sem alguém experiente. Salvar ou cancelar volta para a lista.
- **Grade da escala:** uma linha por colaborador e uma coluna por dia. Clique numa célula para alternar entre
  trabalho (T) e folga (F). Folga fixa (FX), férias (FÉR), afastamento (AF) e dias antes da admissão ou depois do desligamento (—)
  ficam bloqueados. A última linha mostra quantas pessoas trabalham no dia e o mínimo da loja.
  **Salvar escala** grava em `saida/escala.json`, no formato do `CONTRATO.md`.
- **Pontos de atenção:** abaixo dos botões da grade, a lista do que a escala em edição quebra, atualizada a cada
  clique. Na grade, a célula com problema fica com borda vermelha e o total do dia fica vermelho quando está abaixo
  da cobertura mínima. Salvar com pontos de atenção pede confirmação.
- **Sugerir folgas:** monta a escala do período inteiro respeitando as regras e põe na grade, sem salvar. O gerente
  ajusta o que quiser e clica em **Salvar escala**. Cada clique mostra outra opção.

### Folgas automáticas pela linha de comando

```text
python app/sugerir.py            (imprime a escala sugerida)
python app/sugerir.py --salvar   (grava em saida/escala.json)
```

A sugestão é uma busca local (simulated annealing) em Python puro. Para cada pessoa e semana, só entram os dias em
que ela pode trabalhar (fora de férias, afastamento, folga fixa, antes da admissão e depois do desligamento). Na
semana em que a pessoa está disponível todos os dias, ela trabalha exatamente o regime (5 no 5x2, 4 no 4x3). Na
semana incompleta, trabalha no máximo o regime. A busca troca dias de trabalho e de folga até zerar os pontos de
atenção: cobertura, mais de 5 dias seguidos, domingo livre e o Lucas sem alguém experiente. Se não conseguir zerar
(por exemplo, gente de menos para a cobertura), devolve a melhor que achou e o painel mostra o que sobrou.

### Pontos de atenção pela linha de comando

```text
verificar.cmd saida\escala.json
```

Imprime só o JSON do `CONTRATO.md` (`[]` quando não há problema). Para a loja do sistema (L004) usa o cadastro, com
regime, folgas fixas e afastamentos; para outra loja, usa a planilha de `dados/`.

| `tipo` | Quando aparece |
| --- | --- |
| `folgas_semana` | Semana inteira disponível com dias de trabalho diferentes do regime (5 no 5x2, 4 no 4x3) |
| `dias_seguidos` | O 6º dia seguido de trabalho, inclusive na virada da semana (um item por sequência) |
| `domingo_no_mes` | Trabalha todos os domingos do período |
| `cobertura_minima` | Dia com menos gente do que o mínimo da loja |
| `indisponivel` | Escalado em férias, afastamento, antes da admissão ou depois do desligamento |
| `folga_fixa` | Escalado no dia da folga fixa |
| `sem_acompanhamento` | Quem precisa de alguém experiente (o Lucas) trabalha sem ninguém experiente no dia |
| `colaborador_desconhecido` | Código que não está no cadastro |
| `fora_do_periodo` | Data da escala fora do período |

Como no briefing, um dia indisponível conta como dia sem trabalho nas regras 1 a 3. Quem está escalado num dia em
que não pode trabalhar também não conta para a cobertura mínima.

Na primeira execução, o cadastro é importado de `dados/colaboradores.csv` para `cadastro/colaboradores.json`,
já com as datas normalizadas, sem o Kaique duplicado e com as folgas fixas pedidas (Kaique segunda, Tatiane terça,
Bianca sábado). Depois disso, o sistema usa `cadastro/colaboradores.json`. Para reimportar, apague esse arquivo.

### Testes

```text
python -m unittest discover tests
```

Testam a leitura da planilha, a disponibilidade de cada pessoa e o cadastro, e conferem `saida/escala.json` contra
as regras 1 a 5 do briefing, as folgas fixas e o Lucas nunca sozinho. `tests/test_verificar.py` testa cada tipo de
ponto de atenção com escalas montadas para quebrar uma regra só, os casos de borda (virada da semana, dia
indisponível no meio de uma sequência, 4x3, semana incompleta) e o `verificar.cmd` de ponta a ponta. `tests/test_sugerir.py` confere, com o verificador como juiz, que a sugestão
para a L004 não tem nenhum ponto de atenção (em várias sementes), que é a mesma para a mesma semente, que o Otávio
trabalha 4 dias e a Paula os 5 da semana em que entra, e que, num caso impossível, só sobra falta de cobertura.
