const assert=require('node:assert/strict'); const {ethers}=require('hardhat');
describe('LoanDecision',function(){let c,outsider;const h=s=>ethers.id(s);beforeEach(async()=>{[,outsider]=await ethers.getSigners();c=await ethers.deployContract('LoanDecision');await c.waitForDeployment();});
for(const risk of [0,1,2]) it('records category '+risk,async()=>{const id=h('demo'+risk);const receipt=await(await c.record(id,risk,h('model'),h('record'))).wait();const r=await c.get(id);assert.equal(r.decision,BigInt(risk));assert.equal(r.digest,h('record'));assert.equal(receipt.status,1);const ev=receipt.logs.map(l=>c.interface.parseLog(l)).find(l=>l.name==='DecisionRecorded');assert.equal(ev.args.digest,h('record'));});
it('rejects invalid risk',async()=>{await assert.rejects(c.record(h('x'),3,h('m'),h('d')));});
it('rejects unauthorized caller',async()=>{await assert.rejects(c.connect(outsider).record(h('x'),0,h('m'),h('d')));});
it('rejects duplicate',async()=>{await(await c.record(h('x'),0,h('m'),h('d'))).wait();await assert.rejects(c.record(h('x'),1,h('m'),h('d')));});
it('rejects missing reference',async()=>{await assert.rejects(c.record(ethers.ZeroHash,0,h('m'),h('d')));});
it('rejects lookup before recording',async()=>{await assert.rejects(c.get(h('none')));});});
