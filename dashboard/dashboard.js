'use strict';
const {cases, comparisons} = window.EXPERIMENT;
const $ = id=>document.getElementById(id);
const paths={
  film:'M4 4h16v16H4zM4 9h4m8 0h4M4 15h4m8 0h4M8 4v16M16 4v16M8 12h8',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  next:'m9 5 7 7-7 7',prev:'m15 5-7 7 7 7',arrow:'M3 12h17m-6-6 6 6-6 6',
  photo:'M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Zm-2 14 5-5 4 4 3-3 6 6M17 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0Z',
  code:'m7 6-6 6 6 6m10-12 6 6-6 6M14 3l-4 18',
  book:'M12 6c-3-2-6-3-10-2v15c4-1 7 0 10 2 3-2 6-3 10-2V4c-4-1-7 0-10 2v15',
  check:'m4 12 5 5L20 6',close:'M6 6l12 12M6 18 18 6',
  split:'M12 2v20M8 5H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h4m8 0h4a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-4',
  grid:'M3 4h7v16H3zm11 0h7v16h-7z',
  stack:'m2 7 10-5 10 5-10 5Zm0 5 10 5 10-5M2 17l10 5 10-5',
  switch:'M3 7h17m-4-4 4 4-4 4M21 17H4m4-4-4 4 4 4',
  chart:'M3 3v18h18M8 16v-5m5 5V5m5 11V8',
  expand:'M8 3H3v5m18 0V3h-5M3 16v5h5m8 0h5v-5',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Zm-10-1v6m0-10v.4',
  pixels:'M3 3h7v7H3zm11 0h7v7h-7zM3 14h7v7H3zm11 0h7v7h-7z'
};
const icon=(name,n=16)=>'<svg aria-hidden="true" width="'+n+'" height="'+n+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>';
document.querySelectorAll('[data-icon]').forEach(e=>e.innerHTML=icon(e.dataset.icon,e.closest('h2')?21:16));
const html=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const names={
 A:'FLUX 直接生成',B:'原题 + SVG',C:'仅精修提示词',D:'GenClaw 精修',E:'LongCat 直接生成',F:'Code as Pixels'
};
const groups={
 AD:['GenClaw','原题直出 → SVG + 精修提示词','同时引入草图和提示词改写，不能把全部变化归因于代码。'],
 EF:['Code as Pixels','LongCat 初稿 → 判断与代码编辑','初稿共享同一条 50 步轨迹。4 题接受原图，4 题执行了编辑。'],
 AB:['只加 SVG','原题直出 → 原题 + SVG','保持原题文字不变，只向 FLUX 加入渲染图。'],
 CD:['精修词加 SVG','精修词 → 精修词 + SVG','精修词完全相同，只有后一组接收渲染图。'],
 AC:['只改文字','原题直出 → 仅精修提示词','FLUX 两次都不接收图像。后一组的提示词由视觉模型看过草图后写出。'],
 BD:['固定 SVG 改文字','原题 + SVG → 精修词 + SVG','使用同一张渲染图，只改变发给 FLUX 的文字。']
};
const metrics={count:'数量准确率',position:'位置准确率',joint:'结构合格率',photo:'照片感通过率',strict:'综合合格率'};
const short={count:'数量',position:'位置',joint:'结构',photo:'照片感',strict:'综合'};
const labels={
 c01:['玩具熊','4 只玩具熊'],c02:['奶牛','5 头牛'],c03:['花瓶','6 个花瓶'],c04:['杯子','7 只杯子'],
 s01:['钟与猫','左侧 3 只钟，右侧 1 只猫'],s02:['电视与伞','上方 2 台电视，下方 2 把伞'],
 s03:['熊与电脑','左侧 2 只玩具熊，右侧 3 台笔记本电脑'],s04:['箱与甜甜圈','上方 2 个行李箱，下方 3 个甜甜圈']
};
const examples={AD:'c03',EF:'s01',AB:'c04',AC:'c02',CD:'c04',BD:'c03'};
const params=new URLSearchParams(location.search);
let pair=Object.hasOwn(groups,params.get('pair'))?params.get('pair'):'AD';
if(location.hash==='#process')pair='EF';
let task=cases.find(c=>c.id===params.get('case'))||cases.find(c=>c.id===examples[pair]);
let metric=Object.hasOwn(metrics,params.get('metric'))?params.get('metric'):'joint';
let mode=params.get('view')==='slide'?'slide':'trio';
const row=(p,m)=>comparisons.find(r=>r.pair===p&&r.metric===m&&r.group===(m==='position'?'spatial_count_attr':'all'));
const active=(a,b)=>String(a===b);
const cap=()=>pair==='EF';
const caseIndex=()=>cases.findIndex(c=>c.id===task.id);
const title=(s)=>labels[s.id][1];
const number=(s)=>s.counts.join(' + ');
const pct=(s)=>s+'%';
const delta=(v)=>v===0?'持平':(v>0?'+':'')+v+' pp';
const groupLabel=()=>cap()?'LongCat-Image':'FLUX.2-klein-4B';
function keepState(){
  if(!/^https?:/.test(location.protocol)) return;
  const q=new URLSearchParams({pair,case:task.id,metric,view:mode});
  const hash=location.hash==='#process'&&!cap()?'#examples':location.hash;
  history.replaceState(null,'','?'+q+hash);
}
function selectPair(p){
  pair=p;
  if($('modal').open)$('modal').close();
  draw();
}
function selectCase(cid){
  task=cases.find(c=>c.id===cid);
  gallery();keepState();
}
function advance(offset){selectCase(cases[(caseIndex()+offset+cases.length)%cases.length].id)}
function overview(){
  $('models').innerHTML=['AD','EF'].map(k=>'<button data-pair="'+k+'" aria-pressed="'+active(k,cap()?'EF':'AD')+'">'+icon(k==='AD'?'stack':'pixels',17)+groups[k][0]+'</button>').join('');
  $('conditions').innerHTML='<b>'+groupLabel()+'</b><span>·</span>'+groups[pair][1].replace('→',icon('arrow',16));
  $('stats').innerHTML=['count','position','joint','photo'].map(m=>{
    const r=row(pair,m),v=r.delta_pp;
    const track=cases.filter(c=>m!=='position'||c.id[0]==='s').map(c=>{
      const first=c.scores[pair[0]][m],last=c.scores[pair[1]][m];
      const state=first===last?(last?'hit':'miss'):(last?'won':'lost');
      const alt=title(c)+' · '+(first?'通过':'未通过')+' → '+(last?'通过':'未通过');
      return '<span title="'+alt+'" class="'+state+'"></span>'
    }).join('');
    return '<article class="stat"><div class="stathead">'+metrics[m]+'<span title="变化幅度，单位为百分点" class="shift '+(v>0?'up':v<0?'down':'')+'">'+delta(v)+'</span></div>'+
      '<div class="statnum">'+pct(r.base_pct)+icon('arrow',20)+'<strong>'+pct(r.test_pct)+'</strong></div><div class="track">'+track+'</div>'+
      '<div class="statmeta"><span>'+r.base+' / '+r.n+' → '+r.test+' / '+r.n+' 题</span><span>'+(r.wins&&r.losses?'改善 '+r.wins+' · 退步 '+r.losses:r.wins?'改善 '+r.wins+' 题':r.ties===r.n?'全部持平':'退步 '+r.losses+' 题')+'</span></div></article>';
  }).join('');
}
function flags(s){
  return ['count','position','photo'].filter(k=>s[k]!==null).map(k=>'<span class="rating '+(s[k]?'pass':'fail')+'">'+icon(s[k]?'check':'close',13)+short[k]+'</span>').join('');
}
function picture(s,label,caption,tint=false){
  return '<figure><button class="picture" data-full="'+s.full+'" aria-label="查看原图 · '+label+'"><img src="'+s.src+'" alt="'+title(task)+' · '+label+'"><span class="label '+(tint?'accent':'')+'">'+label+'</span><span class="zoom">'+icon('expand',15)+'</span></button><figcaption class="imgcaption">'+caption+'</figcaption></figure>';
}
function output(k,last){
  const s=task.scores[k];
  return picture(s,names[k],'<strong>识别数量 '+number(s)+'</strong><span class="badges">'+flags(s)+'</span>',last);
}
function intermediate(){
  let asset=task.draft, label='SVG 草图', desc='程序构图', code='查看 SVG';
  if(cap()){
    asset=task.intermediate;
    const edit=task.cap.history.filter(e=>e.code_ok).at(-1);
    label=edit?'代码编辑稿':'中间帧';
    desc=edit?'第 '+edit.applied_edit_step+' 步编辑 · 回到第 '+edit.applied_reentry_step+' 步':'第 42 步预览 · 未编辑';
    code='查看 Python';
  } else if(pair==='AC')desc='仅供提示词改写';
  const link=asset.code?'<a class="textlink" href="'+asset.code+'" target="_blank" rel="noopener">'+icon('code',15)+code+'</a>':'';
  return picture(asset,label,'<strong>'+desc+'</strong>'+link);
}
function splitViewer(left,right,leftName,rightName){
  return `<div class="slider">
    <img src="${right}" alt="${rightName}">
    <img class="left" src="${left}" alt="${leftName}">
    <span class="label">${leftName}</span><span class="label accent">${rightName}</span>
    <div class="handle">${icon('switch',20)}</div>
    <input type="range" min="0" max="100" value="50" aria-label="拖动分割线对比${leftName}和${rightName}">
  </div>`;
}
function slide(first,last){
  return '<figure>'+splitViewer(first.src,last.src,names[pair[0]],names[pair[1]])+'<figcaption class="imgcaption"><button class="textlink" data-full="'+first.full+'">左图 · '+number(first)+icon('expand',14)+'</button><span class="muted">拖动分割线对比</span><button class="textlink" data-full="'+last.full+'">右图 · '+number(last)+icon('expand',14)+'</button></figcaption></figure>';
}
function verdict(first,last){
  const change=last.joint-first.joint;
  let tag=change>0?'结构改善':change<0?'结构退步':last.joint?'结构均通过':'结构均未通过';
  let text='目标数量 '+task.include.map(e=>e.count).join(' + ')+'，两组分别识别出 '+number(first)+' 和 '+number(last)+'。';
  if(!cap()&&pair==='AD'&&task.id==='c03')text='直接生成少了一个花瓶。使用 SVG 和精修提示词后，6 个花瓶都能辨认，另一份判读对照片感有保留。';
  if(cap()){
    text=(task.cap.edits?'执行 '+task.cap.edits+' 次编辑，去噪网络共调用 '+task.cap.nfe+' 次。':'模型直接接受初稿，没有运行编辑代码。');
  }
  const notes=[first,last].map((s,i)=>s.note?names[pair[i]]+'（'+s.note+'）':'').filter(Boolean);
  if(notes.length&&!(pair==='AD'&&task.id==='c03'))text+=' '+notes.join('。')+'。';
  $('verdict').innerHTML=icon('info',18)+'<span><b>'+tag+'</b>　'+html(text)+'</span>';
}
function gallery(){
  const a=task.scores[pair[0]],b=task.scores[pair[1]];
  $('count').innerHTML='<b>'+String(caseIndex()+1).padStart(2,'0')+'</b> / 08';
  $('cases').innerHTML=cases.map(c=>'<button aria-pressed="'+active(c.id,task.id)+'" data-case="'+c.id+'" aria-label="'+title(c)+'"><img src="'+c.scores[cap()?'E':'D'].src+'" alt="">'+labels[c.id][0]+'</button>').join('');
  $('caseTitle').innerHTML=title(task)+'<span class="tag">'+(task.id[0]==='s'?'数量 + 位置':'纯计数')+'</span><span class="meta">#'+task.original_id+'</span>';
  $('prompt').textContent=task.prompt;
  document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',active(mode,b.dataset.view)));
  $('pictures').classList.toggle('splitmode',mode==='slide');
  $('pictures').innerHTML=mode==='trio'?output(pair[0],false)+intermediate()+output(pair[1],true):slide(a,b);
  verdict(a,b);
  renderProcess();
}
function tables(){
  const cols=Object.keys(metrics);
  $('summary').innerHTML='<thead><tr><th>输入条件</th>'+cols.map(m=>'<th><button data-metric="'+m+'" class="'+(m===metric?'sorted':'')+'">'+short[m]+(metric===m?' ↓':'')+'</button></th>').join('')+'</tr></thead><tbody>'+
  Object.entries(names).map(([k,n])=>{
    const cells=cols.map(m=>{
      const set=cases.map(c=>c.scores[k][m]).filter(v=>v!==null);
      return '<td>'+set.reduce((x,y)=>x+y,0)+' / '+set.length+'</td>'
    }).join('');
    return '<tr class="'+(pair.includes(k)?'highlighted':'')+'"><td><small>'+k+'</small>'+n+'</td>'+cells+'</tr>'
  }).join('')+'</tbody>';
  $('picked').textContent=short[metric]+' · '+pair[0]+' → '+pair[1];
  const hit=s=>s[metric]===null?'—':'<span class="'+(s[metric]?'pass':'fail')+'">'+(s[metric]?'✓':'×')+'</span>';
  $('samples').innerHTML='<thead><tr><th>点击查看样例</th><th>目标数量</th><th>'+names[pair[0]]+'</th><th>'+names[pair[1]]+'</th><th>'+short[metric]+'变化</th></tr></thead><tbody>'+
  cases.map(c=>{
    const a=c.scores[pair[0]],b=c.scores[pair[1]];
    const diff=b[metric]-a[metric];
    return '<tr><td><button data-focus="'+c.id+'">'+labels[c.id][0]+'</button></td><td>'+c.include.map(o=>o.count).join(' + ')+'</td>'+
      [a,b].map(v=>'<td>'+ (metric==='count'?number(v)+' ':'')+hit(v)+'</td>').join('')+'<td>'+(a[metric]===null?'—':diff>0?'<b class="pass">改善</b>':diff<0?'<b class="fail">退步</b>':'持平')+'</td></tr>'
  }).join('')+'</tbody>';
  const r=row(pair,metric);
  $('ablation').textContent=short[metric]+'判定　'+r.wins+' 题改善 · '+r.ties+' 题持平 · '+r.losses+' 题退步。'+groups[pair][2];
}
function draw(){overview();gallery();tables();keepState()}
function modal(title,body,image=false){
  $('modal').classList.remove('frameview','sourceview');
  $('modalTitle').textContent=title;
  $('body').innerHTML=body;
  $('modal').classList.toggle('image',image);
  $('modal').showModal();
  $('modal').scrollTop=0;
}
function downloads(){
  const files=[['comparison.csv','配对统计','所有对照组的正确数、变化与改善题号'],['cases.json','题目清单','GenEval++ 原始题号、英文提示与目标条件'],['review_comparison.csv','双份盲评记录','每张图的标注、分歧及备注'],['sensitivity.csv','评分一致性','对两份判读分别汇总'],['runs.csv','运行记录','耗时、去噪调用、模型分配显存峰值']];
  modal('下载实验数据','<div class="picks">'+files.map(([path,name,note])=>'<a href="downloads/'+path+'" download><span><b>'+name+'</b><small>'+note+' · '+path+'</small></span>'+icon('download',19)+'</a>').join('')+'</div>');
}
function details(){
  const file=cap()?task.intermediate:task.draft;
  let info='<h3>GenEval++ #'+task.original_id+'</h3><p lang="en">'+html(task.prompt)+'</p>';
  if(cap()){
    info+='<h3>Code as Pixels · LongCat-Image</h3><p>'+task.cap.history.map(h=>'第 '+h.round+' 轮　'+(h.code_ok?'在第 '+h.applied_edit_step+' 步执行编辑，回退至第 '+h.applied_reentry_step+' 步':h.action==='ACCEPT_AND_FINISH'?'接受当前图像':'未执行编辑')).join('<br>')+'<br>去噪网络调用 '+task.cap.nfe+' 次。</p>';
  }else{
    info+='<h3>GenClaw · 精修提示词</h3><p lang="en">'+html(task.colorPrompt)+'</p><p>'+groups[pair][2]+'</p>';
  }
  if(file.code)info+='<div class="picks"><a href="'+file.code+'" target="_blank" rel="noopener">查看本题的 '+(cap()?'Python 编辑代码':'SVG 源码')+icon('code',18)+'</a></div>';
  modal(title(task),info);
}
function choose(){
  modal('选择配对条件','<p>每组固定相同题目、分辨率与随机种子。pp 表示百分点。</p><div class="picks">'+Object.entries(groups).map(([k,v])=>'<button class="pickrow" data-pair="'+k+'" aria-pressed="'+active(pair,k)+'"><span><b>'+k[0]+' → '+k[1]+'　'+v[0]+'</b><small>'+v[1]+'</small></span>'+icon(k===pair?'check':'next',18)+'</button>').join('')+'</div>');
}
function enlarge(path,caption){
  const files={...task.scores,X:task.draft,Y:task.intermediate};
  const tag=Object.keys(files).find(k=>files[k].full===path);
  const name=caption||names[tag]||(cap()?'去噪中间图':'SVG 渲染图');
  modal(title(task)+' · '+name,'<img src="'+path+'" alt="'+name+'"><div class="fullfoot"><span class="meta">'+(files[tag]?.counts?'识别数量 '+number(files[tag]):'中间图')+'</span><a href="'+path+'" download>下载原始 PNG ↓</a></div>',true);
}
$('files').onclick=$('download').onclick=downloads;
$('morePairs').onclick=choose;
$('details').onclick=details;
$('previous').onclick=()=>advance(-1);
$('next').onclick=()=>advance(1);
$('close').onclick=()=>$('modal').close();
$('modal').onclick=e=>{if(e.target===$('modal'))$('modal').close()};
document.addEventListener('input',event=>{
  const input=event.target;
  if(input.matches('.slider input'))input.parentElement.style.setProperty('--x',input.value+'%');
});
document.addEventListener('click',event=>{
  const node=event.target.closest('button');
  if(!node)return;
  const d=node.dataset;
  if(d.pair)selectPair(d.pair);
  if(d.case)selectCase(d.case);
  if(d.view){mode=d.view;gallery();keepState()}
  if(d.full)enlarge(d.full,d.caption);
  if(d.focus){selectCase(d.focus);$('examples').scrollIntoView()}
  if(d.metric){metric=d.metric;tables();keepState()}
});
document.addEventListener('keydown',e=>{
  if($('modal').open||e.target.matches('input')||e.metaKey||e.ctrlKey||e.altKey)return;
  if(['ArrowLeft','ArrowRight'].includes(e.key))advance(e.key==='ArrowLeft'?-1:1);
});
function nav(){
  const links=[...document.querySelectorAll('nav a')];
  const atBottom=window.scrollY+window.innerHeight>=document.documentElement.scrollHeight-5;
  let index=0;
  links.forEach((link,i)=>{
    const target=document.querySelector(link.hash);
    if(!target.hidden&&target.getBoundingClientRect().top<117)index=i;
  });
  links.forEach((link,i)=>link.classList.toggle('active',i===(atBottom?links.length-1:index)));
}
initProcess();
draw();
window.addEventListener('scroll',nav,{passive:true});
nav();
