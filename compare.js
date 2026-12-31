'use strict';
const $ = id => document.getElementById(id);
const current = window.BMC_SCALES;
const previous = window.BMC_DATA;
const names = {native:'原生', ggtu:'GGTU', fsr:'FSR 1'};
const sides = ['first','second'];
const arrows = '<svg aria-hidden="true" class="icon"><use href="#arrow"/></svg>';
const family = key => key.replace(/\d+$/, '');
const legacy = key => key === 'ggtu' || key === 'fsr';
const percent = key => legacy(key) ? 74 : current[key].percent;
const variant = (name,n) => name === 'native' || n === 74 ? name : name+n;
const label = k => names[family(k)]+' · '+percent(k)+'%';
const short = k => k === 'native' ? '原生' : names[family(k)]+' '+percent(k)+'%';
const dimension = k => legacy(k) ? '2557 × 1653' : current[k].target.replace('x',' × ');
const picks = ['native', ...['ggtu','fsr'].flatMap(name=>[74,80,85,90].map(n=>variant(name,n)))];
const longPair = ['ggtu85','fsr80'];
let pair = longPair.slice();
let scale = 85;
let leg = 'explore';
let scene = 'out';
let mode = 'table';
const legName = () => ({explore:'去程', return:'回程', turn:'转头'})[leg];
const historical = () => pair.some(legacy);
const mixed = () => historical() && pair.some(k=>k !== 'native' && !legacy(k));
const rows = () => pair.map(k => (historical() ? previous : current)[k][leg]);
const select = (type, value) => {
  for (const button of document.querySelectorAll('[data-'+type+']')) {
    button.setAttribute('aria-pressed',button.dataset[type] === value);
  }
};
function chooseInstall(key){
  select('install',key);
  $('ggtu').hidden = key !== 'ggtu';
  $('fsr').hidden = key !== 'fsr';
  for(const name of ['ggtu','fsr']){
    const option = pair.findLast(k=>family(k)===name);
    const n = $('stillPage').hidden ? (name==='ggtu'?85:80) : (option ? percent(option) : scale);
    $(name).querySelector('.configScale').textContent = n+'%';
    $(name).querySelectorAll('.ratio').forEach(span=>span.textContent = (n/100).toFixed(2));
  }
}
function describeCut(){
  const x = Number($('split').value);
  $('viewer').style.setProperty('--cut',x+'%');
  $('split').setAttribute('aria-valuetext',short(pair[0])+' 占左侧 '+x+'%，'+short(pair[1])+' 占右侧 '+(100-x)+'%');
}
function setScene(){
  const forest = scene === 'out';
  $('viewer').dataset.scene = scene;
  $('imageStatus').hidden = false;
  $('imageStatus').textContent = '正在读取两张截图…';
  const photos = [$('leftImage'),$('rightImage')];
  const update = () => {
    if (!photos.every(img => img.complete)) return;
    const valid = photos.every(img => img.naturalWidth === 3456 && img.naturalHeight === 2234);
    $('imageStatus').hidden = valid;
    $('imageStatus').textContent = valid ? '' : '截图缺失或尺寸不符，请保留完整的 images 文件夹。';
  };
  pair.forEach((key,i) => {
    const img = photos[i];
    img.alt = label(key)+' · '+ (forest ? '林地木屋' : '雪崖海岸');
    img.onload = img.onerror = update;
    const src = 'images/'+key+'-'+scene+(document.documentElement.dataset.stills==='webp'?'.webp':'.png');
    if(img.getAttribute('src') !== src) img.src = src;
    const side = i ? 'right' : 'left';
    $(side+'Label').textContent = label(key);
    $(side+'Pick').value = key;
    $(side+'File').href = img.src;
    $(side+'File').textContent = short(key)+' 原图';
  });
  update();
  $('note').textContent = (forest ? '2× 可切换黄叶和木屋' : '拖动看积雪和岩壁')+'，点左右上角可换档。';
  describeCut();
}
const metrics = [
  ['low','低帧','1% Low · FPS',60],
  ['gt33','长帧','超过 33.33 ms · 次',40],
  ['watts','整机功耗','估算 · W',120]
];
const power = v => v == null ? '—' : v.toFixed(1);
const deltaText = d => (d > 0 ? '+' : '') + d.toFixed(1)+'%';
function renderScores(){
  const [a,b] = rows();
  $('duration').textContent = '短测 · '+(leg==='turn'?30:210)+' 秒';
  $('aFps').textContent = a.fps.toFixed(1);
  $('bFps').textContent = b.fps.toFixed(1);
  $('aName').textContent = short(pair[0]);
  $('bName').textContent = short(pair[1]);
  const delta = 100 * (b.fps / a.fps - 1);
  $('change').textContent = deltaText(delta);
  $('change').classList.toggle('negative',delta<0);
  $('metrics').innerHTML = metrics.map(([key,title,unit,limit])=>{
    const format = val => key === 'gt33' ? val : key === 'watts' ? power(val) : val.toFixed(2);
    const cap = Math.max(limit, a[key], b[key]);
    const bars = [a,b].map((row,i) => '<div class="track"><i class="'+sides[i]+'" style="width:'+row[key]*100/cap+'%"></i></div>').join('');
    return '<div class="metric"><div class="numbers"><span>'+title+'<small>'+unit+'</small></span>'+
      '<span class="first">'+format(a[key])+'</span>'+arrows+'<span class="second">'+format(b[key])+'</span></div>'+bars+'</div>';
  }).join('');
  const f = b.low-a.low, g = b.gt33-a.gt33;
  const low = !f ? '低帧持平' : '低帧'+(f>0?'高 ':'低 ')+Math.abs(f).toFixed(2)+' FPS';
  const slow = !g ? '长帧次数相同' : '长帧'+(g>0?'多 ':'少 ')+Math.abs(g)+' 次';
  const detail = historical() ? '12 月 22 日旧测，GGTU 单独关闭暗角，仅作诊断。' :
    a.watts==null || b.watts==null ? '功耗显示“—”时，整机读数未充分刷新。' :
    '超过 50 ms 的帧，左侧 '+a.gt50+' 次，右侧 '+b.gt50+' 次。';
  $('tradeoff').innerHTML = '<b>右侧'+low+'，'+slow+'。</b> '+detail;
}
function renderOverview(){
  const entries = Object.entries(current);
  const max = Math.max(...entries.map(([,r])=>r[leg].fps));
  $('allRows').innerHTML = entries.map(([key,run])=>{
    const row = run[leg];
    const side = historical() ? -1 : pair.indexOf(key);
    const badge = sides[side] || 'neutral';
    const gain = deltaText(100*(row.fps/current.native[leg].fps-1));
    const action = key === 'native' ? '基准' : '<button data-compare="'+key+'" aria-label="原生对比 '+short(key)+'">'+gain+' '+arrows+'</button>';
    return '<tr><th scope="row"><b class="dot '+badge+'"></b>'+short(key)+'</th><td>'+dimension(key)+'</td>'+
      '<td><span class="mini"><i class="'+badge+'" style="width:'+100*row.fps/max+'%"></i></span>'+row.fps.toFixed(2)+'</td>'+
      '<td>'+row.low.toFixed(2)+'</td><td>'+row.gt33+'</td><td>'+row.gt50+'</td><td>'+power(row.watts)+(row.watts==null?'':' W')+'</td><td>'+action+'</td></tr>';
  }).join('');
}

