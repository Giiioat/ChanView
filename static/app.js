let DATA=null;
let TOTAL=0;      // total bars before replay truncation (slider max)
let CUR=null;       // current replay position (bars shown)
let LOAD_SEQ=0;     // discard stale replay responses
let stepTimer=null;
const SLIDER_MIN=30;
const sliderEl=()=>$('replay');
let sliderApi=null; // noUiSlider instance
function sliderMin(total){ return Math.min(SLIDER_MIN, Math.max(1,total||1)); }
function sliderSet(n){ if(sliderApi){ sliderApi.set(n); } }
function sliderRange(total){ return {min: sliderMin(total), max: Math.max(sliderMin(total), total||1)}; }
let VIEW=null;      // {start, lo, hi, L, R, T, B, iw, ih, W, H, len}
let HOVER=null;     // {x, y, idx} in canvas pixel coords + bar index
let CURSOR_TIME=null; // E1 shared cursor across charts (bar time string)
let MULTI=null;       // last /api/multi payload
const LEVELS_ORDER=['1m','5m','30m','daily','weekly'];
const $=id=>document.getElementById(id);
function clearFailedLoad(msg){
  // CR-032 UI-001: an error response must not leave the previous period's
  // chart visible under the new period selection. Clear data + replay
  // state + canvas so the failure state matches the current request.
  DATA=null; TOTAL=0; CUR=null; VIEW=null; HOVER=null;
  clearTimeout(stepTimer);
  const cv=$('chart');
  if(cv){ const ctx=cv.getContext('2d'); if(ctx) ctx.clearRect(0,0,cv.width,cv.height); }
  const meta=$('meta'); if(meta) meta.textContent='加载失败：当前周期无数据（旧图已清除）';
  const lab=$('replayLab'); if(lab) lab.textContent='已显示 0/0 根';
  const info=$('info'); if(info) info.textContent='错误: '+msg;
}
async function load(upto, atTime){
  if(atTime) CURSOR_TIME=atTime;
  const seq=++LOAD_SEQ;
  const code=$('code').value.trim()||'002466', count=$('count').value, period=$('period')?$('period').value:'daily';
  $('meta').textContent='加载中…';
  const url=`/api/analyze?code=${encodeURIComponent(code)}&count=${count}&period=${period}`+(CURSOR_TIME?`&at=${encodeURIComponent(CURSOR_TIME)}`:(upto?`&upto=${upto}`:''));
  const r=await fetch(url); const d=await r.json();
  if(seq!==LOAD_SEQ) return; // stale replay response, ignore
  if(d.error){clearFailedLoad(d.error);return;}
  DATA=d; draw(); renderInfo();
  // total_bars is pre-truncation length: slider max must stay at total so dragging
  // back then forward again works (bug was max=d.bars collapsing after truncation).
  TOTAL=d.total_bars||d.bars;
  CUR=upto?parseInt(upto):TOTAL;
  const rg=sliderRange(TOTAL);
  sliderApi.updateOptions({range: rg, start: CUR, step: 1}, false);
  CUR=Math.round(sliderApi.get());
  $('replayLab').textContent=`已显示 ${d.bars}/${TOTAL} 根 ${d.time_range[0]}~${d.time_range[1]}`;
  $('meta').textContent=`${d.code} ${(d.quote&&d.quote.name)||''} 来源=${d.source} 规则=${d.rules} 笔=${d.counts.pens} 线段=${d.counts.segments} 中枢=${d.counts.centers} 信号=${d.counts.signals}`;
}
function stepTo(n){
  if(!TOTAL) return;
  const min=sliderMin(TOTAL);
  n=Math.max(min, Math.min(TOTAL, Math.round(n)));
  CUR=n; sliderSet(n);
  $('replayLab').textContent='回放至 '+n+'/'+TOTAL+' 根…';
  clearTimeout(stepTimer);
  stepTimer=setTimeout(()=>{ if(n>=TOTAL) load(); else load(n); }, 120);
}
function bindStep(id, fn){
  const el=$(id); if(el) el.onclick=()=>fn();
}
bindStep('stepBack1', ()=>stepTo((CUR||TOTAL)-1));
bindStep('stepFwd1',  ()=>stepTo((CUR||TOTAL)+1));
bindStep('stepBack10',()=>stepTo((CUR||TOTAL)-10));
bindStep('stepFwd10', ()=>stepTo((CUR||TOTAL)+10));
bindStep('stepStart', ()=>stepTo(sliderMin(TOTAL||SLIDER_MIN)));
bindStep('stepEnd',   ()=>stepTo(TOTAL));
document.addEventListener('keydown', e=>{
  const tag=(e.target&&e.target.tagName)||'';
  if(tag==='INPUT'&&e.target.type==='text') return;
  if(e.key==='ArrowLeft'){ stepTo((CUR||TOTAL)-1); }
  else if(e.key==='ArrowRight'){ stepTo((CUR||TOTAL)+1); }
});
function draw(){
  const cv=$('chart'), ctx=cv.getContext('2d');
  const W=cv.width,H=cv.height; ctx.clearRect(0,0,W,H);
  const d=DATA; if(!d||!d.bars_data.length)return;
  const bars=d.bars_data;
  // focus last 320 bars for readability
  const start=Math.max(0,bars.length-320), view=bars.slice(start);
  let lo=Infinity,hi=-Infinity; view.forEach(b=>{lo=Math.min(lo,b.low);hi=Math.max(hi,b.high);});
  const pad=(hi-lo)*0.08+1e-9; lo-=pad; hi+=pad;
  const L=60,R=15,T=15,B=30, iw=W-L-R, ih=H-T-B;
  const X=i=>L+iw*(i-start)/Math.max(1,(view.length-1));
  const Y=p=>T+ih*(hi-p)/(hi-lo);
  VIEW={start, lo, hi, L, R, T, B, iw, ih, W, H, len: view.length};
  ctx.strokeStyle='#ddd'; ctx.fillStyle='#666'; ctx.font='11px sans-serif';
  for(let g=0;g<=5;g++){const p=lo+(hi-lo)*g/5,y=Y(p);ctx.beginPath();ctx.moveTo(L,y);ctx.lineTo(W-R,y);ctx.stroke();ctx.fillText(p.toFixed(2),8,y+4);}
  // centers
  (d.centers||[]).forEach(c=>{
    const s1=d.segments[c.seg_start], s2=d.segments[c.seg_end]; if(!s1||!s2)return;
    const x1=X(s1.start_chart_idx), x2=X(s2.end_chart_idx);
    ctx.fillStyle='rgba(36,113,163,0.15)'; ctx.fillRect(x1,Y(c.zg),x2-x1,Y(c.zd)-Y(c.zg));
    ctx.strokeStyle='#2471a3'; ctx.strokeRect(x1,Y(c.zg),x2-x1,Y(c.zd)-Y(c.zg));
    ctx.fillStyle='#2471a3'; ctx.fillText('中枢'+c.cid,x1+3,Y(c.zg)+12);
  });
  // candles
  view.forEach((b,i)=>{
    const x=X(start+i), up=b.close>=b.open;
    ctx.strokeStyle=up?'#c0392b':'#229954'; ctx.fillStyle=up?'#c0392b':'#229954';
    ctx.beginPath();ctx.moveTo(x,Y(b.high));ctx.lineTo(x,Y(b.low));ctx.stroke();
    const y1=Y(Math.max(b.open,b.close)),y2=Y(Math.min(b.open,b.close));
    ctx.fillRect(x-2,y1,4,Math.max(1,y2-y1));
  });
  // pens dashed
  ctx.setLineDash([4,4]); ctx.strokeStyle='#888';
  (d.pens||[]).forEach(p=>{ if(p.end_chart_idx<start)return; ctx.beginPath();ctx.moveTo(X(p.start_chart_idx),Y(p.start_price));ctx.lineTo(X(p.end_chart_idx),Y(p.end_price));ctx.stroke(); });
  ctx.setLineDash([]);
  // segments solid (endpoints; tails dashed)
  (d.segments||[]).forEach(s=>{
    ctx.strokeStyle= s.confirmed?'#c0392b':'#e67e22'; ctx.lineWidth=2;
    if(!s.confirmed)ctx.setLineDash([6,4]);
    ctx.beginPath();ctx.moveTo(X(s.start_chart_idx),Y(s.start_price));ctx.lineTo(X(s.end_chart_idx),Y(s.end_price));ctx.stroke();
    ctx.setLineDash([]); ctx.lineWidth=1;
  });
  // signals
  (d.signals||[]).forEach(s=>{
    if(s.chart_idx<start)return; const x=X(s.chart_idx),y=Y(s.price);
    const isBuy=s.side==='buy', isDiv=s.kind.includes('divergence');
    ctx.fillStyle= isDiv?'#e67e22':(isBuy?'#27ae60':'#c0392b');
    ctx.beginPath();
    if(isBuy){ctx.moveTo(x,y-14);ctx.lineTo(x-6,y-4);ctx.lineTo(x+6,y-4);}
    else{ctx.moveTo(x,y+14);ctx.lineTo(x-6,y+4);ctx.lineTo(x+6,y+4);}
    ctx.closePath();ctx.fill();
    ctx.fillStyle='#333'; ctx.font='10px sans-serif'; ctx.fillText(s.kind,x-18,y+(isBuy?-18:22));
  });
  ctx.fillStyle='#666'; ctx.fillText(view[0].time,L,H-8); ctx.fillText(view[view.length-1].time,W-90,H-8);
  // ---- mouse crosshair overlay ----
  if(HOVER && VIEW && DATA && DATA.bars_data){
    const v=VIEW, hx=Math.max(v.L,Math.min(v.W-v.R,HOVER.x)), hy=Math.max(v.T,Math.min(v.H-v.B,HOVER.y));
    const priceAtMouse = v.lo + (v.hi-v.lo)*(1-(hy-v.T)/v.ih);
    const idxAbs = HOVER.idx;
    const bar = (idxAbs!=null && idxAbs>=0 && idxAbs<DATA.bars_data.length) ? DATA.bars_data[idxAbs] : null;
    ctx.save();
    ctx.strokeStyle='#2471a3'; ctx.setLineDash([5,4]); ctx.lineWidth=1;
    ctx.beginPath(); ctx.moveTo(hx,v.T); ctx.lineTo(hx,v.H-v.B); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(v.L,hy); ctx.lineTo(v.W-v.R,hy); ctx.stroke();
    ctx.setLineDash([]);
    // price tag on right axis
    ctx.fillStyle='#2471a3'; const tag=priceAtMouse.toFixed(2);
    const tw=ctx.measureText(tag).width+10;
    ctx.fillRect(v.W-v.R+2, hy-9, tw, 18);
    ctx.fillStyle='#fff'; ctx.font='11px sans-serif'; ctx.fillText(tag, v.W-v.R+7, hy+4);
    // time tag on bottom axis
    if(bar){
      ctx.fillStyle='#2471a3'; const tt=bar.time; const tw2=ctx.measureText(tt).width+10;
      const tx=Math.max(v.L, Math.min(v.W-v.R-tw2, hx-tw2/2));
      ctx.fillRect(tx, v.H-v.B+3, tw2, 16);
      ctx.fillStyle='#fff'; ctx.fillText(tt, tx+5, v.H-v.B+15);
      // highlight hovered candle high/low
      ctx.strokeStyle='#2471a3'; ctx.lineWidth=1.5;
      ctx.strokeRect(hx-7, Y(bar.high), 14, Math.max(1,Y(bar.low)-Y(bar.high)));
    }
    ctx.restore();
  }
}
function renderInfo(){
  const d=DATA; let t='';
  t+=`周期 ${d.period||'daily'} 来源 ${d.source} 区间 ${d.time_range[0]} ~ ${d.time_range[1]}  校验: ${d.issues.length?d.issues.join('; '):'通过'}\n\n线段:\n`;
  d.segments.forEach((s,i)=>{t+=` #${i} ${s.direction==='up'?'向上':'向下'} 笔${s.pen_start}-${s.pen_end} 真实区间[${s.trough_price.toFixed(2)},${s.peak_price.toFixed(2)}] ${d.bars_data[s.start_chart_idx]?.time}~${d.bars_data[s.end_chart_idx]?.time} ${s.confirmed?'已确认':'未完成(尾部)'}\n`;});
  t+=`\n中枢:\n`; d.centers.forEach(c=>{t+=` #${c.cid} [${c.zd.toFixed(2)},${c.zg.toFixed(2)}] 线段${c.seg_start}-${c.seg_end}\n`;});
  t+=`\n背驰/买卖点:\n`; d.signals.forEach(s=>{t+=` ${s.kind} ${s.side} @${s.price.toFixed(2)} ${d.bars_data[s.chart_idx]?.time} (确认bar ${s.confirm_idx}) ${s.title}\n`+s.evidence.map(e=>'   - '+e).join('\n')+'\n';});
  if(!d.signals.length)t+=' (无)\n';
  $('info').textContent=t;
}
$('load').onclick=()=>load();
if($('period'))$('period').onchange=()=>{ CURSOR_TIME=null; load(); };
async function loadMulti(){
  const code=$('code').value.trim()||'002466'; const panel=$('multiPanel'); panel.style.display='block'; panel.textContent='多级别加载中…';
  try{
    const r=await fetch(`/api/multi?code=${encodeURIComponent(code)}`+(CURSOR_TIME?`&at=${encodeURIComponent(CURSOR_TIME)}`:'')); const d=await r.json(); renderMultiCharts(d);
    if(d.error){panel.textContent='错误: '+d.error;return;}
    let t=`级别链: 1分钟 → 5分钟 → 30分钟 → 日线 → 周线 (来源: ${JSON.stringify(d.sources)})\n\n各级别状态:\n`;
    for(const lv of ['1m','5m','30m','daily','weekly']){
      const L=d.levels[lv];
      if(!L){ const st=(d.level_status||{})[lv]; t+=` ${lv}: 无数据 (${st? `${st.status} err=${st.error||''} 原始=${st.raw_count} 清洗=${st.cleaned_count} 尝试=${JSON.stringify(st.providers||[])}`:'状态未知'})\n`; continue; }
      const p=L.posture||{};
      t+=` ${lv}: 笔${p.pens} 线段${p.segments} 中枢${p.centers} 信号${p.signals} 末信号=${p.last_signal? p.last_signal.kind+'@'+p.last_signal.price.toFixed(2):'(无)'} 末段=${p.last_segment? p.last_segment.direction+(p.last_segment.confirmed?'✓':'…(未确认)'):'-'}\n`;
    }
    t+=`\n区间套 (共${d.nesting.length}条链, 最近8条):\n`;
    d.nesting.slice(-8).forEach(c=>{
      t+=` [${c.side}] 起于${c.start_level} 深度${c.depth} → 最终 ${c.final_level} ${c.final_price.toFixed(2)} @${c.final_time}\n`;
      c.links.forEach(l=>{t+=`    ${l.level}: ${l.kind} @${l.price.toFixed(2)} 段[${l.seg_start_time} ~ ${l.seg_end_time}] 确认${l.confirm_time}\n`;});
    });
    t+=`\n级别联立 (最近12条):\n`;
    d.linkage.slice(-12).forEach(x=>{
      t+=` ${x.level} ${x.kind}(${x.side}) @${x.price.toFixed(2)} 确认${x.confirm_time} → ${x.linked?'✓联立通过':'✗联立冲突'}\n`;
      x.evidence.forEach(e=>{t+='    - '+e+'\n';});
    });
    panel.textContent=t;
  }catch(e){panel.textContent='多级别加载失败: '+e;}
}
if($('multiBtn'))$('multiBtn').onclick=loadMulti;
// noUiSlider init (offline-minified vendor copy, no CDN dependency at runtime)
(function initSlider(){
  const el=sliderEl(); if(!el || typeof noUiSlider==='undefined') return;
  sliderApi=noUiSlider.create(el, {
    start: 30, step: 1, connect: [true,false],
    range: {min: 30, max: 640},
    tooltips: { to: v=>Math.round(v)+' 根' }
  });
  sliderApi.on('slide', values=>{ stepTo(parseFloat(values[0])); });
  sliderApi.on('update', values=>{
    CUR=Math.round(parseFloat(values[0]));
  });
})();
// ---- mouse position: date/time, cursor price, hovered bar high/low ----
(function bindCursor(){
  const cv=$('chart'); if(!cv) return;
  function toCanvas(e){
    const r=cv.getBoundingClientRect();
    return {x:(e.clientX-r.left)*cv.width/r.width, y:(e.clientY-r.top)*cv.height/r.height};
  }
  cv.addEventListener('mousemove', e=>{
    if(!VIEW || !DATA || !DATA.bars_data.length) return;
    const {x,y}=toCanvas(e);
    const v=VIEW;
    // bar index from x position
    let idx=null;
    if(x>=v.L && x<=v.W-v.R){
      const frac=(x-v.L)/v.iw;
      idx=v.start + Math.round(frac*Math.max(0,v.len-1));
      idx=Math.max(0, Math.min(DATA.bars_data.length-1, idx));
    }
    HOVER={x,y,idx};
    if(idx!=null && DATA.bars_data[idx]) CURSOR_TIME=DATA.bars_data[idx].time;
    draw();
    if(MULTI) renderMultiCharts(MULTI);
    const info=$('cursorInfo');
    if(info){
      const priceAtMouse = (y>=v.T && y<=v.H-v.B) ? (v.lo + (v.hi-v.lo)*(1-(y-v.T)/v.ih)) : null;
      let s='';
      const bar = idx!=null ? DATA.bars_data[idx] : null;
      if(bar) s+=`时间 ${bar.time}　`;
      if(priceAtMouse!=null) s+=`鼠标价格 ${priceAtMouse.toFixed(2)}　`;
      if(bar) s+=`开 ${bar.open.toFixed(2)}　高 ${bar.high.toFixed(2)}　低 ${bar.low.toFixed(2)}　收 ${bar.close.toFixed(2)}　量 ${bar.volume}`;
      info.textContent = s || '—';
    }
  });
  cv.addEventListener('mouseleave', ()=>{
    HOVER=null; draw();
    const info=$('cursorInfo');
    if(info) info.textContent='鼠标悬停在图上：显示对应K线日期/时间、鼠标价格、高低价';
  });
})();

