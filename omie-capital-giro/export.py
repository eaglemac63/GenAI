import json,os,glob,datetime as dt
B=os.environ.get('OMIE_DIR','.omie')
SC=os.path.dirname(os.path.abspath(__file__))
R=json.load(open(B+'/resumo.json')); C=json.load(open(B+'/cenarios.json'))
br=lambda s: dt.date.fromisoformat(str(s)[:10]).strftime('%d/%m/%Y')
REAL_DE=br(R['real_semanas'][0]); REAL_ATE=br(R['gerado_em'])
MN=['Jan','Fev','Mar','Abr','Mai','Jun','Jul','Ago','Set','Out','Nov','Dez']
meses_ok=sorted({f[-12:-5] for f in glob.glob(B+'/raw/dre_*.json')})
code=[{'label':n,'value':open(SC+'/'+n).read(),'type':'code','lang':'python'} for n in ('analise.py','cenarios.py','export.py')]
src=[{'label':'Fonte','value':'Omie (conector Omie, só leitura): ObterResumoFinancas, ListarContasPagar/Receber (em aberto), ListarMovimentos (baixas de '+REAL_DE+' a '+REAL_ATE+'), ListarDRE (últimos meses), ListarCategorias, ListarDepartamentos'},
     {'label':'Extraído em','value':R['gerado_em']}]
O=B+'/out'; os.makedirs(O,exist_ok=True)
def w(name,rows,extra=[]): json.dump({'rows':rows,'meta':src+extra+code},open(f'{O}/{name}.json','w'),ensure_ascii=False)
E=('Macesy','ESY')
# KPIs
k=[]
for e in E:
    c=C[e]; real=R['real'][e]
    ent=sum(s['ent'] for s in real); sai=sum(s['sai'] for s in real)
    k.append(dict(empresa=e,saldo_hoje=R['saldo'][e],emprestimos_dez=R['emprestimos_dez'][e],
      entradas_13s=round(ent),saidas_13s=round(sai),resultado_caixa_13s=round(ent-sai),queima_semanal=round((ent-sai)/13),
      reserva=c['reserva'],min_saldo_base=c['cen']['base']['min_saldo'],semana_min_base=c['cen']['base']['semana_min'],
      necessidade_base=c['cen']['base']['necessidade'],min_saldo_estresse=c['cen']['estresse']['min_saldo'],
      necessidade_estresse=c['cen']['estresse']['necessidade'],dividendos_13s=c['dividendos_13s'],juros_emprestimos_13s=c['juros_emprestimos_13s'],
      necessidade_base_sem_div=c['cen']['base_sem_dividendos']['necessidade'],
      dividendos_adiaveis_13s=c['dividendos_adiaveis_13s'],necessidade_adiando_socio=c['cen']['base_adiando_socio']['necessidade'],
      pipeline_provavel_13s=c['pipeline_provavel_13s'],pipeline_possivel_13s=c['pipeline_possivel_13s'],
      necessidade_provaveis=c['cen']['cadastrado_provaveis']['necessidade'],necessidade_adiando_provaveis=c['cen']['adiando_socio_provaveis']['necessidade'],
      necessidade_com_possiveis=c['cen']['cadastrado_provaveis_possiveis']['necessidade']))
t={'empresa':'Consolidado'}
for f in k[0]:
    if f not in('empresa','semana_min_base'): t[f]=sum(x[f] for x in k)
t['min_saldo_base']=C['consolidado']['base']['min_saldo']; t['min_saldo_estresse']=C['consolidado']['estresse']['min_saldo']
for f_,n_ in (('necessidade_base','base'),('necessidade_estresse','estresse'),('necessidade_base_sem_div','base_sem_dividendos'),
    ('necessidade_adiando_socio','base_adiando_socio'),('necessidade_provaveis','cadastrado_provaveis'),
    ('necessidade_adiando_provaveis','adiando_socio_provaveis'),('necessidade_com_possiveis','cadastrado_provaveis_possiveis')):
    t[f_]=C['consolidado'][n_]['necessidade']
