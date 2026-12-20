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
| `cc_p1.json`, `cc_p2.json`, … | `financas/mf:ListarMovimentos` | `cTpLancamento: "CC"`, `dDtPagtoDe` = segunda-feira de 13 semanas atrás, `dDtPagtoAte` = ontem, `nRegPorPagina: 100`. Percorra todas as páginas. |
| `dre_AAAA-MM.json` | `financas/dre:ListarDRE` | `cTipoData: "1"`, `cCmcRemessas: "não"`, `cCmcProdutos: "não"`. Um arquivo por mês, para os 4 meses mais recentes, com o mês corrente incluído. |
| `categorias.json` | `geral/categorias:ListarCategorias` | todas as páginas. |
| `ref_extra.json` | `geral/departamentos:ListarDepartamentos` | formato `{"departamentos": {empresa: {codigo: nome}}, "categorias_extra": {empresa: {codigo: nome}}, "cod2cnpj": {"Macesy": {codigo_cliente: cnpj}}}`. `categorias_extra` recebe as categorias que faltam em `ListarCategorias`. `cod2cnpj` é opcional e dá nome a clientes que não aparecem no DRE. |

Cada arquivo de lista precisa ter o formato de `omie_consultar_em_varias`: `{"resultados": [{"empresa", "ok", "resposta"}]}`.

Quando uma página falhar numa empresa (`ok: false`), repita a chamada só para essa página. Os registros repetidos são descartados pela chave (empresa, nCodMovCC, nCodTitulo, nCodBaixa).

## 2. Cálculo

```bash
export OMIE_DIR=$PWD/.omie          # OMIE_HOJE=AAAA-MM-DD opcional; o padrão é hoje
python3 analise.py && python3 cenarios.py && python3 export.py
```

O resultado são 8 arquivos em `$OMIE_DIR/out/`: kpis, fluxo, pagar_faixas, receber, pontualidade, dre, despesas_cat e despesas_cc. Cada um tem o formato `{rows, meta}`, e o `meta` traz o código que gerou o arquivo.

Premissas, definidas em `cenarios.py`:

- A reserva mínima é de 2 semanas da saída média realizada.
- Cenário base: nas semanas 1 a 7, entram os recebimentos cadastrados. Da semana 8 em diante, entram 85% da entrada média semanal das últimas 13 semanas.
- Cenário de estresse: conta só o que está cadastrado na Omie.
- Ficam fora das entradas operacionais as transferências (TRAP/TRAR) e os empréstimos.

## 3. Publicação no painel

1. Envie os 8 arquivos de `out/` com `upload_asset` para o artefato `4954677f-2c16-4989-b578-e5cad5d3bb23`. Use o nome `<id>.json`.
2. Para cada `datasets/<id>`:
   - leia o documento com `db_get` para obter a `version`;
   - faça `db_write` com `op: "update"` e `ifVersion` igual a essa version;
   - envie `source.url` com a nova URL `/_blob/...` e `updated: {at: <agora em ISO com Z>, by: "Claude (Omie, só leitura)"}`.
3. Não altere `files/index.html`. A página fica em `pagina.html`, só como referência.

## 4. Resumo da semana

Ao terminar, escreva um resumo de 3 a 5 linhas, comparando com a semana anterior:

- necessidade de capital de giro, no cenário base e no de estresse;
- menor saldo projetado e a semana em que ele ocorre;
- títulos a receber vencidos;
- qualquer mudança relevante.
