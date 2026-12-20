import json,os
BASE=os.environ.get('OMIE_DIR','.omie')
R=json.load(open(BASE+'/resumo.json'))
NP=13; HAIR=0.85; REG_WEEKS=7; RES_WEEKS=2
divid={'Macesy':0,'ESY':0}
for e,c,v in R['pagar_cat']:
    if 'Dividendos' in c or 'Distribuição de lucros' in c: divid[e]+=v
res={}
for e in ('Macesy','ESY'):
    rl=R['real'][e]; n=len(rl)
    avg_in=sum(s['ent'] for s in rl)/n; avg_out=sum(s['sai'] for s in rl)/n
    pj=R['proj'][e]; reg_out=sum(s['pagar'] for s in pj)/NP
    gap=max(0,avg_out-reg_out)
    reserva=RES_WEEKS*avg_out
    sc={}
    for nome,(rec_rule,pay_gap,sem_div) in {'estresse':('reg',0,False),'base':('mix',gap,False),'base_sem_dividendos':('mix',gap,True)}.items():
        saldo=R['saldo'][e]; serie=[]; mn=saldo; mnw=-1
        for w in range(NP):
            rec=pj[w]['receber'] if (rec_rule=='reg' or w<REG_WEEKS) else HAIR*avg_in
            pag=pj[w]['pagar']+(pay_gap if w>=REG_WEEKS else 0)
            saldo+=rec-pag; serie.append(dict(sem=R['proj_semanas'][w],rec=round(rec),pag=round(pag),saldo=round(saldo)))
            if saldo<mn: mn,mnw=saldo,w
        if sem_div:  # remove dividendos programados (aprox. distribuídos pela soma; recalcula simples)
            mn+=divid[e]; serie=None
        sc[nome]=dict(min_saldo=round(mn),deficit=round(max(0,-mn)),semana_min=R['proj_semanas'][mnw] if mnw>=0 else 'hoje',necessidade=round(max(0,reserva-mn)),serie=serie)
    res[e]=dict(avg_in=round(avg_in),avg_out=round(avg_out),reg_out=round(reg_out),gap=round(gap),reserva=round(reserva),dividendos_13s=round(divid[e]),cen=sc)
# consolidado (soma semanal)
cons={}
for nome in ('estresse','base'):
    s=[res['Macesy']['cen'][nome]['serie'][w]['saldo']+res['ESY']['cen'][nome]['serie'][w]['saldo'] for w in range(NP)]
    mn=min(s+[sum(R['saldo'].values())]); cons[nome]=dict(min_saldo=mn,deficit=max(0,-mn),serie=s,necessidade=max(0,res['Macesy']['reserva']+res['ESY']['reserva']-mn))
res['consolidado']=cons
res['params']=dict(haircut=HAIR,reg_weeks=REG_WEEKS,reserva_semanas=RES_WEEKS)
json.dump(res,open(BASE+'/cenarios.json','w'),ensure_ascii=False,indent=1)
for e in ('Macesy','ESY'):
    r=res[e]; print(e,{k:v for k,v in r.items() if k!='cen'})
    for n,c in r['cen'].items(): print('  ',n,c['min_saldo'],c['semana_min'],'necessidade',c['necessidade'],[x['saldo'] for x in c['serie']] if c['serie'] else '')
print('CONS',{n:(c['min_saldo'],c['necessidade']) for n,c in cons.items()})
