// ハンズオン（labkit の hands。教科書の章につなぐ版）の共通の確かめ。各ラボの check.js から呼ぶ。
// 想定する故障：手順が済む前に「つまり」を言う、指で通り過ぎただけの値を数える、手順が進むとつまみの位置が動く、先に動かした人の予想を聞き直す、今の段でない手順を見せる、
// つまみの上に置いた動く数（けた数）で行が折れて、つまみが下がる（幅で出たり出なかったりするので、予想する道のとき、320〜400を1pxずつ、つまみの全部の値で見る）
// seq＝[つまみの id, 値, 指を付けたままか]。返す字：済んだ手順の数の並び|つまみの位置の種類の数|「つまり」が、全部済んだときにだけ出たか|1番の印|最後の答えの文
const path=require('path');
module.exports=async(p,ver,pick,seq)=>{await p.goto('file://'+path.resolve(__dirname,`../out/labs/LAB-${ver}.html`));
 const out=await p.evaluate(({pick,seq})=>{const $=i=>document.getElementById(i),H=()=>[...document.querySelectorAll('#lk-hands li')],n=()=>H().filter(e=>e.classList.contains('done')).length,all=H().length,skip=()=>H()[0].classList.contains('skip')?1:0;
  const top=()=>Math.round($(seq[0][0]).getBoundingClientRect().top+scrollY),t=[n()],y=[top()];let ok=true;
  const see=()=>{t.push(n());y.push(top());const fin=n()+skip()===all,end=$('lk-end');ok=ok&&end.classList.contains('on')===fin&&(fin||!end.querySelector('.lk-hans'));const at=$('lk-hat');if(at){const v=[...at.children].map(e=>getComputedStyle(e).visibility==='visible'),i=H().findIndex(e=>e.getAttribute('aria-current')==='step');ok=ok&&v.filter(Boolean).length===1&&v[i<0?all:i];}};
  const opt=()=>[...document.querySelectorAll('.lk-hopt button')].find(b=>b.textContent===pick);if(pick){opt().click();see();}
  for(const [id,v,drag] of seq){const ev=(k,C=Event)=>$(id).dispatchEvent(new C(k,{bubbles:true}));if(drag)ev('pointerdown',PointerEvent);$(id).value=v;ev($(id).tagName==='SELECT'?'change':'input');if(!drag)ev('pointerup',PointerEvent);see();}
  return [t.join(),new Set(y).size,ok,document.querySelector('#lk-hands .lk-hno').textContent,(document.querySelector('.lk-hans')||{}).textContent].join('|');},{pick,seq});
 if(!pick)return out;const vp=p.viewportSize(),moved=[];
 for(let w=320;w<=400;w++){await p.setViewportSize({width:w,height:640});const k=await p.evaluate(ids=>{const S=new Set();for(const id of ids){const e=document.getElementById(id);if(e.tagName==='SELECT'){for(const o of e.options){e.value=o.value;e.dispatchEvent(new Event('change',{bubbles:true}));S.add(Math.round(document.getElementById(ids[0]).getBoundingClientRect().top+scrollY));}continue;}for(let v=+e.min;v<=+e.max+1e-9;v+=+e.step){e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));S.add(Math.round(document.getElementById(ids[0]).getBoundingClientRect().top+scrollY));}}return S.size;},[...new Set(seq.map(s=>s[0]))]);if(k>1)moved.push(w);}
 if(vp)await p.setViewportSize(vp);return out+(moved.length?`|幅${moved[0]}〜${moved[moved.length-1]}でつまみが動く`:'');};
