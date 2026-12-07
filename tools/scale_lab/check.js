// 尺度ラボの数値の検算：本文に書いた値と一致するか
const {chromium}=require('playwright');const path=require('path');const {execFileSync}=require('child_process');
// 満足度の人数は content/datasets.yaml の sat_a・sat_b（第5章 5.4 と同じ元）。期待値はラボの関数とは別に、ここで人数から計算する（第5章の第2回独立審査 R5-08a）
const DS=JSON.parse(execFileSync('python3',['-c','import sys,json;sys.path.insert(0,"build");from datasets import data_env;e=data_env();print(json.dumps({"A":e["sat_a"],"B":e["sat_b"]}))'],{cwd:path.resolve(__dirname,'../..')}).toString());
const emean=(c,s)=>c.reduce((t,k,i)=>t+k*s[i],0)/c.reduce((a,b)=>a+b,0);
const emid=c=>{const n=c.reduce((a,b)=>a+b,0),pos=[Math.floor((n+1)/2),Math.ceil((n+1)/2)];return pos.map(r=>{let cum=0;for(let i=0;i<c.length;i++){cum+=c[i];if(cum>=r)return i;}});};
const etop=c=>(c[3]+c[4])/c.reduce((a,b)=>a+b,0);
(async()=>{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-scale.html'));  // python3 build/build.py で作る
 const r=await p.evaluate(()=>{const L=window.__LAB__;const t=L.KINDS.temp.units,w=L.KINDS.wt.units,y=L.KINDS.year.units;
  const rr=(u,a,b)=>u.map(([,f])=>L.ratio(f(a),f(b)));
  const s=v5=>[1,2,3,4,v5];
  return {temp:rr(t,10,20),wt:rr(w,10,20),year:rr(y,2010,2020),
   mA:L.lmean(L.ST.A,s(5)),mB:L.lmean(L.ST.B,s(5)),mB41:L.lmean(L.ST.B,s(4.1)),mBm1:L.lmean(L.ST.B,[-1,2,3,4,5]),
   stA:L.ST.A,stB:L.ST.B,medA:L.lmedian(L.ST.A),medB:L.lmedian(L.ST.B),tA:L.ltop(L.ST.A),tB:L.ltop(L.ST.B),
   ageMean:L.bClassMean(1),age10:L.bClassMean(10),age5:L.bClassMean(5),items:L.ITEMS.length,
   money:rr(L.KINDS.money.units,10,20)};});
 console.log(JSON.stringify(r));
 const near=(a,b,e=1e-3)=>Math.abs(a-b)<e;
 const ok=near(r.temp[0],2)&&near(r.temp[1],1.035)&&near(r.temp[2],1.36)&&r.wt.every(x=>near(x,2,1e-9))
  &&near(r.year[0],1.005)&&near(r.year[1],2)&&near(r.year[2],1.091)
  &&near(r.mA,emean(DS.A,[1,2,3,4,5]))&&near(r.mB,emean(DS.B,[1,2,3,4,5]))&&near(r.mB41,emean(DS.B,[1,2,3,4,4.1]))&&near(r.mBm1,emean(DS.B,[-1,2,3,4,5]))
  &&r.medA.join()===emid(DS.A).join()&&r.medB.join()===emid(DS.B).join()&&near(r.tA,etop(DS.A))&&near(r.tB,etop(DS.B))
  &&JSON.stringify(r.stA)===JSON.stringify(DS.A)&&JSON.stringify(r.stB)===JSON.stringify(DS.B)
  &&near(r.ageMean,41.6)&&near(r.age10,41.5)&&r.items===15&&r.money.every(x=>near(x,2,1e-9));
 console.log(ok?'✅ 数値の検算 OK':'❌ 数値が想定と違う');await b.close();process.exit(ok?0:1);})();