i=min(range(13),key=lambda w:C['consolidado']['base']['serie'][w]); t['semana_min_base']=R['proj_semanas'][i]
k.append(t)
w('kpis',k,[{'label':'Premissas','value':f"Reserva mínima = {C['params']['reserva_semanas']} semanas da saída média realizada. Cenário base: recebimentos cadastrados nas semanas 1–{C['params']['reg_weeks']}; depois {int(C['params']['haircut']*100)}% da entrada média semanal das últimas 13 semanas, com os custos variáveis não cadastrados (diferença entre saída média realizada e pagamentos cadastrados). Estresse: só o que está cadastrado na Omie. Adiamento: as parcelas de dividendos do sócio que pode adiar saem do horizonte ({C['params']['adia_dias']} dias). Juros dos empréstimos novos na carência (raw/emprestimos.json) entram como saída mensal. Pipeline (só ESY, Zoho CRM): negócios PROVÁVEIS somados aos recebimentos cadastrados; POSSÍVEIS só no cenário otimista; data de recebimento = fechamento + {C['params']['treino_apos_fechamento']} dias de treinamento + prazo combinado; negócios com fechamento já vencido no CRM ficam fora. O consolidado supõe que o caixa pode circular entre as duas empresas."}])
# fluxo semanal
f=[]
for e in E:
    for i,s in enumerate(R['real'][e]):
        f.append(dict(empresa=e,tipo='Realizado',semana=R['real_semanas'][i],entradas=round(s['ent']),saidas=round(s['sai']),emprestimos=round(s['ent_emp'])))
    for i in range(13):
        cc=C[e]['cen']; b=cc['base']['serie'][i]; st=cc['estresse']['serie'][i]
        f.append(dict(empresa=e,tipo='Projetado',semana=R['proj_semanas'][i],entradas=b['rec'],saidas=b['pag'],saldo_base=b['saldo'],
           entradas_cadastradas=st['rec'],saidas_cadastradas=st['pag'],saldo_estresse=st['saldo'],
           saldo_adiando_socio=cc['base_adiando_socio']['serie'][i]['saldo'],saldo_provaveis=cc['cadastrado_provaveis']['serie'][i]['saldo'],
           saldo_adiando_provaveis=cc['adiando_socio_provaveis']['serie'][i]['saldo']))
for i in range(13):
    cc=C['consolidado']
    f.append(dict(empresa='Consolidado',tipo='Projetado',semana=R['proj_semanas'][i],saldo_base=cc['base']['serie'][i],saldo_estresse=cc['estresse']['serie'][i],
       saldo_adiando_socio=cc['base_adiando_socio']['serie'][i],saldo_provaveis=cc['cadastrado_provaveis']['serie'][i],saldo_adiando_provaveis=cc['adiando_socio_provaveis']['serie'][i]))
w('fluxo',f)
w('pagar_faixas',[dict(empresa=a,faixa=b[2:],ordem=int(b[0]),valor=v) for a,b,v in R['pagar_faixas']])
w('receber',[dict(empresa=x['e'],cliente=x['cliente'],documento=x['doc'],vencimento=x['venc'],valor=x['valor'],dias_atraso=x['dias_atraso'],situacao=x['st'].title()) for x in R['receber_aberto']])
w('pontualidade',[dict(empresa=a,cliente=b,titulos=n,recebido=v,atraso_medio_dias=d,pagos_com_atraso=at) for a,b,n,v,d,at in R['pontualidade']])
# DRE gerencial
ordem=[('Receita bruta',['01. Receita Bruta de Vendas','01. Outras Receitas']),('Custos dos serviços e impostos',['02. Custo dos Serviços Prestados','02. Impostos']),
 ('Despesas com pessoal',['01. Despesas com Pessoal']),('Despesas administrativas (líquidas de recuperações)',['02. Despesas Administrativas','10. Recuperação de Despesas Fixas','02. Recuperação de Despesas Variáveis']),
 ('Despesas financeiras',['03. Despesas Financeiras']),('Receitas financeiras',['02. Receitas Financeiras']),('Investimentos',['01. Ativos','02. Serviços'])]
