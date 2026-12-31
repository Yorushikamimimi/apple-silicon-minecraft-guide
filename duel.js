'use strict';
(() => {
  const by = id => document.getElementById(id);
  const scenes = {
    cabin:['靠近木屋','屋顶轮廓与木纹'],
    forest:['穿过树林','近处枝叶与残影'],
    fast:['快速转头','折返时的边缘闪动'],
    slow:['林地慢移','远处树冠与细枝'],
    coast:['雪崖海岸','雪线与岩壁细节']
  };
  const settings = ['原生','GGTU 85%','FSR 1 80%'];
  const meta = window.BMC4_MOTION;
  const diagnostic = meta?.diagnostic;
  const previewWidth = meta?.width ?? 1920;
  const folder = diagnostic ? 'motion-1200/' : 'motion-3k/';
  const canvas = by('mix'), ctx = canvas.getContext('2d',{alpha:false});
  const reel = canvas.parentElement;
  const video = by('movie');
  const labels = [by('sideA'),by('sideB')];
  const wipe = by('wipeMovie'), scrub = by('playhead');
  const expanded = by('theater'), dock = by('cinema').parentElement;
  let shot = 'cabin', previousScroll = 0, revealed = false, solo = false;
  let frame = 0, magnified = false, loaded = false, callback = 0;
  const order = {}, votes = {};
  function shuffle() {
    for(const key of Object.keys(scenes)){
      order[key] = Math.random()<.5 ? [1,2] : [2,1];
      delete votes[key];
    }
  }
  shuffle();
  by('captureInfo').textContent = !meta ? '本地回放未载入' : diagnostic ? '1920 × 1200 · 后台诊断预览' : '3456 × 2234 前台实拍 · 每路 '+previewWidth+' × '+meta.height+' 压缩预览';
  by('motionNote').textContent = '同一存档、同一机位按帧对齐。环境细节可能不同。每段 96 帧，1× 按每秒 60 帧回放。'
    + (diagnostic ? '仅供试用盲测，不能据此评价 3.5K 画质或帧率。' : '压缩和缩放会影响观感。看细节请切到静态对照，游戏帧率请看长测曲线。');
  function message(text) {
    by('movieMessage').hidden = !text;
    by('movieMessage').textContent = text;
    for (const button of document.querySelectorAll('#cinema button, #cinema select, #cinema input, #ballot button')) {
      button.disabled = !loaded && !(button.id==='bigMovie' && expanded.open);
    }
  }
  function draw() {
    if(!loaded || video.readyState<2 || video.seeking) return;
    const w = canvas.width, h = canvas.height;
    const marginX = magnified ? w/4 : 0, marginY = magnified ? h/4 : 0;
    // Both sides use the same decoded sample and the same crop.
    function view(index) {
      ctx.drawImage(video, marginX,index*h+marginY,w-2*marginX,h-2*marginY,0,0,w,h);
    }
    if (solo) {view(0);return;}
    const [left,right] = order[shot];
    view(right);
    ctx.save();
    ctx.beginPath();
    ctx.rect(0,0,Math.round(w*wipe.value/100),h);
    ctx.clip();
    view(left);
    ctx.restore();
  }
  function counter(n){
    frame = Math.max(0,Math.min(95,n));
    scrub.value = frame+1;
    by('frameCount').textContent = String(frame+1).padStart(2,'0')+' / 96';
    scrub.style.setProperty('--play',100*frame/95+'%');
    scrub.setAttribute('aria-valuetext','第 '+(frame+1)+' 帧，共 96 帧');
  }
  function paint(_,info) {
    if(!video.seeking && loaded) {
      counter(Math.floor((info?.mediaTime ?? video.currentTime)*60+0.0001));
      draw();
    }
    if(!video.paused) schedule();
  }
  function schedule(){
    callback = video.requestVideoFrameCallback ? video.requestVideoFrameCallback(paint) : requestAnimationFrame(paint);
  }
  function stopTick(){
    if(video.cancelVideoFrameCallback) video.cancelVideoFrameCallback(callback);
    else cancelAnimationFrame(callback);
  }
  function playIcon(){
    const state = video.paused ? 'play' : 'pause';
    by('togglePlay').querySelector('use').setAttribute('href','#'+state);
    by('togglePlay').setAttribute('aria-label',video.paused?'播放':'暂停');
  }
  video.onplay = () => {stopTick();schedule();playIcon();};
  video.onpause = () => {stopTick();playIcon();};
  video.onseeked = () => {if(video.paused) paint();};
  video.onerror = () => {
    loaded=false;
    message('回放读取失败。请保留同目录的本地视频，点镜头重试。');
  };
  video.onloadeddata = () => {
    const size = previewWidth+'x'+meta?.height;
    if(!meta || typeof diagnostic!=='boolean' ||
       !(diagnostic ? size==='1920x1200' : ['1920x1242','1280x828'].includes(size)) ||
       video.videoWidth !== previewWidth || video.videoHeight !== 3*meta.height ||
       Math.abs(video.duration-1.6)>.01 || meta.frames!==96 || meta.fps!==60) {
      message('画面尺寸或时长不符，已停止对比。');return;
    }
    canvas.width=previewWidth;
    canvas.height=meta.height;
    reel.style.aspectRatio=previewWidth+' / '+meta.height;
    loaded=true;
    message('');
    video.playbackRate = +by('speed').value;
    draw();
  };
  function seek(n){
    if(!loaded) return;
    video.pause();
    counter(n);
    video.currentTime = (frame+.5)/60;
  }
  by('togglePlay').onclick=async()=>{
    if(!loaded) return;
    if(!video.paused) {video.pause();return;}
    try { await video.play(); }
    catch(error) { if(error.name!=='AbortError') video.onerror(); }
  };
  by('stepBack').onclick=()=>seek((frame+95)%96);
  by('stepNext').onclick=()=>seek((frame+1)%96);
  scrub.oninput=()=>seek(+scrub.value-1);
  by('speed').onchange=e=>video.playbackRate=+e.target.value;
  by('double').onclick=e=>{
    magnified=!magnified;
    e.currentTarget.setAttribute('aria-pressed',magnified);
    draw();
  };
  function reference(on){
    solo=on;
    by('original').setAttribute('aria-pressed',on);
    by('original').textContent=on?'返回对比':'看原生';
    reel.classList.toggle('referenceOnly',on);
    draw();
  }
  by('original').onclick=()=>reference(!solo);
  wipe.oninput=()=>{
    reel.style.setProperty('--cut',wipe.value+'%');
    wipe.setAttribute('aria-valuetext','左侧占 '+wipe.value+'%');
    draw();
  };
  labels.forEach((button,i)=>button.onclick=()=>{
    const end=i?0:100;
    wipe.value= +wipe.value===end ? 50 : end;
    wipe.oninput();
  });
  by('bigMovie').onclick=()=>{
    if(expanded.open){expanded.close();return;}
    previousScroll=scrollY;
    video.pause();
    expanded.append(by('cinema'));
    expanded.showModal();
    by('bigMovie').setAttribute('aria-label','收起动态画面');
    by('bigMovie').querySelector('use').setAttribute('href','#close');
  };
  expanded.onclose=()=>{
    video.pause();dock.prepend(by('cinema'));
    by('bigMovie').setAttribute('aria-label','展开动态画面');
    by('bigMovie').querySelector('use').setAttribute('href','#expand');
    scrollTo(0,previousScroll);by('bigMovie').focus({preventScroll:true});
  };

  function ballot(){
    const results=[0,0,0];
    for(const b of by('shots').children){
      const k=b.dataset.shot, vote=votes[k];
      b.setAttribute('aria-pressed',k===shot);
      const choice=vote===2?0:order[k][vote];
      if(vote!=null) results[choice]++;
      const text=vote==null?'':(['A','B','相近'][vote]);
      b.querySelector('b').textContent=revealed && choice ? (choice===1?'GGTU':'FSR 1') : text;
    }
    labels.forEach((b,i)=>{
      b.textContent=revealed ? settings[order[shot][i]] : (i?'B':'A');
      b.title='切换整幅与分屏';
      b.setAttribute('aria-label',b.textContent+'，切换整幅与分屏');
    });
    by('voted').textContent=Object.keys(votes).length+' / 5 已选';
    by('blindHint').textContent=revealed?'已显示每组名称':'每个镜头独立随机换边';
    by('reveal').textContent=revealed?'重新盲测':'揭晓方案';
    by('ballot').hidden=revealed;
    by('tally').hidden=!revealed;
    by('tally').innerHTML=revealed?'<h3>你的偏好</h3><p>GGTU 85%　'+results[1]+' 票　·　FSR 1 80%　'+results[2]+' 票<br>差不多　'+results[0]+' 票</p>':'';
    for(const b of document.querySelectorAll('[data-vote]')) {
      b.setAttribute('aria-pressed',votes[shot]===+b.dataset.vote);
    }
    draw();
  }
  by('reveal').onclick=()=>{
    revealed=!revealed;
    if(!revealed) shuffle();
    reference(false);wipe.value=50;wipe.oninput();ballot();
  };
  for(const b of document.querySelectorAll('[data-vote]')) b.onclick=()=>{
    if(!loaded || revealed) return;
    if(votes[shot]===+b.dataset.vote) delete votes[shot];
    else votes[shot]=+b.dataset.vote;
    reference(false);ballot();
  };
  function choose(key){
    shot=key;
    loaded=false;
    video.pause();stopTick();
    reference(false);wipe.value=50;wipe.oninput();counter(0);
    message('载入同机位画面…');
    ballot();
    if(!meta) {message('缺少动图索引，请先导入本地回放。');return;}
    video.src=folder+shot+'.mp4';
    video.preload='auto';
    video.load();
  }
  for(const [key,[title,detail]] of Object.entries(scenes)){
    const b=document.createElement('button');
    b.dataset.shot=key;
    b.innerHTML='<img loading="lazy" alt="" src="'+folder+key+'.jpg"><span>'+title+'<small>'+detail+'</small></span><b></b>';
    b.onclick=()=>choose(key);
    by('shots').append(b);
  }
  document.addEventListener('visibilitychange',()=>{if(document.hidden)video.pause();});
  document.addEventListener('keydown',e=>{
    if(by('motionPage').hidden || !loaded || e.metaKey || e.altKey || e.ctrlKey ||
       document.querySelector('.sheet[open]') || e.target.matches('select,input')) return;
    if(e.code==='Space' && !e.target.closest('button')){ e.preventDefault();by('togglePlay').click(); }
    if(['ArrowLeft','ArrowRight'].includes(e.key)){
      e.preventDefault();seek((frame+(e.key==='ArrowLeft'?95:1))%96);
    }
  });

  // Data-only import: never execute a dropped JS file or interpolate its strings.
  const runIds = ['A1','B1','B2','A2'];
  const metricNames = {fps:'平均帧率',low1:'1% 低帧',gt50:'超过 50 ms',load_w:'整机功耗'};
  const tags = ['ggtu85','fsr80'];
  const phases = ['explore','return','turn'];
  let source='bundled', imported, runs, captions=[], metric='fps', series=[], point=1;
  function validScore(x){
    return x && [x.fps,x.low1].every(n=>Number.isFinite(n)&&n>0&&n<=1000) &&
      Number.isSafeInteger(x.gt50) && x.gt50>=0 &&
      (x.load_w===null || (Number.isFinite(x.load_w)&&x.load_w>=0&&x.load_w<=2000));
  }
  function validFile(data) {
    return Array.isArray(data?.runs) && data.runs.length===4 &&
      data.runs.every((r,i)=>r?.id===runIds[i] && validScore(r.overall) &&
        Array.isArray(r.laps) && r.laps.length===6 && r.laps.every(validScore) &&
        r.laps.reduce((n,row)=>n+row.gt50,0)===r.overall.gt50);
  }
  function setSource(next) {
    source=next;
    metric='fps';
    point=source==='short'?0:1;
    by('noisy').checked=false;
    by('importError').hidden=true;
    historyView();
  }
  const builtin=window.BMC4_BUILTIN;
  if(!validFile(builtin)) {
    source='short';point=0;
    by('resetScores').disabled=true;
    by('importError').textContent='内置长测记录缺失或不完整，仅显示短测。请检查 long-runs.js。';
    by('importError').hidden=false;
  }
  by('resetScores').onclick=()=>setSource('bundled');
  by('shortScores').onclick=()=>setSource('short');
  by('noisy').onchange=()=>historyView();
  by('loadScores').onchange=async e=>{
    const file=e.target.files[0];
    if(!file) return;
    try {
      if(file.size>65536) throw Error();
      const plain=(await file.text()).trim().replace(/^(?:\/\/[^\n]*\n)?window\.BMC4_(?:ENDURANCE|BUILTIN)\s*=\s*/,'').replace(/;$/,'');
      const data=JSON.parse(plain);
      if(!validFile(data)) throw Error();
      imported=data.runs;
      setSource('imported');
    } catch {
      by('importError').textContent='导入失败。请选择校验后导出的四轮长测文件，当前图表保持不变。';
      by('importError').hidden=false;
    } finally {e.target.value='';}
  };
  const probe=by('probe'), svg=by('paths');
  const units = {fps:'FPS',low1:'FPS',gt50:'次',load_w:'W'};
  const unit=()=>units[metric];
  const show=n=>n===null?'缺测':n.toFixed(metric==='gt50'?0:2)+' '+unit();
  const color=i=>(runs ? runs[i].id.startsWith('A') : i===0)?'first':'second';
  const interrupted=i=>source==='bundled' && runs[i].id.endsWith('1');
  function at(i){
    if(runs) return '第 '+(i+1)+' 圈 · '+(i*7.5)+'–'+((i+1)*7.5)+' 分钟';
    return (i<42?'探索':i<84?'回程':'转头')+' · '+(i*5)+'–'+(i*5+5)+' 秒';
  }
  function plot(){
    const w=svg.clientWidth, h=svg.clientHeight;
    if(!w || !h || !series.length) return;
    const x=i=>44+(w-68)*i/(series[0].length-1);
    const nums=series.flat().filter(Number.isFinite);
    const low=nums.length?Math.min(...nums):0, high=nums.length?Math.max(...nums):1;
    const raw=Math.max(1,(high-low)/4);
    const step=[1,2,3,4,5,10,15,20,25,50,100,200,500,1000].find(n=>n>=raw) ?? Math.ceil(raw);
    const bottom=Math.max(0,Math.floor((low-step*.22)/step)*step);
    const levels=Math.max(2,Math.ceil((high-bottom)/step));
    const y=v=>h-33-(h-50)*(v-bottom)/(step*levels);
    const a=[];
    for(let i=0;i<=levels;i++){
      const n=bottom+i*step;
      a.push('<path stroke="var(--line)" d="M44 '+y(n)+'H'+(w-24)+'"/><text text-anchor="end" x="34" y="'+(y(n)+4)+'">'+n+'</text>');
    }
    const ticks=runs?[0,1,2,3,4,5]:w<640?[0,21,42,63,84]:[0,14,28,42,56,70,84];
    ticks.forEach(i=>a.push('<text text-anchor="middle" x="'+x(i)+'" y="'+(h-5)+'">'+(runs?(w<400?(i+1)+' 圈':'第 '+(i+1)+' 圈'):i*5+'s')+'</text>'));
    if(!runs) [42,84].forEach(i=>a.push('<path stroke="var(--muted)" opacity=".5" stroke-dasharray="3 5" d="M'+x(i-.5)+' 8V'+(h-32)+'"/>'));
    a.push('<path stroke="var(--muted)" stroke-dasharray="3 3" d="M'+x(point)+' 12V'+(h-32)+'"/>');
    series.forEach((line,j)=>{
      const c='var(--'+color(j)+')';
      const d=line.map((v,i)=>v===null?'':((i===0 || line[i-1]===null)?'M':'L')+x(i)+' '+y(v)).join('');
      if(d) a.push('<path d="'+d+'" stroke="'+c+'" fill="none" stroke-width="2.4" stroke-linejoin="round" '+(interrupted(j)?'stroke-dasharray="6 5" opacity=".72"':'')+'/>');
      line.forEach((v,i)=>{
        if(v!==null && (runs || i===point)) a.push('<circle r="'+(point===i?5.5:3.5)+'" cx="'+x(i)+'" cy="'+y(v)+'" fill="'+c+'" stroke="var(--paper)" stroke-width="2"/>');
      });
    });
    if(!nums.length) a.push('<text x="50%" y="50%" text-anchor="middle">功耗读数不足</text>');
    svg.innerHTML=a.join('');
    by('readout').innerHTML='<b>'+at(point)+'</b>'+series.map((line,j)=>'<span class="'+color(j)+'">'+captions[j]+'　'+show(line[point])+'</span>').join('');
    probe.setAttribute('aria-valuetext',by('readout').innerText);
  }
  function takeaways(){
    const [a,b]=runs.map(r=>r.overall);
    [a,b].forEach((r,i)=>{
      const key=i?'B':'A';
      by('avg'+key).textContent=r.fps.toFixed(2);
      by('low'+key).textContent='1% 低帧　'+r.low1.toFixed(2)+' FPS';
    });
    by('leadStat').textContent='FSR 1 80% 平均快 '+(b.fps-a.fps).toFixed(2)+' FPS（+'+
      ((b.fps/a.fps-1)*100).toFixed(1)+'%）';
    by('mainFinding').textContent='超过 50 毫秒的帧，FSR 1 有 '+b.gt50+' 次，GGTU 有 '+a.gt50+' 次。两档第 6 圈与第 2 圈的均帧差都不到 0.3 FPS。';
  }
  function historyView(){
    const bundled=source==='bundled', external=source==='imported', noisy=by('noisy').checked;
    runs=external?imported:bundled?[builtin.runs[3],builtin.runs[2],...(noisy?builtin.runs.slice(0,2):[])]:null;
    by('takeaways').hidden=!bundled;
    by('hardware').hidden=external;
    if(bundled) takeaways();
    by('historyTitle').textContent=external?'导入记录 · 每轮六圈':runs?'连续飞行 · 每圈 7 分 30 秒':'短测参考 · 7 分 30 秒';
    by('historyMetrics').hidden=!runs;
    by('resetScores').setAttribute('aria-pressed',bundled);
    by('shortScores').setAttribute('aria-pressed',!runs);
    by('noisyControl').hidden=!bundled;
    by('runState').textContent=external?'仅检查格式，按文件顺序展示全部轮次。未核验配置、样本和干扰因素。':
      bundled?'12 月 27–28 日 · A1、B1 受整机内存交换干扰，'+(noisy?'虚线仅供复核，上方结论仍只用 A2 和 B2。':'仅比较 A2 和 B2。'):
      '12 月 27 日 · 两档各一次独立冷启动，横轴按去程、回程、转头的计分时间拼接。';
    by('period').textContent=external?'缺测处断开。':runs?'首圈探索新地形，第 2–6 圈重复飞行。全程按每帧计算，功耗为整机估算。':'每点约 5 秒。地形生成进度有差异，短测无法判断长期稳定性。';
    by('historyNote').textContent=external?'只在本页读取文件。点「45 分钟长测」可恢复内置记录。':
      runs?'按 A1 → B1 → B2 → A2 依次启动，每轮持续 45 分钟。实测只代表本机，更多条件及离线复算见「测试方法」。':
      '如需逐档对比原生和六个渲染比例，请看「静态对照」下方的帧率表。';
    captions=runs?runs.map((r,i)=>external?r.id:r.id+' · '+settings[r.id.startsWith('A')?1:2]+(interrupted(i)?'（干扰）':'')):settings.slice(1);
    series=runs?runs.map(r=>r.laps.map(row=>row[metric])):
      tags.map(k=>phases.flatMap(leg=>window.BMC_SCALES[k][leg].trend));
    by('keys').innerHTML=captions.map((v,j)=>'<span class="'+color(j)+(interrupted(j)?' dash':'')+'">'+v+'</span>').join('');
    const rows=runs?runs.map(r=>[show(r.overall[metric]),show(r.laps[1][metric]),show(r.laps[5][metric])]):
      tags.map(k=>phases.map(p=>show(window.BMC_SCALES[k][p].fps)));
    by('roundTable').innerHTML='<table><thead><tr><th>方案</th>'+(runs?'<th>全程</th><th>第 2 圈</th><th>第 6 圈</th>':'<th>探索 · 210 秒</th><th>回程 · 210 秒</th><th>转头 · 30 秒</th>')+'</tr></thead><tbody>'+
      rows.map((r,i)=>'<tr><th class="'+color(i)+'">'+captions[i]+'</th>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
    for(const b of by('historyMetrics').children)b.setAttribute('aria-pressed',b.dataset.metric===metric);
    probe.max=series[0].length-1;probe.value=point;
    plot();
  }
  for(const [key,name] of Object.entries(metricNames)){
    const button=document.createElement('button');
    button.dataset.metric=key;button.textContent=name;
    button.onclick=()=>{metric=key;historyView();};
    by('historyMetrics').append(button);
  }
  probe.oninput=()=>{point=+probe.value;plot();};
  probe.onpointermove=e=>{
    if(e.pointerType!=='mouse')return;
    const r=probe.getBoundingClientRect();
    const n=Math.round((e.clientX-r.left)/r.width*probe.max);
    if(point!==n){probe.value=n;probe.oninput();}
  };
  new ResizeObserver(plot).observe(svg);
  // The standalone site adds an overview. The offline viewer starts on stills.
  const tabs=[...document.querySelectorAll('.sections a')];
  function navigate(){
    const active=tabs.find(a=>a.hash===location.hash) || tabs[0];
    for(const a of tabs){
      by(a.hash.slice(1)+'Page').hidden=a!==active;
      if(a===active) a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    }
    const tab=active.hash.slice(1);
    if(tab==='still') initStills();
    if(tab==='motion' && !video.hasAttribute('src')) choose(shot);
    if(tab!=='motion') video.pause();
    if(tab==='stability') historyView();
    scrollTo(0,0);
  }
  window.addEventListener('hashchange',navigate);
  navigate();
})();
