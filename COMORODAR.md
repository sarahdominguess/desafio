# Como rodar o sistema

Guia detalhado. O resumo está no [README](README.md#como-rodar-o-sistema).

## 1. O que precisa

- **Python 3**, sem instalar nenhuma dependência: o sistema usa só a biblioteca padrão. Foi testado com o Python 3.14.
- Um navegador.
- Windows, para o `verificar.cmd`. O resto (servidor, sugestão e testes) roda em qualquer sistema com Python.

Para conferir se o Python está instalado:

```text
python --version
```

## 2. Subir o sistema

1. Abra o terminal na pasta raiz do repositório (onde está este arquivo).
2. Rode:

   ```text
   python app/servidor.py
   ```

3. Abra <http://localhost:8000> no navegador.
4. Para parar, volte ao terminal e aperte `Ctrl+C`.

Para usar outra porta (por exemplo, se a 8000 estiver ocupada):

```text
python app/servidor.py 8080
```

O servidor só aceita conexões do próprio computador (`127.0.0.1`).

## 3. Fluxo de uso sugerido

1. Na aba **Colaboradores**, confira quem está cadastrado e as restrições de cada pessoa.
2. Se precisar, cadastre ou edite alguém na aba **Cadastrar** (folga fixa, regime 4x3, atestado etc.).
3. Na aba **Grade da escala**, clique em **Sugerir folgas** para o sistema montar a escala.
4. Ajuste o que quiser clicando nas células e acompanhe o painel **Pontos de atenção**.
5. Clique em **Salvar escala**. A escala vai para `saida/escala.json`.
6. Se quiser, confira pela linha de comando: `verificar.cmd saida\escala.json`.

## 4. As telas

### Colaboradores

A lista de quem está cadastrado. Para cada pessoa mostra:

- código, nome, cargo, admissão e desligamento;
- as restrições: folga fixa, férias, regime 4x3, afastamentos e "precisa de alguém experiente";
- quantos dias ela trabalha em cada semana da escala em edição (S1 a S4);
- os dias de folga no período.

Em cada linha, **Editar** abre a aba Cadastrar já preenchida e **Remover** apaga a pessoa do cadastro e da escala
salva (pede confirmação). O botão **Cadastrar colaborador** abre o formulário vazio.

### Cadastrar

O formulário para cadastrar ou editar um colaborador:

| Campo | Observação |
| --- | --- |
| Código | Obrigatório. Não muda depois de cadastrado (é o código usado na escala) |
| Nome | Obrigatório |
| Cargo | Vendedor(a) ou gerente |
| Admissão | Obrigatória. Antes dela a pessoa não pode ser escalada |
| Desligamento | O último dia de trabalho. Depois dele a pessoa não pode ser escalada |
| Folga fixa | Um dia da semana em que a pessoa nunca é escalada |
| Regime | 5x2 (5 dias por semana) ou 4x3 (4 dias por semana) |
| Não pode ficar sem alguém experiente | A pessoa nunca fica na loja só com quem também tem essa marcação |
| Anotação do gerente | Texto livre |
| Afastamentos | Atestado, licença etc.: de uma data até outra, com o motivo. Pode ter vários |

**Salvar** valida os dados e volta para a lista. **Cancelar** volta sem salvar. Os erros aparecem embaixo do
formulário (por exemplo, desligamento antes da admissão).

### Grade da escala

Uma linha por colaborador e uma coluna por dia, de 01/03/2027 a 28/03/2027, separadas por semana.

| Célula | Significado |
| --- | --- |
| **T** | Trabalha. Clique para virar folga |
| **F** | Folga. Clique para virar trabalho |
| **FX** | Folga fixa (bloqueada) |
| **FÉR** | Férias (bloqueada) |
| **AF** | Afastamento, como atestado (bloqueada). Passe o mouse para ver o motivo |
| **—** | Antes da admissão ou depois do desligamento (bloqueada) |

A última linha mostra quantas pessoas trabalham no dia e o mínimo da loja (por exemplo, `7/8`).

Botões:

- **Sugerir folgas:** monta a escala do período inteiro respeitando as regras e põe na grade, **sem salvar**. Cada
  clique mostra outra opção. Se houver alterações não salvas, pede confirmação antes de substituir.
- **Salvar escala:** grava em `saida/escala.json`, no formato do `CONTRATO.md`. Se a escala tiver pontos de atenção,
  pede confirmação (são avisos, não bloqueios).
- **Descartar alterações:** volta para a última escala salva.

O painel **Pontos de atenção** mostra o que a escala em edição quebra, atualizado a cada clique: um resumo por tipo
e uma mensagem por problema. Na grade, a célula com problema fica com borda vermelha, o total do dia fica vermelho
quando está abaixo da cobertura mínima e o nome da pessoa mostra quantos pontos ela tem.

## 5. Linha de comando

### Pontos de atenção: `verificar.cmd`

```text
verificar.cmd saida\escala.json
```

No PowerShell, use `.\verificar.cmd saida\escala.json`.

Imprime só o JSON do `CONTRATO.md` (`[]` quando não há problema). Lê a loja indicada no campo `loja` da escala: para
a loja do sistema (L004) usa o cadastro, com regime, folgas fixas e afastamentos; para outra loja, usa a planilha
de `dados/`. O mesmo verificador alimenta o painel da grade. Sem o `.cmd`, o equivalente é
`python app/verificar.py saida/escala.json`.

| `tipo` | Regra | Quando aparece |
| --- | --- | --- |
| `folgas_semana` | 1 | Semana inteira disponível com dias de trabalho diferentes do regime (5 no 5x2, 4 no 4x3) |
| `dias_seguidos` | 2 | O 6º dia seguido de trabalho, inclusive na virada da semana (um item por sequência) |
| `domingo_no_mes` | 3 | Trabalha todos os domingos do período |
| `cobertura_minima` | 4 | Dia com menos gente do que o mínimo da loja |
| `indisponivel` | 5 | Escalado em férias, afastamento, antes da admissão ou depois do desligamento |
| `folga_fixa` | extra | Escalado no dia da folga fixa |
| `sem_acompanhamento` | extra | Quem precisa de alguém experiente (o Lucas) trabalha sem ninguém experiente no dia |
| `colaborador_desconhecido` | extra | Código que não está no cadastro |
| `fora_do_periodo` | extra | Data da escala fora do período |

Como no briefing, um dia indisponível conta como dia sem trabalho nas regras 1 a 3. Quem está escalado num dia em
que não pode trabalhar também não conta para a cobertura mínima.

### Folgas automáticas: `app/sugerir.py`

```text
python app/sugerir.py            (imprime a escala sugerida)
python app/sugerir.py --salvar   (grava em saida/escala.json)
```

Como funciona:

- A sugestão é uma busca local (simulated annealing) em Python puro.
- Para cada pessoa e semana, só entram os dias em que ela pode trabalhar: fora de férias, afastamento, folga fixa,
  antes da admissão e depois do desligamento.
- Na semana em que a pessoa está disponível todos os dias, ela trabalha exatamente o regime (5 no 5x2, 4 no 4x3).
  Na semana incompleta, trabalha no máximo o regime.
- A busca troca dias de trabalho e de folga até zerar os pontos de atenção: cobertura, mais de 5 dias seguidos,
  domingo livre e o Lucas sem alguém experiente.
- Para os dados da L004, costuma levar de 0,2 a 1,5 segundo.
- Se não conseguir zerar (por exemplo, gente de menos para a cobertura), devolve a melhor escala que achou e o painel
  mostra o que sobrou.

## 6. Onde ficam os dados

| Arquivo | O que é |
| --- | --- |
| `dados/*.csv` | A planilha do gerente: lojas, colaboradores, cobertura mínima e férias. Só leitura |
| `cadastro/colaboradores.json` | O cadastro que o sistema usa e que a tela edita |
| `saida/escala.json` | A escala salva, no formato do `CONTRATO.md` |

Na primeira execução, o cadastro é importado de `dados/colaboradores.csv` para `cadastro/colaboradores.json`, já com
as datas normalizadas, sem o Kaique duplicado e com as folgas fixas pedidas (Kaique segunda, Tatiane terça, Bianca
sábado). Depois disso, o sistema usa `cadastro/colaboradores.json`. Para reimportar da planilha, apague esse arquivo
(perde as edições feitas pela tela, como o Otávio e o atestado da Sabrina).

As férias sempre vêm de `dados/ferias.csv`, e a cobertura mínima de `dados/cobertura_minima.csv`.

## 7. Testes

```text
python -m unittest discover tests
```

Os testes que cadastram, editam ou salvam usam uma pasta temporária, então não mexem no cadastro nem na escala de
verdade. Os outros só leem `cadastro/colaboradores.json` e `saida/escala.json` (o cadastro é criado a partir da
planilha se ainda não existir).

| Arquivo | O que testa |
| --- | --- |
| `tests/test_dados.py` | Leitura da planilha (datas nos dois formatos, Kaique duplicado, cargo), disponibilidade de cada pessoa, cadastro, regime e afastamentos, e confere `saida/escala.json` contra as regras 1 a 5, as folgas fixas e o Lucas nunca sozinho |
| `tests/test_verificar.py` | Cada tipo de ponto de atenção com escalas montadas para quebrar uma regra só, os casos de borda (virada da semana, dia indisponível no meio de uma sequência, 4x3, semana incompleta) e o `verificar.cmd` de ponta a ponta |
| `tests/test_sugerir.py` | Com o verificador como juiz: a sugestão para a L004 sem nenhum ponto de atenção (em várias sementes), a mesma escala para a mesma semente, o Otávio com 4 dias e a Paula com os 5 da semana em que entra, e, num caso impossível, só falta de cobertura |

Para rodar um arquivo só: `python -m unittest tests.test_verificar`.

## 8. Problemas comuns

| Problema | O que fazer |
| --- | --- |
| `python` não é reconhecido | Tente `py` no lugar de `python`, ou instale o Python 3 |
| A porta 8000 está em uso | Rode `python app/servidor.py 8080` e abra <http://localhost:8080> |
| `verificar.cmd` não é reconhecido no PowerShell | Use `.\verificar.cmd saida\escala.json` |
| A tela não mostra uma mudança feita direto no arquivo | Recarregue a página (F5) |
| Quero voltar o cadastro para o da planilha | Apague `cadastro/colaboradores.json` e reinicie o servidor |
