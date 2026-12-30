// 時系列ラボの数値の検算：本文・問題に書いた値とラボの計算が一致するか
const {chromium}=require('playwright');const path=require('path');const hands=require('../hands_check.js');
(async()=>{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-ts.html'));
 const r=await p.evaluate(()=>{const L=window.__LAB__;
  const ma=L.maOf([10,14,12,18,16],3,"center"),ma2=L.maOf([20,26,23,29,32],3,"center"),tr=L.maOf([10,14,12,18,16],3,"trail");
  const x=L.daily(6,2),r=Array.from({length:14},(_,i)=>L.acf(x,i+1));const y=L.daily(0,0),r0=Array.from({length:14},(_,i)=>L.acf(y,i+1));
  const big=L.daily(0,10),rb=Array.from({length:14},(_,i)=>L.acf(big,i+1));
  return {ma,ma2,tr,peak:r.indexOf(Math.max(...r))+1,r7:r[6],r1:r[0],peak0:Math.max(...r0.map(Math.abs)),trendPos:rb.every(v=>v>0)};});
 // 棒を押すとそのラグの散布図に替わるか（想定する故障：再描画で押した場所が外れる、k の取り違えで組の数がずれる。数の検算とは別に、画面の上の操作で確かめる）
 await p.evaluate(()=>{window.__LAB__.LK.show('acf');});await p.click('#aplot .lagbar[data-k="3"]');
 const lag=await p.evaluate(()=>({k:window.__LAB__.getLag(),n:document.querySelectorAll('#aplot svg:last-of-type circle').length}));
 r.lag=lag;
 // 章の値を渡す版（教科書 14.4）：想定する故障＝渡した値でなく元の系列を描く、中央で偶数の幅を選ぶと半端な窓で計算する、元の版の選び方が変わる
 const own=await p.evaluate(()=>{const L=window.__LAB__.LK,D="20,18,19,21,25,35,30,21,19,18",el=document.getElementById("mw"),go=(k,t)=>{el.value=k;el.dispatchEvent(new Event("input"));document.querySelector(`#mtype [data-v="${t}"]`).click();return L.value("count").v;};
  L.show("ma");window.__LAB__.apply("ma",{data:D,name:"x",k:7,type:"center"});const v=L.value("ma:3").v,c7=L.value("count").v,ce=go(8,"center"),te=go(8,"trail"),sel=document.getElementById("mdata"),under=document.getElementById("mplot").nextElementSibling.id,pick=x=>{sel.value=x;sel.dispatchEvent(new Event("change"));return L.value("count").v;};const qty=pick("qty"),again=pick("own");
  window.__LAB__.apply("ma",{series:"day",k:3,type:"center"});return {v,c7,ce,te,under,qty,again,own0:!!sel.querySelector('[value="own"]'),back0:document.getElementById("mplot").nextElementSibling.id,back:[...document.querySelectorAll("#mk button")].map(b=>b.textContent),slider:document.getElementById("mw").closest(".lk-step").style.display};});
 r.own=own;
 // 日数だけを動かす版（教科書 14.4）：想定する故障＝7日を見る前や、波が戻る前に「つまり」を言う、10日を先に見て7日へ来た人に言わない、差の数え方が本文の条件（content/datasets.yaml の day28）とずれる、つまみが出ない、元の版まで変わる
 const w=await p.evaluate(()=>{const L=window.__LAB__,$=i=>document.getElementById(i),D="20,18,19,21,25,35,30,21,19,18,23,26,37,31,20,21,21,22,27,38,33,23,20,22,24,27,39,34",go=k=>{$('mw').value=k;$('mw').dispatchEvent(new Event('input'));return $('wsay').textContent.includes('また波を打っている');};
  L.LK.show('ma');L.apply('ma',{data:D,k:3,type:'trail',period:7,ylab:'y'});const sw=[3,7,8,10,14].map(L.swing),vis=$('mw').closest('.lk-step').offsetHeight>0,before=go(7),after=go(8),g=$('wsay').textContent,end=go(14),low=go(5),bars=document.querySelectorAll('#wnow .wb').length;L.apply('ma',{data:D,k:3,type:'trail',period:7,ylab:'y'});const jump=go(10),jump7=go(7);
  L.apply('ma',{series:'day',k:3,type:'center'});return {sw,vis,s:[before,after,end,low,jump,jump7],g,bars,o:[$('wplot').hidden,$('wnow').hidden,$('mplot').hidden,$('mw').min].join()};});
 r.w=w;const wok=[12,9/7,2.75,4,15/14].every((v,i)=>Math.abs(w.sw[i]-v)<1e-9)&&w.vis&&w.s.join()==='false,true,false,false,false,false'&&w.g.includes('8日では')&&w.bars===5&&w.o==='true,true,false,2';
 // 教科書 14.4 のハンズオン：想定する故障＝13日・14日（波が小さい）を「また波を打つ」に数える、広い幅を先に見た人の手順が済まない
 const hd=[await hands(p,'ts__ch14-ma',"また波を打つ",[["mw",6],["mw",7,1],["mw",8],["mw",7]]),await hands(p,'ts__ch14-ma',null,[["mw",7],["mw",14],["mw",13],["mw",12]])];
 const hdok=hd.join('\n')===['0,1,1,1,2,3|1|true|✓|予想は「また波を打つ」。7日でほとんど平らになり、8日ではまた波を打った。','0,1,1,1,2|1|true|−|7日でほとんど平らになり、12日ではまた波を打った。'].join("\n");if(!hdok)console.log(hd.join('\n'));
 console.log(JSON.stringify(r));
 const near=(a,b)=>Math.abs(a-b)<0.005;
 const ok=wok&&hdok&&r.ma[0]===null&&near(r.ma[1],12)&&near(r.ma[2],44/3)&&near(r.ma[3],46/3)&&r.ma[4]===null&&near(r.ma2[1],23)&&near(r.ma2[2],26)&&near(r.ma2[3],28)
  &&r.tr[0]===null&&r.tr[1]===null&&near(r.tr[4],46/3)&&r.lag.k===3&&r.lag.n===53&&r.peak===7&&r.r7>0.5&&r.peak0<0.35&&r.trendPos
  &&near(own.v,24)&&own.c7===4&&own.ce===0&&own.te===3&&own.under==="msum"&&own.back0!=="msum"&&own.qty===3&&own.again===8&&!own.own0&&own.back.join()==="3点の平均,7点の平均"&&own.slider==="none";
 console.log(ok?'✅ 数値の検算 OK':'❌ 数値が想定と違う');await b.close();process.exit(ok?0:1);})();
