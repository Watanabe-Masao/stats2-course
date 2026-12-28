// 数え方ラボの数値の検算：本文・問題に書いた値とラボの計算が一致するか
const {chromium}=require('playwright');const path=require('path');
(async()=>{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-count.html'));
 const r=await p.evaluate(()=>{const L=window.__LAB__,set=(id,v)=>{document.getElementById(id).value=v;};
  set('ln',5);set('lr',2);const l1=L.lVals();set('ln',8);set('lr',3);const l2=L.lVals();set('ln',10);set('lr',2);const l3=L.lVals();
  set('pn',7);set('pr',3);const p1=L.bVals();set('pn',4);set('pr',1);set('pp',0.25);const p2=L.bVals();set('pn',10);set('pr',5);const p3=L.bVals();
  set('mn',3);set('mr',2);const m=L.mVals();set('mn',4);set('mr',6);const m2=L.mVals();
  set('pa',4);set('pb',3);const a=L.aVals();
  set('dn',4);const d=L.dVals();
  const cv=(k,n,r,m,kk)=>{set('ckind',k);set('cn',n);set('cr',r);set('cm',m);set('ck',kk);return L.cVals2();};
  const c1=cv('include',6,3,1,0).count,c2=cv('atleast',7,3,4,0).count,c3=cv('adjacent',5,3,1,0),c4=cv('hyper',10,3,2,1);
  return {l1,l2,l3,p1,p2:{psum:p2.psum,c:p2.c,rowsum:p2.rowsum},p3:p3.c,m,m2:m2.h,a:a.paths,d,c1,c2,c3:c3.count,c3t:c3.total,c4:c4.count,c4p:c4.prob};});
 console.log(JSON.stringify(r));
 const ok=r.l1.perm===20&&r.l1.comb===10&&r.l2.perm===336&&r.l2.comb===56&&r.l3.comb===45&&r.p1.c===35&&r.p1.left===15&&r.p1.right===20
  &&Math.abs(r.p2.psum-1)<1e-12&&r.p2.c===4&&r.p2.rowsum===16&&r.p3===252&&r.m.pow===9&&r.m.h===6&&r.m2===84&&r.a===35&&r.d.d===9&&r.d.all===24&&r.c1===10&&r.c2===34&&r.c3===48&&r.c3t===120&&r.c4===56&&Math.abs(r.c4p-7/15)<1e-12;
 // つまみの横の数と値のずれ（issue 1034）：ほかのつまみで上限が下がったとき、横の数だけが前のまま残る故障を見る。上の検算は値だけを見るので、これは見つからない
 const stale=await p.evaluate(()=>{const R=[...document.querySelectorAll('input[type=range]')].filter(e=>e._lkUpd),bad=[];
  const go=(e,v)=>{e.value=v;e.dispatchEvent(new Event('input'));};
  for(const e of R){R.forEach(q=>go(q,q.max));go(e,e.min);
   for(const q of R){const s=q.parentElement.querySelector('.lk-val').textContent;if(parseFloat(s)!==+q.value)bad.push(`${e.id}→${q.id}：${s}（値 ${q.value}）`);}}
  return bad;});
 // 選ぶ数が元の数より多い組合せを式で書かない（issue 1034 の69）。教科書は r＞n を「0通り、式には入れない」とするのに、ラボだけ「₂C₃＝0」と出す故障を見る。
 // 条件付きの全部のつまみの組で、文に出た ₙCᵣ の r＞n がないことと、太字の数が書き出しの太枠の数と同じことを見る（上の検算は4組の値だけで、文は見ない）
 const cond=await p.evaluate(()=>{[...document.querySelectorAll('#tabs button')].find(x=>x.dataset.m==='cond').click();
  const D='₀₁₂₃₄₅₆₇₈₉',num=t=>+[...t].map(c=>D.indexOf(c)).join(''),bad=[];let all=0;
  const go=(id,v)=>{const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event(e.tagName==='SELECT'?'change':'input'));};
  for(const k of ['include','atleast','adjacent','hyper'])for(let n=3;n<=10;n++)for(let r=1;r<=(k==='adjacent'?1:Math.min(5,n));r++)for(let m=1;m<=(k==='atleast'||k==='hyper'?n-1:1);m++)for(let j=0;j<=(k==='hyper'?Math.min(r,m):0);j++){
   go('ckind',k);go('cn',n);go('cr',r);go('cm',m);go('ck',j);all++;
   const box=document.getElementById('csum2'),t=box.textContent,at=`${k} n${n} r${r} m${m} k${j}`;
   for(const x of t.matchAll(/([₀-₉]+)C([₀-₉]+)/g))if(num(x[2])>num(x[1]))bad.push(at+'：'+x[0]);
   const chips=[...document.querySelectorAll('#clist .chip')],b=+box.querySelector('b').textContent.replace(/,/g,'');
   if(chips.length&&chips.filter(c=>/inset/.test(c.getAttribute('style'))).length!==b)bad.push(at+'：太字 '+b);}
  return {all,bad};});
 console.log(cond.bad.length?`❌ 条件付きの文 ${cond.bad.length} 件：`+cond.bad.slice(0,5).join('、'):`✅ 条件付きの文 OK（${cond.all} 組）`);
 console.log(stale.length?'❌ つまみの横の数が値と違う：'+stale.join('、'):'✅ つまみの横の数 OK');
 console.log(ok?'✅ 数値の検算 OK':'❌ 数値が想定と違う');await b.close();process.exit(ok&&!stale.length&&!cond.bad.length?0:1);})();
