import json,os,datetime as dt
BASE=os.environ.get('OMIE_DIR','.omie')
R=json.load(open(BASE+'/resumo.json'))
NP=13; HAIR=0.85; REG_WEEKS=7; RES_WEEKS=4
ADIA_DIAS=90; TREINO_APOS_FECH=14   # dias entre o fechamento (agenda confirmada) e o treinamento
W0=dt.date.fromisoformat(R['proj_semanas'][0]); HOJE=dt.date.fromisoformat(R['gerado_em'][:10])
wk=lambda d:(d-W0).days//7
E=('Macesy','ESY')
# ---- sócios: dividendos que podem ser adiados (raw/socios.json, opcional) ----
try: soc=json.load(open(BASE+'/raw/socios.json'))
except FileNotFoundError: soc={}
adiavel={e:set(soc.get(e,{}).get('adiavel_90d',[])) for e in E}
div_w={e:[0.0]*NP for e in E}; adia_w={e:[0.0]*NP for e in E}; adiados=[]
for e,f,d,v in R['dividendos']:
    d=dt.date.fromisoformat(d); w=wk(d)
    if w<NP: div_w[e][w]+=v
    if f in adiavel[e] and w<NP:
        adia_w[e][w]+=v; adiados.append(dict(empresa=e,original=str(d),nova=str(d+dt.timedelta(ADIA_DIAS)),valor=v))
# efeito do adiamento depois do horizonte: mês a mês, parcelas normais + adiadas do sócio
pos={}
for e,f,d,v in R['dividendos']:
    if f in adiavel[e] and wk(dt.date.fromisoformat(d))>=NP:
        m=d[:7]; pos.setdefault(m,{'normal':0,'adiado':0}); pos[m]['normal']+=v
for a in adiados:
    m=a['nova'][:7]; pos.setdefault(m,{'normal':0,'adiado':0}); pos[m]['adiado']+=a['valor']
