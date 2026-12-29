# Capital de giro semanal: Macesy e ESY

Este relatório puxa dados da Omie **só para leitura** e alimenta o painel "Capital de giro semanal — Macesy e ESY" (artefato `4954677f-2c16-4989-b578-e5cad5d3bb23`). Ele é atualizado toda segunda-feira às 8h (horário de Brasília).

O repositório guarda apenas código. Nenhum dado financeiro fica aqui.

## Regras fixas

- Use somente `omie_listar_apps`, `omie_buscar_operacao`, `omie_descrever_operacao`, `omie_consultar` e `omie_consultar_em_varias`.
- Nunca use `omie_executar` nem `omie_executar_em_varias`.
- As empresas são Macesy e ESY (app_hash em `omie_listar_apps`). A empresa Villas fica fora.
- A Omie não aceita duas chamadas da mesma operação na mesma empresa ao mesmo tempo. Faça essas chamadas uma depois da outra.
- Chame `omie_consultar_em_varias` com as duas empresas e páginas de 100 registros. Assim a resposta é gravada em arquivo e não ocupa o contexto.

## 1. Extração

Defina `OMIE_DIR` (por exemplo `$PWD/.omie`) e grave cada resposta, como veio, em `$OMIE_DIR/raw/`.

| Arquivo | Operação | Parâmetros |
|---|---|---|
| `saldo.json` | `financas/resumo:ObterResumoFinancas` | data de hoje. Grave **apenas** `{"Macesy": vTotal, "ESY": vTotal}`, tirado de `contaCorrente.vTotal`. O array `fluxoCaixa` não é usado. |
| `cp_p1.json`, `cp_p2.json`, … | `financas/contapagar:ListarContasPagar` | `filtrar_por_status: "EMABERTO"`, `registros_por_pagina: 100`, `ordenar_por: "DATA_VENCIMENTO"`. Percorra todas as páginas. |
| `cr_p1.json`, … | `financas/contareceber:ListarContasReceber` | mesmos filtros de contas a pagar. |
| `cc_p1.json`, `cc_p2.json`, … | `financas/mf:ListarMovimentos` | `cTpLancamento: "CC"`, `cExibirDepartamentos: "S"` (sem ele, o quadro por centro de custo sai vazio), `dDtPagtoDe` = segunda-feira de 13 semanas atrás, `dDtPagtoAte` = ontem, `nRegPorPagina: 100`. Percorra todas as páginas. |
| `dre_AAAA-MM.json` | `financas/dre:ListarDRE` | `cTipoData: "1"`, `cCmcRemessas: "não"`, `cCmcProdutos: "não"`. Um arquivo por mês, para os 4 meses mais recentes, com o mês corrente incluído. |
| `categorias.json` | `geral/categorias:ListarCategorias` | todas as páginas. |
| `ref_extra.json` | `geral/departamentos:ListarDepartamentos` | formato `{"departamentos": {empresa: {codigo: nome}}, "categorias_extra": {empresa: {codigo: nome}}, "cod2cnpj": {"Macesy": {codigo_cliente: cnpj}}}`. `categorias_extra` recebe as categorias que faltam em `ListarCategorias`. `cod2cnpj` é opcional e dá nome a clientes que não aparecem no DRE. |

Dois arquivos de entrada não vêm da Omie e ficam só em `$OMIE_DIR/raw/` (nunca no repositório):

- `socios.json`: `{"Macesy": {"adiavel_90d": [codigo_fornecedor], "nao_adiavel": [codigo_fornecedor]}}`. Diz de qual sócio os dividendos podem ser adiados por 90 dias.
- `emprestimos.json`: empréstimos novos que ainda não têm parcelas cadastradas na Omie. Formato: `[{"empresa", "valor", "data", "taxa_am", "tr_am", "carencia_meses", "juros_carencia": "pagos" ou "capitalizados"}]`. Com `"pagos"`, os juros mensais da carência entram como saída no dia do mês da contratação. Retire o item quando as parcelas forem cadastradas na Omie, para não contar duas vezes.
- `pipeline_esy.json`: `{"atualizado_zoho": "AAAA-MM-DD", "negocios": [{"id", "nome", "valor", "fechamento", "classe", "cond", "parceiro", "empresa"}]}`. É montado a partir do Zoho CRM (passo 1b).

