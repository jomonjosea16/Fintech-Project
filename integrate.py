"""Local synthetic demonstration only; never send real borrower records."""
import argparse, hashlib, json, time, uuid, csv
from pathlib import Path
import joblib
from ml import predict, ROOT

def canonical(record): return json.dumps(record,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(record): return hashlib.sha256(canonical(record)).digest()

def run(n):
    from web3 import Web3
    w=Web3(Web3.HTTPProvider('http://127.0.0.1:8545',request_kwargs={'timeout':30}))
    dep=json.loads((ROOT/'blockchain/deployment.json').read_text()); assert w.is_connected() and w.eth.chain_id==dep['chainId']; assert w.eth.get_code(dep['address'])
    c=w.eth.contract(address=dep['address'],abi=dep['abi']); account=w.eth.accounts[0]
    path=ROOT/'models/best_model.joblib'; meta=json.loads((ROOT/'models/metadata.json').read_text()); assert hashlib.sha256(path.read_bytes()).hexdigest()==meta['model_sha256']; model=joblib.load(path)
    values=json.loads((ROOT/'data/demo_input.json').read_text()); records=[]
    for i in range(n):
        start=time.perf_counter(); p,risk=predict(model,values); ref=uuid.uuid4().hex; idhash=hashlib.sha256(ref.encode()).digest(); rec={'reference':ref,'probability':p,'risk':risk,'decision':risk,'model_sha256':meta['model_sha256'],'rule_version':'demo-v1'}; d=digest(rec)
        row={'reference':ref,'status':'failed','hash':'','latency_ms':None,'end_to_end_ms':None,'gas_used':None,'integrity':False}
        try:
            t=time.perf_counter(); tx=c.functions.record(idhash,risk,bytes.fromhex(meta['model_sha256']),d).transact({'from':account}); row['hash']=w.to_hex(tx); receipt=w.eth.wait_for_transaction_receipt(tx,timeout=30); row['latency_ms']=(time.perf_counter()-t)*1000; row['gas_used']=receipt.gasUsed
            if receipt.status!=1: raise RuntimeError('Reverted')
            stored=c.functions.get(idhash).call(); events=c.events.DecisionRecorded().process_receipt(receipt); assert len(events)==1
            args=events[0]['args']; assert stored[0] and stored[1]==risk and stored[2]==risk and bytes(stored[3])==bytes.fromhex(meta['model_sha256']) and bytes(stored[4])==digest(rec) and bytes(args['digest'])==d and bytes(args['id'])==idhash and args['decision']==risk
            tampered=dict(rec,decision=(risk+1)%3); assert digest(tampered)!=bytes(stored[4]); row['integrity']=True; row['status']='confirmed_verified'; row_receipt=dict(receipt); (ROOT/'results'/f'receipt_{ref}.json').write_text(json.dumps(row_receipt,default=lambda v:w.to_hex(v) if isinstance(v,bytes) else dict(v),indent=2))
        except Exception as exc: row['error']=str(exc)
        row['end_to_end_ms']=(time.perf_counter()-start)*1000; records.append(row)
        with (ROOT/'results/decision_records.jsonl').open('a') as f: f.write(json.dumps(rec,default=lambda v:w.to_hex(v) if isinstance(v,bytes) else dict(v))+'\n')
    fields=['reference','status','hash','latency_ms','end_to_end_ms','gas_used','integrity','error']; out=ROOT/'results/transactions.csv'
    with out.open('w',newline='') as f: writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(records)
    import statistics as s
    good=[r['latency_ms'] for r in records if r['status']=='confirmed_verified']; summary={'attempted':n,'confirmed_verified':len(good),'success_rate':len(good)/n,'median_confirmation_ms':s.median(good) if good else None}; (ROOT/'results/transaction_summary.json').write_text(json.dumps(summary,indent=2));print(summary)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--count',type=int,default=30);n=p.parse_args().count
    if n<1: p.error('positive count required')
    run(n)