# ---- pipeline do CRM (raw/pipeline_esy.json, opcional) ----
# ---- empréstimos novos sem parcelas cadastradas na Omie (raw/emprestimos.json, opcional) ----
# [{"empresa","valor","data","taxa_am","tr_am","carencia_meses","juros_carencia":"pagos"|"capitalizados"}]
try: emps=json.load(open(BASE+'/raw/emprestimos.json'))
except FileNotFoundError: emps=[]
juros_w={e:[0.0]*NP for e in E}
for x in emps:
    if x.get('juros_carencia','pagos')!='pagos': continue
    d0=dt.date.fromisoformat(x['data']); j=x['valor']*(x['taxa_am']+x.get('tr_am',0))
    for k in range(1,x['carencia_meses']+1):
        m=d0.month-1+k; d=d0.replace(year=d0.year+m//12,month=m%12+1)
        w=wk(d)
        if 0<=w<NP: juros_w[x['empresa']][w]+=j
try: pipe=json.load(open(BASE+'/raw/pipeline_esy.json'))['negocios']
except FileNotFoundError: pipe=[]
def parcelas(n):
    """Datas e valores de recebimento conforme a condição combinada."""
    conf=dt.date.fromisoformat(n['fechamento']); tr=conf+dt.timedelta(TREINO_APOS_FECH); v=n['valor']; c=n['cond']
    if c=='50/50': return [(conf,v/2),(tr+dt.timedelta(14),v/2)]
    if c.startswith('50%c+7'): return [(conf+dt.timedelta(7),v/2),(tr+dt.timedelta(14),v/2)]
    dias=int(c.split('+')[1]); return [(tr+dt.timedelta(dias),v)]
pipe_w={c:{e:[0.0]*NP for e in E} for c in ('PROVAVEL','POSSIVEL')}; pipe_rows=[]
for n in pipe:
    venc=dt.date.fromisoformat(n['fechamento'])<HOJE   # fechamento já passou: data desatualizada no CRM
    cl='PROVAVEL' if n['classe']=='PROVAVEL' else 'POSSIVEL'
    for d,v in parcelas(n):
        w=wk(d); dentro=(not venc) and 0<=w<NP
        if dentro: pipe_w[cl][n['empresa']][w]+=v
        pipe_rows.append(dict(negocio=n['nome'],empresa=n['empresa'],classe=n['classe'].title().replace('Provavel','Provável').replace('Possivel','Possível'),
            via_parceiro=n.get('parceiro',n.get('compwire')),valor_total=n['valor'],fechamento=n['fechamento'],condicao=n['cond'],recebimento=str(d),valor=round(v),
            no_horizonte='Sim' if dentro else ('Não: fechamento vencido no CRM' if venc else 'Não: após 13 semanas')))
# ---- cenários ----
res={}
for e in E:
    rl=R['real'][e]; n=len(rl)
    avg_in=sum(s['ent'] for s in rl)/n; avg_out=sum(s['sai'] for s in rl)/n
    pj=R['proj'][e]; reg_out=sum(s['pagar'] for s in pj)/NP
    gap=max(0,avg_out-reg_out); reserva=RES_WEEKS*avg_out
    def run(rec_f,pag_f):
        saldo=R['saldo'][e]; serie=[]; mn=saldo; mnw=-1
        for w in range(NP):
            rec=rec_f(w); pag=pag_f(w); saldo+=rec-pag
            serie.append(dict(sem=R['proj_semanas'][w],rec=round(rec),pag=round(pag),saldo=round(saldo)))
            if saldo<mn: mn,mnw=saldo,w
        return dict(min_saldo=round(mn),deficit=round(max(0,-mn)),semana_min=R['proj_semanas'][mnw] if mnw>=0 else 'hoje',
                    necessidade=round(max(0,reserva-mn)),serie=serie)
    reg=lambda w: pj[w]['receber']
    mix=lambda w: pj[w]['receber'] if w<REG_WEEKS else HAIR*avg_in
    pag_base=lambda w: pj[w]['pagar']+(gap if w>=REG_WEEKS else 0)+juros_w[e][w]
    tem_pipe=any(pipe_w[c][e][w] for c in pipe_w for w in range(NP))
    prov=(lambda w: pj[w]['receber']+pipe_w['PROVAVEL'][e][w]) if tem_pipe else mix   # sem pipeline: regra do base
    sc={'estresse':run(reg,lambda w: pj[w]['pagar']+juros_w[e][w]),
        'base':run(mix,pag_base),
        'base_adiando_socio':run(mix,lambda w: pag_base(w)-adia_w[e][w]),
        'base_sem_dividendos':run(mix,lambda w: pag_base(w)-div_w[e][w]),
        'cadastrado_provaveis':run(prov,pag_base),
        'cadastrado_provaveis_possiveis':run(lambda w: prov(w)+pipe_w['POSSIVEL'][e][w],pag_base),
        'adiando_socio_provaveis':run(prov,lambda w: pag_base(w)-adia_w[e][w])}
    res[e]=dict(juros_emprestimos_13s=round(sum(juros_w[e])),avg_in=round(avg_in),avg_out=round(avg_out),reg_out=round(reg_out),gap=round(gap),reserva=round(reserva),
        dividendos_13s=round(sum(div_w[e])),dividendos_adiaveis_13s=round(sum(adia_w[e])),
        pipeline_provavel_13s=round(sum(pipe_w['PROVAVEL'][e])),pipeline_possivel_13s=round(sum(pipe_w['POSSIVEL'][e])),
        entrada_base_sem8a13=round(HAIR*avg_in*(NP-REG_WEEKS)),cen=sc)
cons={}
for nome in res['Macesy']['cen']:
    s=[res['Macesy']['cen'][nome]['serie'][w]['saldo']+res['ESY']['cen'][nome]['serie'][w]['saldo'] for w in range(NP)]
    mn=min(s+[sum(R['saldo'].values())]); i=min(range(NP),key=lambda w:s[w])
    cons[nome]=dict(min_saldo=mn,deficit=max(0,-mn),serie=s,semana_min=R['proj_semanas'][i],
                    necessidade=max(0,res['Macesy']['reserva']+res['ESY']['reserva']-mn))
res['consolidado']=cons
res['adiamento']=dict(dias=ADIA_DIAS,parcelas=adiados,apos_horizonte=[dict(mes=m,**v,total=round(v['normal']+v['adiado'],2)) for m,v in sorted(pos.items())])
res['pipeline']=pipe_rows
res['params']=dict(haircut=HAIR,reg_weeks=REG_WEEKS,reserva_semanas=RES_WEEKS,adia_dias=ADIA_DIAS,treino_apos_fechamento=TREINO_APOS_FECH)
json.dump(res,open(BASE+'/cenarios.json','w'),ensure_ascii=False,indent=1)
for e in E:
    r=res[e]; print(e,{k:v for k,v in r.items() if k!='cen'})
    for n,c in r['cen'].items(): print('  ',n,c['min_saldo'],c['semana_min'],'necessidade',c['necessidade'])
print('CONS'); [print('  ',n,c['min_saldo'],c['semana_min'],'necessidade',c['necessidade']) for n,c in cons.items()]
print('ADIAMENTO',res['adiamento'])
