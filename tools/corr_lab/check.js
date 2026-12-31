// 相関ラボの数値の検算：本文・問題に書いた値とラボの計算が一致するか。点のドラッグで値が動くか
const {chromium}=require('playwright');const path=require('path');const hands=require('../hands_check.js');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:380,height:900}});await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-corr.html'));
 const r=await p.evaluate(()=>{const L=window.__LAB__,LK=L.LK,set=(id,v)=>LK.setRange(id,v);
  LK.show('scatter');const s=L.sVals();
  LK.show('unit');set('ua',1.8);set('ub',32);set('uc',1);const u=L.uVals();
  LK.show('strata');set('td',4);const t=L.tVals();
  LK.show('partial');set('pxy',0.8);set('pxz',0.8);set('pyz',0.8);const pp=L.pVals();
  LK.show('range');set('rmin',8);const g=L.rVals();
  LK.show('rtest');set('qr',0.5);set('qn',20);const q=L.qVals();
  LK.show('scatter');
  return {s:[s.sxy,s.cov,s.r,s.vsum],u:[u.cov,u.r],t:[t.r,t.rA,t.rB,t.rp],p:pp.rp,g:[g.r,g.n,g.rAll],q:[q.t,q.crit,q.decision]};});
 // 1つの点だけを動かす版（教科書 12.2）：想定する故障＝符号が変わる前に「つまり」を言う、割り方が本文（n）とずれる、元の版まで変わる
 const h=await p.evaluate(()=>{const L=window.__LAB__,LK=L.LK,$=i=>document.getElementById(i),down=k=>{const b=$('sv').parentNode.querySelectorAll('button')[0];for(let i=0;i<k;i++)b.click();},s=()=>[L.sVals().covn,$('ssay').textContent.includes('負になった')];
  L.apply('scatter',{data:'20,30 22,34 24,35 26,40 28,41',one:4,lo:20,name:'金曜',what:'個数',unit:'個',xlab:'x',ylab:'y'});const a=s();down(14);const z=s();down(1);const n=s();$('sv').parentNode.querySelectorAll('button')[1].click();n.push(s()[1]);
  L.apply('scatter',{data:'1,3 2,5 3,4 4,6 5,7'});return {a,z,n,o:[$('sone').hidden,$('smore').hidden,$('ssum').hidden,$('sbtn').hidden].join()};});
 const N=(x,y)=>Math.abs(x-y)<1e-9,hok=N(h.a[0],11.2)&&!h.a[1]&&N(h.z[0],0)&&!h.z[1]&&N(h.n[0],-0.8)&&h.n[1]&&!h.n[2]&&h.o==='true,true,false,false';if(!hok)console.log(JSON.stringify(h));
 // 教科書 12.2 のハンズオン：想定する故障＝ちょうど0（27個）を負と数える、答えの個数が、指を離した所の値になる。偏差の積の和は、金曜の個数を y とすると 4y−108（27で0、26で初めて負）
 const hd=[await hands(p,'corr__ch12-cov',"30個",[["sv",27],["sv",26,1],["sv",30],["sv",24]]),await hands(p,'corr__ch12-cov',null,[["sv",27],["sv",26,1],["sv",30],["sv",24]])];await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-corr.html'));
 const hdok=hd.join('\n')===['0,1,1,1,1,2|1|true|✓|予想は「30個」。負になるのは、金曜が41個から26個まで減ったとき。','0,0,0,0,1|1|true|−|負になるのは、金曜が41個から26個まで減ったとき。'].join("\n");if(!hdok)console.log(hd.join('\n'));
 const c=await p.$('#sbox circle.pt[data-i="4"]');const bb=await c.boundingBox();
 await p.mouse.move(bb.x+bb.width/2,bb.y+bb.height/2);await p.mouse.down();await p.mouse.move(bb.x+bb.width/2,bb.y+200,{steps:6});await p.mouse.up();
 const after=await p.evaluate(()=>window.__LAB__.sVals().r);
 console.log(JSON.stringify(r),after);
 const n=(x,y,t=1e-4)=>Math.abs(x-y)<=t;
 const ok=hok&&hdok&&n(r.s[0],9,1e-9)&&n(r.s[1],2.25,1e-9)&&n(r.s[2],0.9,1e-9)&&n(r.s[3],9.5,1e-9)
  &&n(r.u[0],4.05,1e-9)&&n(r.u[1],0.9,1e-9)
  &&n(r.t[0],0.69282)&&n(r.t[1],0,1e-12)&&n(r.t[2],0,1e-12)&&n(r.t[3],0,1e-9)
  &&n(r.p,0.444444)&&n(r.g[0],0.430793)&&r.g[1]===5&&n(r.g[2],0.859575)
  &&n(r.q[0],2.449490)&&r.q[1]===2.101&&r.q[2]==='棄却する'&&after<0.9-0.05;
 console.log(ok?'✅ 数値の検算 OK':'❌ 数値が想定と違う');await b.close();process.exit(ok?0:1);})();
