import json,glob,datetime as dt,sys,os
from collections import defaultdict
BASE=os.environ.get('OMIE_DIR','.omie')
S=BASE+'/raw'
EMP={'MACESY TREINAMENTO':'Macesy','ESY INFORMATICA':'ESY'}
HOJE=dt.date.fromisoformat(os.environ['OMIE_HOJE']) if os.environ.get('OMIE_HOJE') else dt.date.today()
W0=HOJE+dt.timedelta(days=(7-HOJE.weekday())%7)  # segunda da semana 1 da projeção
R0=W0-dt.timedelta(weeks=13)   # segunda da semana 1 do realizado
p=lambda s: dt.datetime.strptime(s,'%d/%m/%Y').date()
# categorias
cat={e:{} for e in EMP.values()}
for r in json.load(open(S+'/categorias.json'))['resultados']:
    for c in r['resposta']['categoria_cadastro']: cat[EMP[r['empresa']]][c['codigo']]=c['descricao']
ext=json.load(open(S+'/ref_extra.json'))
for e,d in ext['categorias_extra'].items(): cat[EMP[e]].update(d)
dep={EMP[e]:d for e,d in ext['departamentos'].items()}
def cname(e,c):
    n=cat[e].get(c,c); sup=cat[e].get(c.rsplit('.',1)[0],'') if c.count('.')==2 else ''
    return n
# ---------- realizado (caixa) ----------
mov={}
for f in sorted(glob.glob(S+'/cc*.json')):
    for r in json.load(open(f))['resultados']:
        if not r.get('ok'): continue
        for m in r['resposta'].get('movimentos',[]):
            d=m['detalhes']; mov[(r['empresa'],d['nCodMovCC'],d.get('nCodTitulo'),d.get('nCodBaixa'))]=(EMP[r['empresa']],m)
real=[]
for (_,_,_,_),(e,m) in mov.items():
    d=m['detalhes']
    if d.get('cOrigem') in ('TRAP','TRAR'): continue
    v=m['resumo'].get('nValPago', d.get('nValorMovCC',0))
    dtp=p(d['dDtPagamento'])
    if not (R0<=dtp<=HOJE): continue
    c=d.get('cCodCateg','')
    real.append(dict(e=e,nat=d['cNatureza'],v=v,dt=dtp,cat=c,catn=cname(e,c),
        emp=('Empréstimo' in cname(e,c) or 'Emprést' in cname(e,c)),
        deps=[(dep[e].get(x['cCodDepartamento'],x['cCodDepartamento']),x['nDistrValor']) for x in m.get('departamentos',[])]))
# ---------- aberto (projeção) ----------
cp=[]
for f in sorted(glob.glob(S+'/cp_p*.json')):
    for r in json.load(open(f))['resultados']:
        for x in r['resposta'].get('conta_pagar_cadastro',[]):
            prev=x.get('data_previsao','31/12/9999'); dv=p(x['data_vencimento'])
            dp=dv if prev.startswith('31/12/9999') else p(prev)
            cp.append(dict(e=EMP[r['empresa']],v=x['valor_documento'],venc=dv,prev=dp,cat=x['codigo_categoria'],
                catn=cname(EMP[r['empresa']],x['codigo_categoria']),forn=x['codigo_cliente_fornecedor'],st=x.get('status_titulo')))
cr=[]
crf=sorted(glob.glob(S+'/cr_p*.json'))
if crf:  # respostas de ListarContasReceber (EMABERTO) gravadas como vieram
    for f in crf:
        for r in json.load(open(f))['resultados']:
            for x in r['resposta'].get('conta_receber_cadastro',[]):
                prev=x.get('data_previsao','31/12/9999'); dv=p(x['data_vencimento'])
                cr.append(dict(e=EMP[r['empresa']],v=x['valor_documento'],venc=dv,prev=dv if prev.startswith('31/12/9999') else p(prev),
                    cli=x['codigo_cliente_fornecedor'],doc=x.get('numero_documento',''),st=x.get('status_titulo','')))
else:
    cr=[dict(e=EMP[x['empresa']],v=x['valor'],venc=p(x['venc']),prev=p(x['prev']),cli=x['cliente'],doc=x['doc'],st=x['status']) for x in json.load(open(S+'/cr_aberto.json'))]