// ---- E1: synchronized multi-chart (shared CURSOR_TIME, at= replay, drill-down) ----
function drawMini(cv, d, title){
  if(!cv||!d||!d.bars_data||!d.bars_data.length) return;
  const ctx=cv.getContext('2d'), W=cv.width, H=cv.height;
  ctx.clearRect(0,0,W,H);
  const bars=d.bars_data;
  const start=Math.max(0,bars.length-320), view=bars.slice(start);
  let lo=Infinity,hi=-Infinity; view.forEach(b=>{lo=Math.min(lo,b.low);hi=Math.max(hi,b.high);});
  const pad=(hi-lo)*0.08+1e-9; lo-=pad; hi+=pad;
  const L=52,R=10,T=12,B=20, iw=W-L-R, ih=H-T-B;
  const X=i=>L+iw*(i-start)/Math.max(1,(view.length-1));
  const Y=p=>T+ih*(hi-p)/(hi-lo);
  ctx.fillStyle='#333'; ctx.font='11px sans-serif'; ctx.fillText(title, L, 11);
  ctx.strokeStyle='#ddd'; ctx.fillStyle='#888';
  for(let g=0;g<=3;g++){const pp=lo+(hi-lo)*g/3,y=Y(pp);ctx.beginPath();ctx.moveTo(L,y);ctx.lineTo(W-R,y);ctx.stroke();ctx.fillText(pp.toFixed(1),4,y+3);}
  (d.centers||[]).forEach(c=>{
    const s1=d.segments[c.seg_start], s2=d.segments[c.seg_end]; if(!s1||!s2)return;
    const x1=X(s1.start_chart_idx), x2=X(s2.end_chart_idx);
    ctx.fillStyle='rgba(36,113,163,0.15)'; ctx.fillRect(x1,Y(c.zg),x2-x1,Math.max(1,Y(c.zd)-Y(c.zg)));
  });
  view.forEach((b,i)=>{
    const x=X(start+i), up=b.close>=b.open;
    ctx.strokeStyle=up?'#c0392b':'#229954'; ctx.fillStyle=up?'#c0392b':'#229954';
    ctx.beginPath();ctx.moveTo(x,Y(b.high));ctx.lineTo(x,Y(b.low));ctx.stroke();
    const y1=Y(Math.max(b.open,b.close)),y2=Y(Math.min(b.open,b.close));
    ctx.fillRect(x-1,y1,3,Math.max(1,y2-y1));
  });
  ctx.lineWidth=1;
  (d.segments||[]).forEach(s=>{
    ctx.strokeStyle=s.confirmed?'#c0392b':'#e67e22';
    if(!s.confirmed)ctx.setLineDash([5,3]);
    ctx.beginPath();ctx.moveTo(X(s.start_chart_idx),Y(s.start_price));ctx.lineTo(X(s.end_chart_idx),Y(s.end_price));ctx.stroke();
    ctx.setLineDash([]);
  });
  (d.signals||[]).forEach(s=>{
    if(s.chart_idx<start)return; const x=X(s.chart_idx),y=Y(s.price);
    ctx.fillStyle=s.kind.includes('divergence')?'#e67e22':(s.side==='buy'?'#27ae60':'#c0392b');
    ctx.beginPath();
    if(s.side==='buy'){ctx.moveTo(x,y-9);ctx.lineTo(x-4,y-2);ctx.lineTo(x+4,y-2);}
    else{ctx.moveTo(x,y+9);ctx.lineTo(x-4,y+2);ctx.lineTo(x+4,y+2);}
    ctx.closePath();ctx.fill();
  });
  // synchronized cursor line at CURSOR_TIME (same moment all levels)
  if(CURSOR_TIME){
    let best=-1,bd=1e18;
    bars.forEach((b,i)=>{const dd=Math.abs(new Date(b.time)-new Date(CURSOR_TIME)); if(dd<bd){bd=dd;best=i;}});
    if(best>=start){
      const x=X(best);
      ctx.strokeStyle='#2471a3'; ctx.setLineDash([5,4]);
      ctx.beginPath();ctx.moveTo(x,T);ctx.lineTo(x,H-B);ctx.stroke();ctx.setLineDash([]);
      ctx.strokeRect(x-4,Y(bars[best].high),8,Math.max(1,Y(bars[best].low)-Y(bars[best].high)));
    }
  }
  ctx.fillStyle='#666'; ctx.fillText(view[0].time,L,H-5); ctx.fillText(view[view.length-1].time,W-100,H-5);
  return {start,L,R,T,B,iw,ih,lo,hi,bars};
}
function renderMultiCharts(d){
  MULTI=d;
  const box=$('multiCharts'); if(!box) return;
  box.style.display='block'; box.innerHTML='';
  LEVELS_ORDER.forEach(lv=>{
    const L=d.levels[lv];
    if(!L){ const st=(d.level_status||{})[lv]; const lab0=document.createElement('div'); lab0.className='miniLab'; lab0.textContent=`${lv} · 无数据 (${st? st.status+' '+((st.error||'')+'' ).slice(0,120):'状态未知'})`; box.appendChild(lab0); return; }
    const lab=document.createElement('div'); lab.className='miniLab';
    lab.textContent=`${lv} · ${L.source||''} · 末段=${L.posture&&L.posture.last_segment?L.posture.last_segment.direction:''} 末信号=${L.posture&&L.posture.last_signal?L.posture.last_signal.kind:''}`;
    const cv=document.createElement('canvas'); cv.className='mini'; cv.width=1200; cv.height=190; cv.dataset.level=lv;
    box.appendChild(lab); box.appendChild(cv);
    const info=drawMini(cv,L,lv);
    cv.addEventListener('mousemove', e=>{
      if(!info) return;
      const r=cv.getBoundingClientRect();
      const x=(e.clientX-r.left)*cv.width/r.width;
      const frac=Math.max(0,Math.min(1,(x-info.L)/info.iw));
      const idx=info.start+Math.round(frac*Math.max(0,info.bars.length-1-info.start));
      const bar=info.bars[Math.max(info.start,Math.min(info.bars.length-1,idx))];
      if(bar){ CURSOR_TIME=bar.time;
        // redraw all minis with shared cursor (no refetch: at= replay on demand)
        LEVELS_ORDER.forEach(l2=>{const c2=box.querySelector(`canvas[data-level="${l2}"]`); if(c2&&d.levels[l2]) drawMini(c2,d.levels[l2],l2);});
        const ci=$('cursorInfo'); if(ci) ci.textContent=`同步游标 ${CURSOR_TIME} （多图同刻）· ${lv} 开 ${bar.open.toFixed(2)} 高 ${bar.high.toFixed(2)} 低 ${bar.low.toFixed(2)} 收 ${bar.close.toFixed(2)}`;
      }
    });
    cv.addEventListener('click', ()=>{
      // drill-down: finer chart centered on cursor via main period switch
      if(CURSOR_TIME){ const sel=$('period'); if(sel){sel.value=lv; load(null, CURSOR_TIME);} }
    });
  });
  // executable causal nesting panel (D1) + formal linkage (D2)
  const ep=$('execPanel');
  if(ep){
    ep.style.display='block';
    let s=`<b>因果区间套可执行信号（D1，executable_time 后方可执行）:</b> ${(d.executable_signals||[]).length} 条<br>`;
    (d.executable_signals||[]).slice(-8).forEach(x=>{s+=` ${x.side} ${x.kind} ${x.start_level}→${x.final_level} depth=${x.depth} price=${(+x.price).toFixed(2)} chart=${x.chart_time} 可执行=${x.executable_time}<br>`;});
    s+=`<b>正式联立（D2 formal=true）:</b> ${(d.formal_linkage||[]).filter(x=>x.formal).length} 条<br>`;
    (d.formal_linkage||[]).filter(x=>x.formal).slice(-8).forEach(x=>{s+=` ${x.level} ${x.kind}(${x.side}) @${(+x.price).toFixed(2)} 确认${x.confirm_time}<br>`;});
    ep.innerHTML=s;
  }
}

load();