// Each point is the average over a nominal five-second interval.
const chart = $('curve');
const cursor = $('pointer');
const scrub = $('scrub');
const plot = {left:37, right:19, top:12, bottom:28, max:120, min:40};
const yRatio = v => (plot.max - v)/(plot.max - plot.min);
let bins;
function showBin(idx){
  scrub.value = idx;
  const labelTime = idx*5+'–'+(idx+1)*5+' 秒';
  const values = rows().map(r=>r.trend[idx]);
  const box = chart.getBoundingClientRect();
  const x = plot.left + (idx+.5)/bins * (box.width-plot.left-plot.right);
  cursor.style.left = x+'px';
  cursor.classList.toggle('flip', x>box.width/2);
  const text = values.map((v,i)=>short(pair[i])+'　'+v.toFixed(2)+' FPS');
  $('tip').innerHTML = labelTime + text.map((v,i)=>'<span class="'+sides[i]+'">'+v+'</span>').join('');
  cursor.querySelectorAll('i').forEach((pt,i)=>pt.style.top = (100*yRatio(values[i]))+'%');
  scrub.setAttribute('aria-valuetext',labelTime+'，'+text.join('，'));
  cursor.hidden = false;
}
function plotTrend(){
  const {width:w,height:h} = chart.getBoundingClientRect();
  if (!w || !h) return;
  const {left,right,top,bottom} = plot;
  const width = w-left-right, height = h-top-bottom;
  const seconds = bins*5;
  const x = t => left+(t/seconds)*width;
  const y = v => top+yRatio(v)*height;
  const svg = [];
  for (let v = plot.min; v<=plot.max; v+=20){
    svg.push('<text x="'+(left-11)+'" y="'+(y(v)+4)+'" text-anchor="end">'+v+'</text>',
      '<line x1="'+left+'" y1="'+y(v)+'" x2="'+x(seconds)+'" y2="'+y(v)+'" stroke="var(--line)" stroke-dasharray="'+(v===plot.min?'none':'4 4')+'"/>');
  }
  for (const t of (leg==='turn' ? [0,5,10,15,20,25,30] : w<490 ? [0,50,100,150,210] : [0,30,60,90,120,150,180,210])){
    svg.push('<text x="'+x(t)+'" y="'+(h-5)+'" text-anchor="middle">'+t+'s</text>');
  }
  rows().forEach((r,i)=>{
    const coords = r.trend.map((v,j)=>[x((j+.5)*5),y(v)]);
    const start = coords[0], end = coords.at(-1);
    const path = 'M'+coords.map(([x,y])=>x.toFixed(1)+' '+y.toFixed(1)).join(' L');
    const color = 'var(--'+sides[i]+')';
    svg.push('<defs><linearGradient id="fade'+i+'" x1="0" y1="0" x2="0" y2="1"><stop stop-color="'+color+'" stop-opacity=".14"/><stop offset="1" stop-color="'+color+'" stop-opacity="0"/></linearGradient></defs>',
      '<path d="'+path+' V'+(h-bottom)+' H'+start[0]+' Z" fill="url(#fade'+i+')"/>',
      '<path d="'+path+'" stroke="'+color+'" stroke-width="2.5" fill="none" stroke-linejoin="round" stroke-linecap="round"/>',
      '<circle cx="'+end[0]+'" cy="'+end[1]+'" r="4" fill="'+color+'" stroke="var(--paper)" stroke-width="1.5"/>');
  });
  chart.innerHTML = svg.join('');
  if (!cursor.hidden) showBin(Number(scrub.value));
}
function renderTrend(){
  bins = rows()[0].trend.length;
  scrub.max = bins-1;
  const series = Object.values(historical()?previous:current).flatMap(row=>row[leg].trend);
  plot.min = Math.max(0,20*Math.floor(Math.min(...series)/20));
  plot.max = 20*Math.ceil(Math.max(...series)/20);
  if(plot.min===plot.max) plot.max += 20;
  $('legend').innerHTML = pair.map((k,i)=>'<span><b class="dot '+sides[i]+'"></b>'+short(k)+'</span>').join('');
  const [a,b] = rows();
  const low = Math.min(...b.trend);
  const index = b.trend.indexOf(low);
  $('slowest').innerHTML = '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3"/></svg>'+
    short(pair[1])+' 最低的 5 秒均值 · '+low.toFixed(1)+' FPS（'+(index*5)+'–'+(index*5+5)+' 秒）';
  $('slowest').onclick = ()=>{
    scrub.focus({preventScroll:true});
    showBin(index);
  };
  const header = '<thead><tr><th>约 / 秒</th><th>'+short(pair[0])+' FPS</th><th>'+short(pair[1])+' FPS</th></tr></thead>';
  $('values').querySelector('table').innerHTML = header+'<tbody>'+a.trend.map((v,i)=>'<tr><td>'+i*5+'–'+(i+1)*5+'</td><td>'+v.toFixed(2)+'</td><td>'+b.trend[i].toFixed(2)+'</td></tr>').join('')+'</tbody>';
  plotTrend();
  showBin(Number(scrub.value));
  cursor.hidden = true;
}
for(const side of sides) cursor.insertAdjacentHTML('beforeend','<i class="'+side+'"></i>');
scrub.onpointermove = e=>{
  if (e.pointerType!=='mouse' || e.buttons) return;
  const rect = scrub.getBoundingClientRect();
  showBin(Math.min(bins-1,Math.max(0,Math.floor((e.clientX-rect.x)/rect.width*bins))));
};
scrub.oninput = scrub.onfocus = scrub.onclick = () => showBin(Number(scrub.value));
scrub.onpointerleave = scrub.onblur = () => cursor.hidden = true;
new ResizeObserver(plotTrend).observe(chart);

