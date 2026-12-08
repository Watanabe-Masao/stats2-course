// 統計図ラボの数値の検算と、点のドラッグで図と数が変わるか
const {chromium}=require('playwright');const path=require('path');
const {execFileSync}=require('child_process');
// 20日の売上は content/datasets.yaml の sales20（第7章・U05 と同じ元。R7-08）。期待値はラボの関数とは別に、ここで値から計算する
const DS=JSON.parse(execFileSync('python3',['-c','import sys,json,statistics as st;sys.path.insert(0,"build");from datasets import data_env;v=sorted(data_env()["sales20"]);n=len(v);h=n//2;q1=st.median(v[:h]);q3=st.median(v[h:]);i=q3-q1;out=sum(1 for x in v if x<q1-1.5*i or x>q3+1.5*i);cnt={k:sum(1 for x in v if x//10==k) for k in range(1,6)};top=max(cnt,key=cnt.get);b=list(range(10,70,10));c=[sum(1 for x in v if x<t)/n for t in b];j=next(k for k in range(1,len(b)) if c[k]>=0.5);xq=b[j-1]+(0.5-c[j-1])/(c[j]-c[j-1])*10;print(json.dumps({"a":[st.mean(v),st.median(v),q1,q3,out],"s":[top,cnt[top],st.median(v)],"c":[xq,sum(1 for x in v if x<30)/n]}))'],{cwd:path.resolve(__dirname,'../..')}).toString());
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:380,height:900}});await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-graph.html'));
 const r=await p.evaluate(()=>{const L=window.__LAB__,LK=L.LK,sel=(id,v)=>{const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('change'));};
  const a=L.lVals();LK.show('stem');const s=L.sVals();LK.show('cum');const c=L.cVals();LK.show('qual');const q=L.qVals();LK.show('link');
  return {a:[a.mean,a.median,a.q1,a.q3,a.outliers],s:[s.topStem,s.maxStemCount,s.median],c:[c.xq,c['below:30']],q:[q['angle:0'],q.top2]};});
 await p.click('#tabs button[data-m="link"]');const before=await p.evaluate(()=>window.__LAB__.lVals().mean);
 const d=await p.$('#ldots circle.sel');const bb=await d.boundingBox();await p.mouse.move(bb.x+bb.width/2,bb.y+bb.height/2);await p.mouse.down();await p.mouse.move(bb.x-120,bb.y,{steps:6});await p.mouse.up();
 const after=await p.evaluate(()=>window.__LAB__.lVals().mean);
 console.log(JSON.stringify(r),before,after);
 const n=(x,y,t=1e-6)=>Math.abs(x-y)<=t;
 const ok=n(r.a[0],DS.a[0])&&n(r.a[1],DS.a[1])&&n(r.a[2],DS.a[2])&&n(r.a[3],DS.a[3])&&r.a[4]===DS.a[4]&&r.s[0]===DS.s[0]&&r.s[1]===DS.s[1]&&n(r.s[2],DS.s[2])&&n(r.c[0],DS.c[0],1e-3)&&n(r.c[1],DS.c[1])&&n(r.q[0],162)&&n(r.q[1],0.7)&&after<before;
 console.log(ok?'✅ 数値の検算 OK':'❌ 数値が想定と違う');await b.close();process.exit(ok?0:1);})();
