// 代表値ラボの数値の検算：本文・問題に書いた値とラボの計算が一致するか
const {chromium}=require('playwright');const path=require('path');
(async()=>{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-center.html'));
 const r=await p.evaluate(()=>{const L=window.__LAB__,D=L.DATA,v=k=>D[k].v;
  const shape=k=>{L.LK.setRange?0:0;document.getElementById('ssk').value=k;return L.order(L.sVals());};
  return {b:[L.mean(v('buy10')),L.median(v('buy10')),L.modes(v('buy10')),L.quart(v('buy10')),L.trim(v('buy10'),0.1)],
   five:[L.mean(v('five')),L.median(v('five')),L.modes(v('five'))],q06:[L.mean(v('q06')),L.median(v('q06')),L.quart(v('q06'))],
   sk:[L.mean(v('skew5')),L.median(v('skew5')),L.modes(v('skew5'))],six:[L.mean(v('six')),L.median(v('six')),L.modes(v('six'))],
   inc:[L.mean(v('income')),L.median(v('income'))],
   // 発展の本当に？：2つのかたまりの境目で中央値が跳ぶ（24→60）。データの写し間違いを見つける
   ev:[L.median(v('ev9')),L.median(v('ev9b')),L.mean(v('ev9')),L.mean(v('ev9b'))],
   // 創造：配達時間20件の平均と中央値（43.6・39）
   dl:[L.mean(v('deliv20')),L.median(v('deliv20'))],
   // 発展の Q-U06-040：10日の日販の平均と10%トリム平均（65.7・57.125）
   e10:[L.mean(v('ev10')),L.trim(v('ev10'),0.1)],
   right:shape(8),left:shape(-8),sym:shape(0),
   // 8.7 の3つの平均（issue 761）：2 と 8 で 算術5・幾何4・調和3.2、a＝b で3つが等しい。作図：図の赤い線（足 E から D）の長さ＝調和平均（外部レビュー F-09）
   mn:(()=>{const s=(a,b)=>{document.getElementById('na').value=a;document.getElementById('nb').value=b;const N=L.nVals();document.getElementById('na').dispatchEvent(new Event('input'));const ln=[...document.querySelectorAll('#nplot line')],red=ln.find(e=>e.getAttribute('stroke')==='var(--ng)'),org=ln.find(e=>e.getAttribute('stroke')==='var(--acc2)'),len=e=>Math.hypot(e.x2.baseVal.value-e.x1.baseVal.value,e.y2.baseVal.value-e.y1.baseVal.value);return [N.am,N.gm,N.hm,L.nOrder(N),len(red)/len(org)*N.am];};return [s(2,8),s(5,5),s(9.5,10)];})()};});
 console.log(JSON.stringify(r));
 const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b),near=(a,b)=>Math.abs(a-b)<0.005;
 const ok=eq(r.b.slice(0,3),[4,2.5,[2]])&&eq(r.b[3],{q1:2,q3:4})&&r.b[4]===2.75
  &&eq(r.five,[6,5,[5]])&&eq(r.q06,[4,3,{q1:2,q3:6.5}])&&eq(r.sk,[6,2,[2]])&&eq(r.six,[20,16.5,[15]])
  &&near(r.inc[0],5150/9)&&r.inc[1]===450&&r.ev[0]===24&&r.ev[1]===60&&near(r.ev[2],356/9)&&near(r.ev[3],393/9)&&near(r.dl[0],43.6)&&r.dl[1]===39&&near(r.e10[0],65.7)&&near(r.e10[1],57.125)&&r.right==='最頻値＜中央値＜平均'&&r.left==='平均＜中央値＜最頻値'&&r.sym==='ほぼ等しい'&&near(r.mn[0][0],5)&&near(r.mn[0][1],4)&&near(r.mn[0][2],3.2)&&r.mn[0][3]==='調和平均＜幾何平均＜算術平均'&&r.mn[1][3]==='3つが等しい'&&near(r.mn[1][1],5)&&r.mn.every(x=>near(x[4],x[2]));
 console.log(ok?'✅ 数値の検算 OK':'❌ 数値が想定と違う');await b.close();process.exit(ok?0:1);})();
