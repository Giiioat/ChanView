let DATA=null;
const $=id=>document.getElementById(id);
async function load(upto){
  const code=$('code').value.trim()||'002466', count=$('count').value, period=$('period')?$('period').value:'daily';
  $('meta').textContent='加载中…';
  const url=`/api/analyze?code=${encodeURIComponent(code)}&count=${count}&period=${period}`+(upto?`&upto=${upto}`:'');
  const r=await fetch(url); const d=await r.json();
  if(d.error){$('info').textContent='错误: '+d.error;return;}
  DATA=d; draw(); renderInfo();
  $('replay').max=d.bars; $('replay').value=d.bars;
  $('replayLab').textContent=`已显示 ${d.bars} 根 (${d.time_range[0]} ~ ${d.time_range[1]})`;
  $('meta').textContent=`${d.code} ${(d.quote&&d.quote.name)||''} 来源=${d.source} 规则=${d.rules} 笔=${d.counts.pens} 线段=${d.counts.segments} 中枢=${d.counts.centers} 信号=${d.counts.signals}`;
}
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
if($('period'))$('period').onchange=()=>load();
async function loadMulti(){
  const code=$('code').value.trim()||'002466'; const panel=$('multiPanel'); panel.style.display='block'; panel.textContent='多级别加载中…';
  try{
    const r=await fetch(`/api/multi?code=${encodeURIComponent(code)}`); const d=await r.json();
    if(d.error){panel.textContent='错误: '+d.error;return;}
    let t=`级别链: 1分钟 → 5分钟 → 30分钟 → 日线 → 周线 (来源: ${JSON.stringify(d.sources)})\n\n各级别状态:\n`;
    for(const lv of ['1m','5m','30m','daily','weekly']){
      const L=d.levels[lv]; if(!L){t+=` ${lv}: 无数据\n`;continue;}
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
let tmr=null;
$('replay').addEventListener('input',e=>{ $('replayLab').textContent='回放至 '+e.target.value+' 根…'; clearTimeout(tmr); tmr=setTimeout(()=>load(e.target.value),250); });
load();
