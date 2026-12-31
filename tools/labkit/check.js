// 手順の判定を設定（tool.yaml の steps の when）だけで書いたハンズオンの確かめ。共通の故障は tools/hands_check.js。
// ここだけの故障：when の名前・値の書き誤り（手順が済まない、線の手前で済む）、{名前} が文に残る、予想の前に答えの図・数が見える（wait）、答えを先に言う文が「くわしく」の外に残る
// 済んだ数の並びは、線の手前（まだ済まない）→ 線（済む）の順に動かして見る。分かった数（rec）は、章の本文の数か手で計算した数と照らす
const {chromium}=require('playwright');const path=require('path');const hands=require('../hands_check.js');
const V=[ // 版, 予想, 動かし方, 済んだ数の並び, 分かった数
 ['scale__ch05-unit','2倍',[['ukind','money'],['ukind','wt'],['ukind','year']],'0,1,1,2,3','重さは/どれも2倍|1.005倍と/2.000倍'],
 ['scale__ch05-likert','−1点',[['l1',-1],['l1',-1.1,1],['l1',-1.1]],'0,1,1,1,2','A店が上に/−1.1点'],
 ['ratio__ch06-base','上がる',[['brate',51],['brate',50],['brate',100,1],['brate',99],['brate',100]],'0,1,1,2,2,2,3','50%で/900円|100%で/450円'],
 ['ratio__ch06-chain','25%',[['cr2',-19],['cr2',-20],['cr2',-25,1],['cr2',-25]],'0,1,1,2,2,3','−20%で/80パック|−25%で/75パック'],
 ['ratio__ch06-point','50%',[['pp1',20],['pp2',21],['pp2',22]],'0,1,1,1,2','前20%なら/＋10%'],
 ['ts__ch06-growth','高い',[['g3',0],['g3',20],['g3',-40]],'0,1,1,2,3','20%で/ずれ1.2|−40%で/ずれ14.2'],
 ['ts__ch06-plan','減っていく',[['gk','1'],['gk','3'],['g2',0]],'0,1,1,2,3','3期先で/差27.34|2期目0%/差17.4'],
 ['dist__ch07-bins','低くなる',[['hw','1'],['hw','5'],['hw','20']],'0,1,1,2,3','10個の柱/最高5日|3個の柱/最高13日'],
 ['center__ch08-means','縮む',[['na',7.5],['na',8],['na',0.5]],'0,1,1,2,3','a＝8で/差0|a＝0.5で/差3.31'],
 ['center__ch08-move','両方',[['mtop',39],['mtop',40]],'0,1,1,2','平均6.3/中央値2.5'],
 ['count__ch15-comb','6分の1',[['lr',2],['lr',3],['lrole','なし'],['lr',2]],'0,1,1,1,2,3','3人では/120通り|2人では/45通り']];
(async()=>{const b=await chromium.launch();let bad=0;
 await Promise.all(V.map(async([v,pick,seq,want,rec])=>{const p=await b.newPage({viewport:{width:375,height:640}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
  const got=await hands(p,v,pick,seq),skip=(await hands(p,v,null,seq)).split('|');
  const r=await p.evaluate(()=>({rec:[...document.querySelectorAll('.lk-hrec')].slice(1).map(e=>e.textContent.replace('\n','/')).join('|'),raw:/[{}]/.test(['lk-read','lk-end','lk-hands','lk-hat'].map(i=>document.getElementById(i).textContent).join()),over:document.documentElement.scrollWidth-innerWidth}));
  await p.reload();const w=await p.evaluate(()=>{const c=JSON.parse(JSON.stringify(window.__LAB__.LK.cfg.hands)),vis=()=>(c.wait||[]).map(i=>getComputedStyle(document.getElementById(i)).visibility),t=()=>document.getElementById('lk-read').textContent.startsWith('予想を'),a=[vis(),t()];document.querySelector('.lk-hopt button').click();return !(c.wait||[]).length||(a[0].every(x=>x==='hidden')&&a[1]&&vis().every(x=>x==='visible')&&!t());});
  const g=got.split('|'),ok=!errs.length&&g[0]===want&&g[1]==='1'&&g[2]==='true'&&g[3]==='✓'&&g.length===5&&g[4].startsWith(`予想は「${pick}」。`)&&skip[2]==='true'&&skip[3]==='−'&&skip[4]&&!skip[4].startsWith('予想')&&r.rec===rec&&!r.raw&&r.over<=0&&w;
  if(!ok){bad++;console.log('❌ '+v,JSON.stringify({got,skip,r,w,errs}));}await p.close();}));
 console.log(bad?'❌ ハンズオンの版 '+bad+' 件':'✅ ハンズオン（設定で書いた版）OK');await b.close();process.exit(bad?1:0);})();