def wk(d,base): return (d-base).days//7
out={'gerado_em':str(HOJE)}
# saldo
# saldo em conta: raw/saldo.json = {"Macesy": valor, "ESY": valor} (contaCorrente.vTotal de ObterResumoFinancas)
out['saldo']=json.load(open(S+'/saldo.json'))
# realizado semanal
NW=13
rs={e:[{'ent':0,'sai':0,'ent_emp':0} for _ in range(NW)] for e in ('Macesy','ESY')}
for x in real:
    w=wk(x['dt'],R0)
    if not 0<=w<NW: continue
    if x['nat']=='R':
        rs[x['e']][w]['ent_emp' if x['emp'] else 'ent']+=x['v']
    else: rs[x['e']][w]['sai']+=x['v']
out['real_semanas']=[str(R0+dt.timedelta(7*i)) for i in range(NW)]
out['real']=rs
out['emprestimos_dez']={e:round(sum(s['ent_emp'] for s in rs[e][-4:]),2) for e in rs}  # empréstimos recebidos nas últimas 4 semanas
# projeção 12 semanas (+1 para cobrir 3 meses = 13)
NP=13
pj={e:[{'pagar':0,'receber':0} for _ in range(NP)] for e in ('Macesy','ESY')}
atrasado_pagar={'Macesy':0,'ESY':0}; atrasado_receber={'Macesy':0,'ESY':0}
for x in cp:
    w=wk(x['prev'],W0)
    if w<0: atrasado_pagar[x['e']]+=x['v']; w=0
    if w<NP: pj[x['e']][w]['pagar']+=x['v']
for x in cr:
    w=wk(x['prev'],W0)
    if w<0: atrasado_receber[x['e']]+=x['v']; w=0
    if w<NP: pj[x['e']][w]['receber']+=x['v']
out['proj_semanas']=[str(W0+dt.timedelta(7*i)) for i in range(NP)]
out['proj']=pj; out['atrasado_pagar']=atrasado_pagar; out['atrasado_receber']=atrasado_receber
# pagar por categoria (próx 13 semanas)
pc=defaultdict(float)
for x in cp:
    if wk(x['prev'],W0)<NP: pc[(x['e'],x['catn'])]+=x['v']
out['pagar_cat']=sorted([[k[0],k[1],round(v,2)] for k,v in pc.items()],key=lambda r:-r[2])
# dividendos programados (todos, inclusive após o horizonte): [empresa, fornecedor, data prevista, valor]
isdiv=lambda n: 'Dividendos' in n or 'Distribuição de lucros' in n
out['dividendos']=sorted([[x['e'],x['forn'],str(max(x['prev'],W0)),x['v']] for x in cp if isdiv(x['catn'])],key=lambda r:r[2])
# despesas realizadas por categoria e centro de custo
dc=defaultdict(float); dd=defaultdict(float)
for x in real:
    if x['nat']!='P': continue
    dc[(x['e'],x['catn'])]+=x['v']
    if x['deps']:
        tot=sum(v for _,v in x['deps']) or 1
        for n,v in x['deps']: dd[(x['e'],n)]+=x['v']*v/tot
    else: dd[(x['e'],'(sem centro de custo)')]+=x['v']
out['desp_cat']=sorted([[k[0],k[1],round(v,2)] for k,v in dc.items()],key=lambda r:-r[2])
out['desp_cc']=sorted([[k[0],k[1],round(v,2)] for k,v in dd.items()],key=lambda r:-r[2])
json.dump(out,open(BASE+'/resumo.json','w'),ensure_ascii=False,indent=1,default=str)
# print summary
for e in ('Macesy','ESY'):
    ent=sum(s['ent'] for s in rs[e]); sai=sum(s['sai'] for s in rs[e]); emp=sum(s['ent_emp'] for s in rs[e])
    print(e,'REAL 13s: entradas op',round(ent),'emprest',round(emp),'saidas',round(sai),'media/sem ent',round(ent/NW),'sai',round(sai/NW))
    print(e,'PROJ pagar',[round(s['pagar']) for s in pj[e]])
    print(e,'PROJ receber',[round(s['receber']) for s in pj[e]])
    print(e,'atrasado pagar',round(atrasado_pagar[e]),'receber',round(atrasado_receber[e]))
print('real semanas ent Macesy',[round(s['ent']) for s in rs['Macesy']])
print('real semanas sai Macesy',[round(s['sai']) for s in rs['Macesy']])
print('real semanas ent ESY',[round(s['ent']) for s in rs['ESY']])
print('real semanas sai ESY',[round(s['sai']) for s in rs['ESY']])
print('emprestimo cats', set((x['e'],x['catn']) for x in real if x['emp']))
# ---------- nomes de clientes/fornecedores ----------
cnpj2nome={}
for f in sorted(glob.glob(S+'/dre_*.json')):
    for r in json.load(open(f))['resultados']:
        for x in r['resposta']['listaDRE']:
            if x.get('cnpj_cpf'): cnpj2nome[x['cnpj_cpf']]=x['nomeClienteFornecedor']