### 1b. Pipeline no Zoho CRM (só leitura)

Use somente consultas (`executeCOQLQuery`, `getRecords`, `getRelatedRecords`, `searchRecords`). Nunca crie, altere ou apague registros.

1. Para cada negócio de `pipeline_esy.json`, leia de novo `Deal_Name, Amount, Stage, Closing_Date, Probability, Account_Name.Account_Name` com COQL (`where id in (...)`). Atualize `valor` e `fechamento`.
2. Retire os negócios em `Closed Won`, porque eles passam a aparecer nas contas a receber da Omie. Retire também os negócios em `Closed Lost`.
3. Procure nas notas dos negócios novas condições marcadas como PROVÁVEL ou POSSÍVEL e acrescente esses negócios.
4. Valores de `cond`: `50/50` (50% na confirmação e 50% 14 dias após o treinamento), `50%c+7/50%+14`, `100%+14`, `100%+30`, `100%+45`.
5. `empresa` é ESY para os negócios do parceiro principal. Os demais também ficam como ESY até o financeiro confirmar quem fatura.

Cada arquivo de lista precisa ter o formato de `omie_consultar_em_varias`: `{"resultados": [{"empresa", "ok", "resposta"}]}`.

Quando uma página falhar numa empresa (`ok: false`), repita a chamada só para essa página. Os registros repetidos são descartados pela chave (empresa, nCodMovCC, nCodTitulo, nCodBaixa).

## 2. Cálculo

```bash
export OMIE_DIR=$PWD/.omie          # OMIE_HOJE=AAAA-MM-DD opcional; o padrão é hoje
python3 analise.py && python3 cenarios.py && python3 export.py
```

O resultado são 10 arquivos em `$OMIE_DIR/out/`: kpis, fluxo, pagar_faixas, receber, pontualidade, dre, despesas_cat, despesas_cc, pipeline e adiamento. Cada um tem o formato `{rows, meta}`, e o `meta` traz o código que gerou o arquivo.

Premissas, definidas em `cenarios.py`:

- A reserva mínima é de 4 semanas da saída média realizada.
- Cenário base: nas semanas 1 a 7, entram os recebimentos cadastrados. Da semana 8 em diante, entram 85% da entrada média semanal das últimas 13 semanas.
- Cenário de estresse: conta só o que está cadastrado na Omie.
- Adiando o sócio: os dividendos do sócio que pode adiar nas 13 semanas saem do horizonte (90 dias). A tabela de adiamento mostra os meses em que eles voltam.
- Pipeline (ESY): os PROVÁVEIS entram somados aos recebimentos cadastrados; os POSSÍVEIS entram só no cenário otimista. Data de recebimento = fechamento + 14 dias até o treinamento + prazo. Negócios com fechamento vencido no CRM ficam fora.
- O consolidado supõe que o caixa circula entre as empresas por mútuo.
- Ficam fora das entradas operacionais as transferências (TRAP/TRAR) e os empréstimos.

## 3. Publicação no painel

1. Envie os 10 arquivos de `out/` com `upload_asset` para o artefato `4954677f-2c16-4989-b578-e5cad5d3bb23`. Use o nome `<id>.json`.
2. Para cada `datasets/<id>`:
   - leia o documento com `db_get` para obter a `version`;
   - faça `db_write` com `op: "update"` e `ifVersion` igual a essa version;
   - envie `source.url` com a nova URL `/_blob/...` e `updated: {at: <agora em ISO com Z>, by: "Claude (Omie, só leitura)"}`.
3. Não altere `files/index.html`. A página fica em `pagina.html`, só como referência.

## 4. Resumo da semana

Ao terminar, escreva um resumo de 3 a 5 linhas, comparando com a semana anterior:

- necessidade de capital de giro nos cenários base, estresse e "adiando sócio + prováveis";
- negócios do CRM que mudaram de data ou de etapa, e os que têm fechamento vencido;
- menor saldo projetado e a semana em que ele ocorre;
- títulos a receber vencidos;
- qualquer mudança relevante.
