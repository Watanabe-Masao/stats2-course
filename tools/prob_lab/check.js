// 確率ラボの数値の検算（ベイズ：18÷67、6.7%、2÷933、18÷27.8、1.8%、2/3、16.2÷18.65）：本文・問題に書いた値とラボの計算が一致するか
const {chromium}=require('playwright');const path=require('path');const hands=require('../hands_check.js');
(async()=>{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-prob.html'));
 const r=await p.evaluate(()=>{const L=window.__LAB__,set=(id,v)=>{document.getElementById(id).value=v;};
  set('da','even');set('db','ge4');const d1=L.dVals();set('da','odd');set('db','le3');const d2=L.dVals();set('da','one');set('db','six');const d3=L.dVals();
  set('ra',50);set('rb',40);set('rab',20);const r1=L.rVals();set('ra',40);set('rb',30);set('rab',10);const r2=L.rVals();set('ra',70);set('rb',60);set('rab',50);const r3=L.rVals();
  const at=(a,b,n)=>{set('ta',a);set('tb',b);set('tn',n);return L.tVals();};
  const u=(r,b,rep)=>{set('ur',r);set('ub',b);set('urep',rep);return L.uVals();};const u1=u(2,3,'なし'),u2=u(2,3,'あり'),u3=u(3,2,'なし'),u4=u(2,8,'なし'),u5=u(3,7,'なし');
  const x=(a,b,c,d)=>{set('xa',a);set('xb',b);set('xc',c);set('xd',d);return L.xVals();};const bz=(p,se,f,t)=>{set('bp',p);set('bs',se);set('bf',f);set('bt',String(t));return L.bVals();};const b1=bz(2,90,5,1),b2=bz(2,90,1,1),b3=bz(40,3,1,1),b4=bz(2,90,5,2),b5=bz(10,90,5,1);
  const x1=x(12,28,6,54),x2=x(16,24,18,42),x3=x(24,6,28,42);
  return {u1:[u1.cond,u1.both,u1.second,u1.br],u2:[u2.both,u2.indep],u3:u3.both,u4:u4.second,u5:u5.both,x1:[x1.condBA,x1.condBnA],x2:[x2.condBA,x2.condBnA,x2.pB,x2.indep],x3:x3.condAB,b1:[b1.post,b1.total,b1.postNeg,b1.tpn,b1.fpn],b2:b2.post,b3:[b3.total,b3.post],b4:[b4.post,b4.tpn,b4.fpn],b5:b5.post,d1:d1.union,d2:d2.union,d3:d3.excl,r1:[r1.union,r1.none],r2:[r2.union,r2.none],r3:r3.lo,t2:at(1,6,2).atleast,t3:at(1,6,3).atleast,t10:at(1,10,10).atleast,t10n:at(1,10,10).naive};});
 // クロス集計の独立：想定する故障＝0人の行があると逆の答えになる、「求められない」が NaN% になる。割合の比べでも積でも決まる所（両方の行に人がいる）は、割合を分数のまま比べて照らす（ラボの式と別の道）
 const z=await p.evaluate(()=>{const L=window.__LAB__,$=i=>document.getElementById(i),at=(a,b,c,d)=>{L.LK.setRange('xa',a);L.LK.setRange('xb',b);L.LK.setRange('xc',c);L.LK.setRange('xd',d);return L.xVals().indep;};
  let bad=0;for(let a=0;a<5;a++)for(let b=0;b<5;b++)for(let c=0;c<5;c++)for(let d=0;d<5;d++){const w=a+b&&c+d?(a*(c+d)===c*(a+b)?'はい':'いいえ'):a+b+c+d?'はい':'—';if(at(a,b,c,d)!==w)bad++;}
  const say=(a,b,c,d)=>{at(a,b,c,d);$('xd').dispatchEvent(new Event('input',{bubbles:true}));return $('xsum').textContent;};return {bad,s:[say(0,0,3,4),say(3,4,0,0),say(0,0,0,0),say(16,24,18,42)]};});
 const zok=z.bad===0&&z.s[0].includes('A の確率は0なので、A と B は独立')&&z.s[1].includes('A の確率は1なので')&&z.s.slice(0,2).every(t=>t.includes('この表からは分からない'))&&z.s[2].includes('確率を考えられない')&&!z.s[2].includes('独立')&&z.s[3].includes('独立ではない')&&z.s.every(t=>!t.includes('NaN'));if(!zok)console.log(JSON.stringify(z));
 // 教科書の版（第16章 16.6・16.8）：想定する故障＝気づく前に「つまり」を言う、片側の袋だけで言う、10回を見ずに言う、線をまたぐ回数がずれる（28回と29回）、指で通り過ぎただけの袋・10回を「見た」と数える、出た「つまり」が戻すと消える、元の版の画面・つまみの上限まで変わる。
 // あとの人の確率は、玉を1個ずつ区別した全部の並べ方を数えて照らす（ラボの式と別の計算）
 const c=await p.evaluate(()=>{const L=window.__LAB__,$=i=>document.getElementById(i),go=(k,v,drag)=>{const ev=(t,C=Event)=>$(k).dispatchEvent(new C(t,{bubbles:true}));if(drag)ev('pointerdown',PointerEvent);$(k).value=v;ev('input');if(!drag)ev('pointerup',PointerEvent);};
  const cnt=(r,b)=>{let h=0,t=0;for(let i=0;i<r+b;i++)for(let j=0;j<r+b;j++)if(i!==j){t++;if(j<r)h++;}return h/t;};
  L.LK.show('urn');const S={r:2,b:3,rep:'なし',seek:1};L.apply('urn',S);
  let same=true;for(let i=1;i<=10;i++)for(let j=1;j<=10;j++){go('ur',i);go('ub',j);const w=[...document.querySelectorAll('.useg')].map(e=>+e.getAttribute('width')),tail=w.slice(1).reduce((x,y)=>x+y,0)/324;same=same&&Math.abs(tail-cnt(i,j))<1e-9&&Math.abs(w[0]/324-i/(i+j))<1e-9;}
  L.apply('urn',{r:2,b:3,rep:'なし'});const uo=[$('useek').hidden,$('umore').hidden,$('upick').hidden,!!$('uplot').closest('details')].join();
  L.LK.show('atleast');L.apply('atleast',{a:1,b:10,n:1,seek:95});go('tn',10);const m10=$('tseek').textContent.includes('約35人');L.apply('atleast',{a:1,b:6,n:2});return {same,uo,m10,to:[$('tn').max,$('tseek').hidden,$('tplot').hidden,$('ta').closest('.lk-step').style.display].join()};});
 // 本物のマウスで：つまみを動かして元の値へ戻して離す（change が来ない）→ ＋ で進める。想定する故障＝「動かしている途中」のまま、ボタンで見た値が数えられない
 const back=async(v,id,plus,n)=>{await p.goto('file://'+path.resolve(__dirname,`../../out/labs/LAB-prob__${v}.html`));const e=p.locator('#'+id);await e.scrollIntoViewIfNeeded();const b0=await e.boundingBox(),v0=+await e.inputValue(),mn=+await e.getAttribute('min'),mx=+await e.getAttribute('max'),y=b0.y+b0.height/2,X=k=>b0.x+13+(b0.width-26)*(k-mn)/(mx-mn);
  await p.mouse.move(X(v0),y);await p.mouse.down();const mid=v0+Math.round((mx-mn)/2);await p.mouse.move(X(mid),y,{steps:8});const far=+await e.inputValue();await p.mouse.move(X(v0),y,{steps:8});const home=+await e.inputValue();await p.mouse.up();
  for(let i=0;i<n;i++)await p.locator('#'+plus).locator('xpath=..').getByRole('button',{name:/を上げる/}).click();
  return [far>v0,home===v0,await p.locator('#lk-hands li.done').count()].join();};
 c.back=[await back('ch16-urn','ub','ur',4),await back('ch16-atleast','tn','tn',39)];
 // ハンズオンの共通の確かめ（hands_check.js）と、版ごとの線：赤が青より多い・はじめと別の少ない袋（同じ数の袋は、どちらにも数えない）、ちょうど10回、28回と29回
 c.hd=[await hands(p,'prob__ch16-urn','先の人',[['ub',3],['ub',2],['ur',6,1],['ub',4],['ur',2]]),await hands(p,'prob__ch16-urn',null,[['ub',5,1],['ub',6],['ur',7]]),await hands(p,'prob__ch16-atleast','10人',[['tn',9],['tn',10,1],['tn',28],['tn',29],['tn',10]]),await hands(p,'prob__ch16-atleast',null,[['tn',10],['tn',30]])];
 const HD=['0,1,1,1,1,2,3|1|true|✓|予想は「先の人」。試した袋では、どれも、先の人とあとの人の当たりやすさは同じだった。','0,0,1,2|1|true|−|試した袋では、どれも、先の人とあとの人の当たりやすさは同じだった。','0,1,1,1,1,2,3|1|true|✓|予想は「10人」。10回引いても、1回も当たらない人は約35人。','0,1,2|1|true|−|10回引いても、1回も当たらない人は約35人。'].join('\n');
 // 初めの袋で「同じ」が先に見えると、予想にならない：決めるまで、あとの人は「？」
 await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-prob__ch16-urn.html'));c.q=await p.evaluate(()=>{const t=()=>document.getElementById('useek').textContent.includes('？'),a=t();document.querySelector('.lk-hopt button').click();const b=t(),e=document.getElementById('ub'),ev=(k,C=Event)=>e.dispatchEvent(new C(k,{bubbles:true}));for(const v of [4,5,6,7]){ev('pointerdown',PointerEvent);e.value=v;ev('input');}ev('pointerup',PointerEvent);return [a,b,document.querySelectorAll('#ulog tr').length-1].join();});   // 指で通り過ぎた袋は、試した袋に並べない（はじめの袋と、離した袋の2つ）
 // クロス集計の版：想定する故障＝つまみの上限より大きい数を渡すと、黙って上限に切られる（Q-U12-012 の良品931が500になり、合計が569になった。答えは931を使わないので「予測どおり」のままで、test_labs では見つからない）
 await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-prob__Q-U12-012.html'));
 c.x=await p.evaluate(()=>['xa','xb','xc','xd'].map(i=>document.getElementById(i).value).join());
 // 500を超えない版まで上限が1000になると、指で合わせにくくなる（動かす役の W1）
 c.xm=[];for(const v of ['','__s3-bayes','__s1-table']){await p.goto('file://'+path.resolve(__dirname,`../../out/labs/LAB-prob${v}.html`));c.xm.push(await p.evaluate(()=>document.getElementById('xd').max));}
 // 教科書の版（第17章 17.4。ハンズオン）：想定する故障＝手順が済む前に「つまり」を言う、線をまたぐ所がずれる（33%と34%）、指で通り過ぎただけで届いたと数える、届く前に「戻した」と数える、
 // 手順が済むたびにつまみの位置が動く、先に動かした人の予想を聞き直す、元の版のつまみ・画面まで変わる。棒の長さは、10万個を割合どおりに数えて照らす（ラボの式と別の計算）
 await p.setViewportSize({width:360,height:640});c.b=[];
 for(const pick of [true,false]){await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-prob__ch17-base.html'));
  c.b.push(await p.evaluate(pick=>{const $=i=>document.getElementById(i),go=(v,drag)=>{const ev=(t,C=Event)=>$('bp').dispatchEvent(new C(t,{bubbles:true}));if(drag)ev('pointerdown',PointerEvent);$('bp').value=v;ev('input');if(!drag)ev('pointerup',PointerEvent);};
   const n=()=>document.querySelectorAll('#lk-hands li.done').length,top=()=>Math.round($('bp').getBoundingClientRect().top+scrollY),t=[n()],y=[top()],cur=()=>[...document.querySelectorAll('#lk-hands li')].findIndex(e=>e.getAttribute('aria-current')==='step'),first=['約27%','不良品 18個','良品 49個'].every(x=>$('bseek').textContent.includes(x))&&cur()===0,opt=document.querySelectorAll('.lk-hopt button');
   const at=(v,d)=>{go(v,d);t.push(n());y.push(top());};if(pick)opt[1].click();at(3);at(33);const near=['bseek','bcalc'].every(i=>$(i).innerHTML.includes('約89.9%')&&!$(i).innerHTML.includes('約90%'));
   at(34,1);at(34);const early=$('lk-end').textContent.includes('検品の成績は同じ');if(!pick)opt[1].click();at(3);at(2,1);at(pick?2:1);const no1=document.querySelector('.lk-hno').textContent;
   let same=true;for(let k=1;k<=50;k++){go(k);const h=k*1000*90/100,m=(100000-k*1000)*5/100,w=+document.querySelectorAll('#bseek svg rect')[1].getAttribute('width');same=same&&Math.abs(w/324-h/(h+m))<1e-9;}
   const e=$('lk-end').textContent;return [t.join(),new Set(y).size,first,near,early,e.includes('検品の成績は同じ'),e.includes('予想は「15%」'),e.includes('34%から'),same,no1,cur()].join('|');},pick));}
 await p.goto('file://'+path.resolve(__dirname,'../../out/labs/LAB-prob.html'));
 c.bo=await p.evaluate(()=>{const L=window.__LAB__,$=i=>document.getElementById(i);L.LK.show('bayes');L.apply('bayes',{prior:2,sens:90,fpr:5,seek:90});L.apply('bayes',{prior:.5,sens:90,fpr:5});return [$('bp').value,$('bp').max,$('bseek').hidden,$('bplot').hidden,$('btimes').style.display,$('bs').closest('.lk-step').style.display,!!$('lk-hands')].join('|');});
 await p.setViewportSize({width:320,height:700});c.over=[];for(const v of ['ch16-urn','ch16-atleast','ch17-base']){await p.goto('file://'+path.resolve(__dirname,`../../out/labs/LAB-prob__${v}.html`));c.over.push(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth));}
 r.c=c;const cok=c.x==='18,2,49,931'&&c.xm.join()==='500,1000,500'&&c.b[0]==='0,1,1,1,2,2,2,3|1|true|true|false|true|true|true|true|✓|-1'&&c.b[1]==='0,0,0,0,1,1,1,2|1|true|true|false|true|false|true|true|−|-1'&&c.bo==='0.5|100|true|false|||false'&&c.same&&c.uo==='true,true,false,false'&&c.q==='true,false,2'&&c.hd.join('\n')===HD&&c.m10&&c.back.join('|')==='true,true,1|true,true,2'&&c.over.every(x=>x<=0)&&c.to==='10,true,false,';
 console.log(JSON.stringify(r));
 const n=(a,b,e=1e-9)=>Math.abs(a-b)<e;
 const ok=zok&&cok&&n(r.d1,2/3)&&n(r.d2,2/3)&&r.d3==='はい'&&r.r1[0]===70&&r.r1[1]===30&&r.r2[0]===60&&r.r2[1]===40&&r.r3===30&&n(r.t2,11/36)&&n(r.t3,91/216)&&n(r.t10,1-0.9**10)&&n(r.t10n,1)&&n(r.u1[0],1/4)&&n(r.u1[1],1/10)&&n(r.u1[2],2/5)&&n(r.u1[3],3/10)&&n(r.u2[0],4/25)&&r.u2[1]==='はい'&&n(r.u3,3/10)&&n(r.u4,0.2)&&n(r.u5,1/15)&&n(r.x1[0],30)&&n(r.x1[1],10)&&n(r.x2[0],40)&&n(r.x2[1],30)&&n(r.x2[2],34)&&r.x2[3]==='いいえ'&&n(r.x3,24/52*100)&&n(r.b1[0],18/67*100)&&n(r.b1[1],6.7)&&n(r.b1[2],2/933*100)&&n(r.b1[3],18)&&n(r.b1[4],49)&&n(r.b2,18/27.8*100)&&n(r.b3[0],1.8)&&n(r.b3[1],200/3)&&n(r.b4[0],16.2/18.65*100)&&n(r.b4[1],16.2)&&n(r.b4[2],2.45)&&n(r.b5,200/3);
 console.log(ok?'✅ 数値の検算 OK':'❌ 数値が想定と違う');await b.close();process.exit(ok?0:1);})();