cod2cnpj={}
for (_,_,_,_),(e,m) in mov.items():
    d=m['detalhes']
    if d.get('cCPFCNPJCliente') and d.get('nCodCliente'): cod2cnpj[(e,d['nCodCliente'])]=d['cCPFCNPJCliente']
# mapeamentos manuais opcionais em raw/ref_extra.json: "cod2cnpj": {empresa_curta: {codigo_cliente: cnpj}}
for e2,m2 in ext.get('cod2cnpj',{}).items():
    for k2,v2 in m2.items(): cod2cnpj[(e2,int(k2))]=v2
def nome(e,cod):
    c=cod2cnpj.get((e,cod)); return cnpj2nome.get(c, c or f'cliente {cod}')
# inadimplência + pontualidade histórica por cliente
pont=defaultdict(lambda:{'n':0,'atraso_dias':0,'valor':0,'atrasados':0})
for (_,_,_,_),(e,m) in mov.items():
    d=m['detalhes']
    if d.get('cNatureza')!='R' or d.get('cOrigem')!='BAXR' or not d.get('dDtVenc') or not d.get('cCodCateg','').startswith('1.01'): continue
    dp=p(d['dDtPagamento'])
    if not (R0<=dp<=HOJE): continue
    k=(e,nome(e,d.get('nCodCliente')))
    a=max(0,(dp-p(d['dDtVenc'])).days)
    pont[k]['n']+=1; pont[k]['atraso_dias']+=a; pont[k]['valor']+=m['resumo'].get('nValPago',0); pont[k]['atrasados']+= a>3
out['pontualidade']=sorted([[k[0],k[1],v['n'],round(v['valor'],2),round(v['atraso_dias']/v['n'],1),v['atrasados']] for k,v in pont.items()],key=lambda r:-r[3])
out['receber_aberto']=[dict(e=x['e'],cliente=nome(x['e'],x['cli']),doc=x['doc'],venc=str(x['venc']),prev=str(x['prev']),valor=x['v'],dias_atraso=max(0,(HOJE-x['venc']).days),st=x['st']) for x in cr]
# pagar por vencimento (faixas) e top fornecedores 13 semanas
fx=defaultdict(float)
for x in cp:
    w=wk(x['prev'],W0)
    if w<0: k='0 vencido'
    elif w<1: k='1 esta semana'
    elif w<4: k='2 2-4 semanas'
    elif w<8: k='3 5-8 semanas'
    elif w<13: k='4 9-13 semanas'
    else: continue
    fx[(x['e'],k)]+=x['v']
out['pagar_faixas']=sorted([[k[0],k[1],round(v,2)] for k,v in fx.items()])
tf=defaultdict(float)
for x in cp:
    if wk(x['prev'],W0)<13: tf[(x['e'],nome(x['e'],x['forn']))]+=x['v']
out['pagar_top_forn']=sorted([[k[0],k[1],round(v,2)] for k,v in tf.items()],key=lambda r:-r[2])[:15]
# ---------- DRE gerencial ----------
dre={}
for f in sorted(glob.glob(S+'/dre_*.json')):
    mes=f[-12:-5]
    for r in json.load(open(f))['resultados']:
        e=EMP[r['empresa']]; t=defaultdict(float)
        for x in r['resposta']['listaDRE']:
            conta=x['dreConta']; v=x['valor']
            if 'Empréstimo' in x['categoria']: conta='Empréstimos captados (financiamento, fora do resultado)'
            t[conta]+=v
        dre[f'{e}|{mes}']={k:round(v,2) for k,v in t.items()}
out['dre']=dre
json.dump(out,open(BASE+'/resumo.json','w'),ensure_ascii=False,indent=1,default=str)
print('--- PONTUALIDADE'); [print(r) for r in out['pontualidade']]
print('--- RECEBER'); [print(r) for r in out['receber_aberto']]
print('--- FAIXAS'); [print(r) for r in out['pagar_faixas']]
print('--- TOP FORN'); [print(r) for r in out['pagar_top_forn']]
print('--- PAGAR CAT top'); [print(r) for r in out['pagar_cat'][:15]]
print('--- DESP CC'); [print(r) for r in out['desp_cc']]
