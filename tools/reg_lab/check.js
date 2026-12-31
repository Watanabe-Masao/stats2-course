// 回帰ラボの数値の検算：本文・問題に書いた値とラボの計算が一致するか。点のドラッグで値が動くか
const {chromium}=require('playwright');const path=require('path');const hands=require('../hands_check.js');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:380,height:900}});await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-reg.html'));
 const r=await p.evaluate(()=>{const L=window.__LAB__;
  L.apply('fit',{data:'1,3 2,5 3,4 4,6 5,7',px:5});const f=L.fVals();L.apply('fit',{data:'1,3 2,5 3,4 4,6 5,7',px:20});const f20=L.fVals();
  L.apply('line',{data:'1,3 2,5 3,4 4,6 5,7',m:0.5,c:4});const l=L.lVals();
  L.apply('resid',{data:'1,2 2,5 3,7 4,8 5,8.5'});const rs=L.rVals();
  L.apply('dir',{data:'1,2 2,3 3,6 4,7'});const d=L.dVals();
  L.apply('fit',{data:'1,3 2,5 3,4 4,6 5,7',px:5});
  return {f:[f.b,f.a,f.sse,f.r2,f.f,f.yhat,f.inrange,f.esum],f20:[f20.yhat,f20.inrange],l:[l.sseUser,l.sseLS],rs:[rs.r2,rs.shape],d:[d.bxy,d.byx,d.prod,d.r2]};});
 // 平均の点に留める版（教科書 13.2）：想定する故障＝動かす前や行き過ぎる前に答えを言う、線が平均の点からずれる、高さを動かしたあとの傾きで軸が図の外へ替わる、最小を通り過ぎたあと戻る先を言わない、元の版まで変わる
 const h=await p.evaluate(()=>{const L=window.__LAB__,$=i=>document.getElementById(i),D='20,30 22,34 24,35 26,40 28,41',up=()=>$('lm').parentNode.querySelectorAll('button')[1].click(),say=()=>$('lsay').textContent;
  L.apply('line',{data:D,m:1,pivot:1});const seq=[L.lVals().sseUser],first=say();for(let i=0;i<4;i++){up();seq.push(L.lVals().sseUser);}const atMin=say();up();seq.push(L.lVals().sseUser);const over=say();$('lm').parentNode.querySelectorAll('button')[0].click();const end=say(),hit=L.lVals().hit;
  const dash=document.querySelectorAll('#lbox line[stroke-dasharray]').length,hid=$('lc').parentNode.hidden;$('lfree').click();const fr=[L.lVals().c,$('lc').parentNode.hidden];$('lc').value=38;$('lc').dispatchEvent(new Event('input'));const ax=()=>$('laxis').getAttribute('cy'),a0=ax(),s0=L.lVals().sseUser;up();const ht=[s0,L.lVals().sseUser,L.lVals().c+24*L.lVals().m,ax()===a0,say().includes('20大きい')];$('lfree').click();ht.push(L.lVals().h,say().includes('これまでの最小は傾き1.4'));L.apply('line',{data:D,m:1.3,pivot:1});$('lm').value=1.5;$('lm').dispatchEvent(new Event('input'));ht.push(say().includes('さっきと同じ'));
  L.apply('line',{data:D,m:1,c:12});const o=[L.lVals().c,$('lc').parentNode.hidden,$('lmore').hidden,$('ldesc').hidden,$('lm').min,$('lm').max,$('lc').min,$('lc').max,$('lc').step,document.querySelectorAll('#lbox line[stroke-dasharray]').length,$('lsum').textContent.includes('最小二乗の直線')].join();
  L.apply('fit',{data:'1,3 2,5 3,4 4,6 5,7',px:5});return {seq,first,atMin,over,end,hit,dash,hid,fr,ht,o};});
 // ほかの版（自分で引く）：想定する故障＝軸の●が線の回る所とずれる、平均の点を軸にしたとき切片がずれる、切り替えで線が跳ぶ
 const g=await p.evaluate(()=>{const L=window.__LAB__,$=i=>document.getElementById(i),D='1,3 2,5 3,4 4,6 5,7',up=()=>$('lm').parentNode.querySelectorAll('button')[1].click(),pos=()=>['cx','cy'].map(k=>$('laxis').getAttribute(k)).join();
  L.apply('line',{data:D,m:0.5,c:4});const a=pos();up();const b=pos();L.apply('line',{data:D,m:0.8,pin:1});const q=[L.lVals().sseUser],e=pos();up();q.push(L.lVals().sseUser);up();q.push(L.lVals().sseUser);const f=pos(),hid=$('lc').parentNode.hidden;$('lpin').click();const c=[L.lVals().c,+$('lc').value,$('lc').parentNode.hidden];L.apply('line',{data:D,m:1,c:-1});const out=[!$('laxis'),$('lbox').textContent.includes('いまは図の外')].every(Boolean);L.apply('fit',{data:D,px:5});return {out,same:a===b,same2:e===f,diff:a!==e,q,hid,c};});
 const gok=g.out&&g.same&&g.same2&&g.diff&&g.hid&&[2,1.9,2].every((v,i)=>Math.abs(g.q[i]-v)<1e-9)&&Math.abs(g.c[0]-2)<1e-9&&g.c[1]===2&&!g.c[2];if(!gok)console.log(JSON.stringify(g));
 const hok=gok&&h.seq.every((v,i)=>Math.abs(v-[10,7.2,5.2,4,3.6,4][i])<1e-9)&&!/いちばん小さい。/.test(h.first+h.atMin+h.over)&&h.end.includes('ここがいちばん小さい')&&h.hit===0&&h.dash===1&&h.hid&&h.over.includes('これまでの最小は傾き1.4')&&Math.abs(h.ht[0]-23.6)<1e-9&&Math.abs(h.ht[1]-24)<1e-9&&Math.abs(h.ht[2]-38)<1e-9&&h.ht[3]&&h.ht[4]&&h.ht[5]===36&&h.ht[6]&&h.ht[7]&&Math.abs(h.fr[0]-2.4)<1e-9&&!h.fr[1]&&h.o==='12,false,true,false,-5,5,-20,20,0.1,1,true';
 if(!hok)console.log(JSON.stringify(h));
 // 教科書 13.2 のハンズオン：想定する故障＝行きすぎる前に「戻した」と数える、途中の最小（1.4）を最後の手順に数える。共通の故障は hands_check.js
 const hd=[await hands(p,'reg__ch13-line',"1つ",[["lm",0.8],["lm",1.4],["lm",1.7,1],["lm",1.5],["lm",1.4,1],["lm",1.6],["lm",1.4]]),await hands(p,'reg__ch13-line',null,[["lm",0.8],["lm",1.4],["lm",1.7,1],["lm",1.5],["lm",1.4,1],["lm",1.6],["lm",1.4]])];await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-reg.html'));
 const hdok=hd.join('\n')===['0,1,1,1,1,2,2,2,3|1|true|✓|予想は「1つ」。いちばん合う線が通る点は、1つもなかった。','0,0,0,0,1,1,1,2|1|true|−|いちばん合う線が通る点は、1つもなかった。'].join("\n");if(!hdok)console.log(hd.join('\n'));
 const c=await p.$('#fbox circle.pt[data-i="4"]');const bb=await c.boundingBox();
 await p.mouse.move(bb.x+bb.width/2,bb.y+bb.height/2);await p.mouse.down();await p.mouse.move(bb.x+bb.width/2,bb.y+150,{steps:6});await p.mouse.up();
 const after=await p.evaluate(()=>window.__LAB__.fVals().b);
 console.log(JSON.stringify(r),after);
 const n=(x,y,t=1e-4)=>Math.abs(x-y)<=t;
 const ok=n(r.f[0],0.9,1e-9)&&n(r.f[1],2.3,1e-9)&&n(r.f[2],1.9,1e-9)&&n(r.f[3],0.81,1e-9)&&n(r.f[4],12.789474)&&n(r.f[5],6.8,1e-9)&&r.f[6]==='範囲内'&&n(r.f[7],0,1e-9)
  &&n(r.f20[0],20.3,1e-9)&&r.f20[1]==='外挿'&&n(r.l[0],4.75,1e-9)&&n(r.l[1],1.9,1e-9)&&n(r.rs[0],0.907801)&&r.rs[1]==='山形'
  &&n(r.d[0],1.8,1e-9)&&n(r.d[1],0.529412)&&n(r.d[2],r.d[3],1e-9)&&after<0.9-0.1&&hok&&hdok;
 console.log(ok?'✅ 数値の検算 OK':'❌ 数値が想定と違う');await b.close();process.exit(ok?0:1);})();