meses={m:MN[int(m[5:])-1]+'/'+m[2:4]+(' (parcial)' if m==str(R['gerado_em'])[:7] else '') for m in meses_ok}
d=[]
for e in E:
    for m,ml in meses.items():
        t=R['dre'][f'{e}|{m}']; vals={}
        for n,ks in ordem: vals[n]=round(sum(t.get(x,0) for x in ks),2)
        rb=vals['Receita bruta']; lb=rb+vals['Custos dos serviços e impostos']
        op=lb+vals['Despesas com pessoal']+vals['Despesas administrativas (líquidas de recuperações)']
        res=op+vals['Despesas financeiras']+vals['Receitas financeiras']+vals['Investimentos']
        row=dict(empresa=e,mes=ml,ordem_mes=m,receita_bruta=rb,custos=vals['Custos dos serviços e impostos'],lucro_bruto=round(lb,2),
          pessoal=vals['Despesas com pessoal'],administrativas=vals['Despesas administrativas (líquidas de recuperações)'],resultado_operacional=round(op,2),
          financeiro_liquido=round(vals['Despesas financeiras']+vals['Receitas financeiras'],2),investimentos=vals['Investimentos'],resultado=round(res,2),
          emprestimos_captados=t.get('Empréstimos captados (financiamento, fora do resultado)',0),margem_bruta=round(lb/rb,4) if rb else None)
        d.append(row)
w('dre',d,[{'label':'Critério','value':'DRE da Omie por data de emissão. Empréstimos bancários lançados como "Outras Receitas" foram retirados do resultado e aparecem à parte. O mês corrente é parcial.'}])
w('despesas_cat',[dict(empresa=a,categoria=b,valor=v) for a,b,v in R['desp_cat']],[{'label':'Período','value':'Pagamentos baixados de '+REAL_DE+' a '+REAL_ATE+' (13 semanas), sem transferências entre contas'}])
w('despesas_cc',[dict(empresa=a,centro_custo=b,valor=round(v)) for a,b,v in R['desp_cc']],[{'label':'Período','value':'Pagamentos baixados de '+REAL_DE+' a '+REAL_ATE+', rateados conforme a distribuição por departamento da Omie'}])
zsrc=[{'label':'Fonte','value':'Zoho CRM (só leitura): negócios com condição de pagamento revisada pelo comercial, classificados como PROVÁVEL (quase certo) ou POSSÍVEL (a validar)'}]
json.dump({'rows':C['pipeline'],'meta':zsrc+code},open(f'{O}/pipeline.json','w'),ensure_ascii=False)
ad=[dict(tipo='Parcela adiada',mes=a['original'][:7],data_original=a['original'],nova_data=a['nova'],valor=round(a['valor'],2)) for a in C['adiamento']['parcelas']]
ad+=[dict(tipo='Mês após o horizonte',mes=x['mes'],parcela_normal=round(x['normal'],2),parcela_adiada=round(x['adiado'],2),valor=x['total']) for x in C['adiamento']['apos_horizonte']]
w('adiamento',ad,[{'label':'Critério','value':f"Dividendos da Macesy do sócio que pode adiar, deslocados {C['params']['adia_dias']} dias. Os meses após o horizonte somam a parcela normal e a adiada; só aparecem os meses com parcelas já cadastradas na Omie."}])
for n in sorted(os.listdir(O)): print(n, os.path.getsize(O+'/'+n))
print(json.dumps(k[-1]))
print([ (x['empresa'],x['mes'],x['receita_bruta'],x['lucro_bruto'],x['resultado']) for x in d])