$('split').oninput = describeCut;
$('detail').onclick = function(){
  const active = this.getAttribute('aria-pressed')!=='true';
  $('viewer').dataset.detail = active;
  this.setAttribute('aria-pressed',active);
};
$('focusPoint').onclick = function(){
  const tree = $('viewer').dataset.tree !== 'true';
  $('viewer').dataset.tree = tree;
  this.textContent = tree ? '看木屋' : '看黄叶';
  this.setAttribute('aria-label', tree ? '切换到木屋特写' : '切换到黄叶树特写');
};
$('theme').onclick = function(){
  const dark = document.documentElement.dataset.theme !== 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  this.querySelector('use').setAttribute('href',dark?'#sun':'#moon');
  this.setAttribute('aria-label',dark?'切换浅色模式':'切换深色模式');
};
const expanded = $('expanded');
const visual = $('viewer').parentNode;
let savedY;
function toggleView(large){
  if(large) savedY = window.scrollY;
  (large ? expanded : visual).append($('viewer'));
  $('enlarge').querySelector('use').setAttribute('href',large?'#close':'#expand');
  $('enlarge').setAttribute('aria-label',large?'收起画面对比':'展开画面对比');
  $('enlarge').setAttribute('aria-expanded',large);
  if (large) expanded.showModal();
  else {
    window.scrollTo(0,savedY);
    $('enlarge').focus({preventScroll:true});
  }
}
$('enlarge').onclick = () => expanded.open ? expanded.close() : toggleView(true);
expanded.onclose = () => toggleView(false);
document.querySelectorAll('dialog').forEach(d=>{
  d.onclick = e => {
    if (e.target !== d) return;
    const r = d.getBoundingClientRect();
    if (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom) d.close();
  };
});
function renderData(){
  const old = historical(), imagesOnly = mixed();
  if(old && !imagesOnly && leg==='turn') leg = 'explore';
  select('leg',leg);
  document.querySelector('[data-leg="turn"]').hidden = old && !imagesOnly;
  $('mixed').hidden = !imagesOnly;
  for(const el of document.querySelectorAll('.scores,#metrics,#tradeoff')) el.hidden = imagesOnly;
  document.querySelector('.stats h2').hidden = imagesOnly;
  if (!imagesOnly) renderScores();

  const table = mode==='table' || imagesOnly;
  select('chart',table?'table':'curve');
  document.querySelector('[data-chart="curve"]').disabled = imagesOnly;
  $('overview').hidden = !table;
  $('trend').hidden = $('legend').hidden = table;
  $('segment').textContent = legName()+(table?' · 12 月 27 日 · 仅看本批':' · 约每 5 秒均值');
  if (table) renderOverview();
  else renderTrend();
  $('source').textContent = 'BMC4 · 3.5K · 画面 2026.12.27'+(imagesOnly?' · 跨批次仅看画面':old?' · 上方帧率 2026.12.22':' · 帧率 2026.12.27');
}
function compare(a,b){
  pair = [a,b];
  const algorithms = pair.map(family);
  const sizes = pair.filter(k=>k!=='native').map(percent);
  const sameSize = sizes[0]===sizes.at(-1);
  if (sameSize) scale=sizes[0];
  const isDuel = longPair.every(k=>pair.includes(k));
  select('pair',algorithms.join(' '));
  select('scale',isDuel?'duel':sameSize?String(scale):'');
  $('dimensions').textContent = pair.map(k=>short(k)+' 内部尺寸 '+dimension(k)).join('，')+'。';
  setScene();
  renderData();
}
function align(n){
  let [a,b] = pair.map(family);
  if (a===b) a = 'native';
  compare(variant(a,n),variant(b,n));
}
for (const [i,id] of ['leftPick','rightPick'].entries()){
  const pick = $(id);
  pick.innerHTML = picks.map(k=>'<option value="'+k+'">'+label(k)+(legacy(k)?'（旧测）':'')+'</option>').join('');
  pick.onchange = ()=>{
    const next = pair.slice();
    if (next[1-i]===pick.value) next.reverse();
    else next[i] = pick.value;
    if (next.some(legacy)) mode = 'curve';
    compare(...next);
  };
}
$('match').onclick = () => align(percent(pair.find(k=>!legacy(k))));
$('allRows').onclick = e=>{
  const button = e.target.closest('[data-compare]');
  if(!button) return;
  compare('native',button.dataset.compare);
  $('controls').scrollIntoView({block:'nearest'});
  $('split').focus({preventScroll:true});
};
document.querySelectorAll('button').forEach(button=>{
  const {pair:opts,scale:n,chart:view,leg:direction,place,open,close,install} = button.dataset;
  if (opts) button.onclick = ()=>{
    const families=opts.split(' ');
    const duel=longPair.every(k=>pair.includes(k));
    compare(...families.map(name=>duel&&name!=='native'?longPair.find(k=>family(k)===name):variant(name,scale)));
  };
  if (n) button.onclick = ()=>{
    if (n==='duel') {compare(...longPair);return;}
    if (n==='74') mode = 'curve';
    align(Number(n));
  };
  if (view) button.onclick = ()=>{
    mode = view;
    renderData();
  };
  if (direction) button.onclick = ()=>{
    leg = direction;
    renderData();
  };
  if (place) button.onclick = ()=>{
    scene = place;
    select('place',scene);
    setScene();
  };
  if (open) button.onclick = ()=>{
    if (!$('motionPage').hidden) $('movie').pause();
    if (open==='guide') chooseInstall($('stillPage').hidden ? 'fsr' : family(pair[1]==='native'?pair[0]:pair[1]));
    if (open==='method') {
      $('dimensions').hidden=$('stillPage').hidden;
      $('duelMethod').hidden=!$('stillPage').hidden;
    }
    $(open).showModal();
    $(open).scrollTop=0;
  };
  if (close!==undefined) button.onclick = ()=>button.closest('dialog').close();
  if (install) button.onclick = ()=>chooseInstall(install);
});
$('runs').innerHTML = [current,previous].map(batch=>Object.entries(batch).map(([key,run])=>
  '<li>'+short(key)+(batch===previous?'（旧测）':'')+' · <code>'+run.id+'</code></li>').join('')).join('');
// Only the active stills view needs these two large images.
function initStills(){
  if (!$('leftImage').hasAttribute('src')) compare(...pair);
}
