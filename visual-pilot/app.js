'use strict';
const records = window.PILOT_RECORDS;
// The standalone ZIP cannot include another copy of itself.
if (location.protocol==='file:') {
  const download=document.querySelector('header .primary');
  download.href='data/records.csv';
  download.download='records.csv';
  download.title='下载逐图评分和评语 CSV';
  document.querySelector('.files a[href="download.zip"]').remove();
}
const $ = id => document.getElementById(id);
const icon = name => '<svg aria-hidden="true"><use href="#'+name+'"/></svg>';
const escapeText = s => s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const axes = ['布局','阴影','镜像','照片感'];
const scenes = {
  V01:['陶瓷圆锥','两件陶瓷圆锥，一高一矮，灯在右上方。','M12 3 3 18c0 4 18 4 18 0L12 3Zm-9 15c1-4 17-4 18 0'],
  V02:['方尖碑','红、青绿、金黄三座方尖碑，青绿色较矮，灯在右上方。','M12 2 7 8l-2 12 7 2 7-2-2-12-5-6Zm0 20V10L7 8m5 2 5-2'],
  V03:['尖顶毡帽','梅紫、苔绿、焦橙三顶尖帽，灯在左上方。','M5 15 11 3q1-2 2 0l6 12q-7 4-14 0Zm1-2q-9 4 0 7 6 2 12 0 9-3 0-7'],
  V04:['木塔','两座木塔，分别有红色和蓝色尖顶，灯在左上方。','M12 2 4 11h16L12 2ZM6 11v10h12V11m-6 10V11'],
};
const arms = {
  B:['基础布局','只给前景色块、镜框和灯位，不提示阴影与镜像。'],
  S:['仅阴影','根据精细几何和点光源计算桌面的投影。'],
  M:['仅镜像','根据精细几何和平面镜计算反射物体。'],
  C:['粗略计算','用方柱近似物体，同时提供粗略阴影和镜像。'],
  SM:['精细计算','阴影和镜像共用精细几何，不展示额外的物体轮廓。'],
  GS:['精算加轮廓','在精算两项的基础上，额外画出 3 像素宽的精细轮廓。']
};
const examples = {
  'V01-42':'两只圆锥都很逼真，但镜框和实物遮住了倒影底部。长阴影也容易超出画面，这一组没有一张整图通过。',
  'V01-137':'精算后，镜子左边仍多出半个蓝锥。加上轮廓的 GS 图中，两只圆锥的倒影才完整对应。它是轮廓有益的反例。',
  'V02-42':'看镜中的顶部。粗算把方尖碑变成了平顶柱子，精算恢复了三座尖顶。红色与青绿色方尖碑旁的重影仍让阴影项失分。',
  'V02-137':'精算保住了三座尖顶的颜色和形状。加上轮廓后，右上方出现了两处灯光，布局项失分。',
  'V03-42':'注意镜中的帽尖。基础布局出现多余的帽子，粗算让紫帽和橙帽变成了柱形，精算则恢复了三顶尖帽。紫帽的重影仍有争议。',
  'V03-137':'换一个种子，镜框只保留了帽尖。六种条件的镜像都未通过，精算主要改善了阴影。',
  'V04-42':'镜里多出了木塔或底座。精算后投影更清楚，但镜中的塔依然不能和实物一一对应。',
  'V04-137':'粗算、精算和精算加轮廓这三种条件都通过了四项检查。换成种子 42，同一场景却没有一张整图通过。'
};
const groups = {precision:['B','C','SM'], outline:['C','SM','GS'],factor:['B','S','M','SM'],all:Object.keys(arms)};
const byKey = new Map(records.map(r=>[[r.scene,r.seed,r.arm].join('-'),r]));
const find = (scene, seed, arm) => byKey.get([scene,seed,arm].join('-'));
const query = new URLSearchParams(location.search);
let scene = Object.hasOwn(scenes,query.get('scene')) ? query.get('scene') : 'V03';
let seed = query.get('seed')==='137' ? 137 : 42;
let group = Object.hasOwn(groups,query.get('group')) ? query.get('group') : 'precision';
let mode='photo', blind=false, items=[], source='vote', lightbox=[], active=0, detailMode='photo', detailSource='vote';
function setPressed(id,key) {
  $(id).querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.key===String(key)));
}
function onChoose(id,handler) {
  $(id).addEventListener('click',e=>{
    const b=e.target.closest('button');
    if (b && !b.disabled) handler(b.dataset.key);
  });
}
function syncAddress() {
  if(location.protocol==='file:') return;
  const url=new URL(location.href);
  url.search=new URLSearchParams({scene,seed,group});
  history.replaceState(null,'',url);
}
function scoresOf(r,from='vote') {return from==='vote'?r.scores:r.judges[+from].scores}
const sum = list => list.reduce((a,b)=>a+b,0);
const percent = value => (Math.round(value*1000)/10)+'%';
const score = (r,from) => sum(scoresOf(r,from))/4;
const nameOf = (r,i) => blind?'匿名图 '+(i+1):arms[r.arm][0];
function metrics(r,from='vote') {
  return scoresOf(r,from).map((v,k)=>{
    const n=sum(r.judges.map(j=>j.scores[k]));
    return '<span class="metric '+(v?'yes':'no')+(from==='vote'&&n!==0&&n!==3?' disputed':'')+'" title="'+axes[k]+' · '+n+' / 3 票通过">'+
      icon(v?'check':'cross')+axes[k]+'<span class="sr">'+(v?'通过':'未通过')+'</span></span>';
  }).join('');
}
function picture(r,view,i) {
  const alt=scenes[r.scene][0]+' · '+nameOf(r,i);
  if (view!=='split') return '<img class="full" width="1024" height="1024" alt="'+alt+(view==='guide'?'引导图':'成图')+'" src="'+(view==='guide'?r.guide:r.image)+'">';
  return '<img class="full" width="1024" height="1024" alt="'+alt+'成图" src="'+r.image+'"><img class="full cover" width="1024" height="1024" alt="'+alt+'引导图" src="'+r.guide+'">'+
    '<div class="rule"><span>'+icon('prev')+icon('next')+'</span></div><input class="drag" type="range" aria-label="'+alt+'的引导图覆盖比例" min="0" max="100" value="50">';
}
document.addEventListener('input',e=>{
  if(e.target.matches('.drag'))e.target.parentElement.style.setProperty('--pos',e.target.value+'%');
});
function shuffle(list){
  for(let i=list.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[list[i],list[j]]=[list[j],list[i]]}
}
function repaint() {
  setPressed('scenes',scene);setPressed('seeds',seed);setPressed('modes',mode);
  $('combination').value=group;
  $('blind').setAttribute('aria-pressed',blind);
  $('blind').querySelector('span').textContent=blind?'揭晓':'盲看';
  $('modes').querySelectorAll('button').forEach(b=>b.disabled=blind);
  items=groups[group].map(a=>find(scene,seed,a));
  if(blind)shuffle(items);
  $('gallery').className=items.length===4?'grid four':'grid';
  $('gallery').innerHTML=items.map((r,i)=>{
    const n=nameOf(r,i);
    const control='<button class="enlarge" data-index="'+i+'" aria-label="放大'+n+'">'+icon('zoom')+'</button>';
    return '<article class="sample"><div class="media '+mode+'">'+picture(r,mode,i)+control+'</div>'+
      '<div class="caption"><div class="capline"><button data-index="'+i+'" class="capname">'+
      (blind?'':'<b class="arm a-'+r.arm+'">'+r.arm+'</b>')+n+'</button>'+
      (blind?'':mode==='guide'?'<small>程序引导图</small>':'<strong>'+percent(score(r))+'</strong>')+'</div>'+
      (blind?'':mode==='guide'?'<p class="desc">'+arms[r.arm][1]+'</p>':'<div class="metrics">'+metrics(r)+'</div>')+'</div></article>';
  }).join('');
  const summary=blind?'顺序已随机打乱。先判断投影和镜像是否正确，再点击「揭晓」查看原来的分组和评分。':
    mode==='guide'?'色块、光源和镜框在同一场景下保持一致。两颗种子使用相同的引导图，差异来自后续采样。':
    examples[scene+'-'+seed];
  $('insight').innerHTML=icon('light')+'<div><strong>'+(blind?'盲看模式':mode==='guide'?'程序输入':'场景观察')+'</strong><span>'+summary+'</span></div>';
}
function change() {repaint();syncAddress()}
$('scenes').innerHTML=Object.entries(scenes).map(([key,d])=>'<button data-key="'+key+'"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+d[2]+'"/></svg>'+d[0]+'</button>').join('');
onChoose('scenes',key=>{scene=key;change()});
onChoose('seeds',key=>{seed=+key;change()});
onChoose('modes',key=>{mode=key;repaint()});
$('combination').onchange=e=>{group=e.target.value;change()};
$('blind').onclick=()=>{blind=!blind;mode='photo';repaint()};
$('promptBtn').onclick=()=>{
  const r=find(scene,seed,'B');
  $('promptDialog').querySelector('.prompt-text').innerHTML='<strong>'+scenes[scene][1]+'</strong><p lang="en">'+escapeText(r.prompt)+'</p>';
  $('promptDialog').showModal();
};
document.querySelectorAll('[data-example]').forEach(b=>b.onclick=()=>{
  const [s,n,c]=b.dataset.example.split(',');
  scene=s;seed=+n;group=c;blind=false;mode='photo';change();location.hash='compare';
  $('compare').scrollIntoView();
});
$('gallery').onclick=e=>{
  const b=e.target.closest('button[data-index]');
  if(b)openModal(items,+b.dataset.index,mode,'vote');
};
function openModal(list,index,view,from) {
  lightbox=list;active=index;detailMode=view;detailSource=from;
  drawDetail();
  $('modal').showModal();
}
function drawDetail(){
  const r=lightbox[active], name=nameOf(r,active);
  const current=detailMode==='guide'?'引导图':'生成图';
  const voter=detailSource==='vote'?'多数票':'评审 '+'ABC'[+detailSource];
  const caption=scenes[r.scene][0]+' · 种子 '+r.seed;
  const detail='<div class="detail"><h3>'+r.arm+' · '+name+'</h3><p>'+arms[r.arm][1]+'</p>'+
    '<div class="detail-score">'+voter+'<strong>'+percent(score(r,detailSource))+'</strong></div>'+
    '<div class="metrics">'+metrics(r,detailSource)+'</div><h4>三轮 AI 盲评</h4>'+
    r.judges.map((j,i)=>'<div class="judge"><div><b>'+'ABC'[i]+'</b><div class="metrics">'+metrics(r,String(i))+'</div></div><p>'+escapeText(j.note)+'</p></div>').join('')+
    '<p class="runtime">耗时 '+r.elapsed.toFixed(3)+' 秒 · 含引导图 '+(r.guideTime*1000).toFixed(2)+' 毫秒</p>'+
    '<a href="'+(detailMode==='guide'?r.guide:r.image)+'" class="link" download>'+icon('download')+'下载'+current+' PNG</a></div>';
  $('view').innerHTML='<div class="modalbar"><strong>'+caption+'</strong><button class="square" data-close aria-label="关闭">'+icon('cross')+'</button></div>'+
    '<div class="details-body'+(blind?' anon':'')+'"><div class="preview"><div class="media '+detailMode+'">'+picture(r,detailMode,active)+'</div>'+
    '<div class="controls"><button class="square" data-step="-1" aria-label="上一张">'+icon('prev')+'</button><span>'+(active+1)+' / '+lightbox.length+'</span>'+
    (blind?'':'<button id="flip" class="button">'+icon('layers')+(detailMode==='guide'?'看成图':'看引导图')+'</button>')+
    '<button class="square" data-step="1" aria-label="下一张">'+icon('next')+'</button></div></div>'+(blind?'':detail)+'</div>';
}
function step(n){
  active=(active+n+lightbox.length)%lightbox.length;
  drawDetail();
}
$('view').onclick=e=>{
  const b=e.target.closest('button');
  if(!b)return;
  if(b.dataset.step)step(+b.dataset.step);
  if(b.id==='flip'){detailMode=detailMode==='guide'?'photo':'guide';drawDetail()}
};
document.querySelectorAll('dialog').forEach(d=>d.addEventListener('click',e=>{
  if(e.target===d || e.target.closest('[data-close]')) d.close();
}));
document.addEventListener('keydown',e=>{
  if(!($('modal').open)||e.altKey||e.ctrlKey||e.metaKey||e.target.matches('input'))return;
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();step(e.key==='ArrowLeft'?-1:1)}
  if(e.key.toLowerCase()==='g'&&!blind)$('flip').click();
});
function paintStats(){
  setPressed('raters',source);
  const totals=rows=>axes.map((_,i)=>sum(rows.map(r=>scoresOf(r,source)[i])));
  const pass=rows=>rows.filter(r=>score(r,source)===1&&r.elapsed<=30).length;
  $('rows').innerHTML=groups.all.map(a=>{
    const rows=records.filter(r=>r.arm===a), t=totals(rows), quality=sum(t)/32;
    return '<tr><th><b class="arm a-'+a+'">'+a+'</b>'+arms[a][0]+'</th>'+
      t.map(n=>'<td>'+n+'<small> / 8</small></td>').join('')+
      '<td><div class="bar"><span><i style="width:'+percent(quality)+'"></i></span><b>'+percent(quality)+'</b></div></td><td>'+pass(rows)+'<small> / 8</small></td></tr>';
  }).join('');
  const counts=totals(records);
  const who=source==='vote'?'多数票':'评审 '+'ABC'[+source];
  $('score-note').textContent=who+' · 48 张图中，'+axes.map((a,i)=>counts[i]+' 张通过'+a+'检查').join('，')+'，'+pass(records)+' 张整图通过。';
  $('legend-label').textContent='当前显示'+who+'的四项平均分';
  $('matrix').innerHTML=Object.entries(scenes).map(([s,v])=>[42,137].map(k=>{
    const cells=groups.all.map(a=>{
      const r=find(s,k,a),q=score(r,source);
      return '<td><button class="heat h'+(4*q)+'" data-id="'+[s,k,a].join('-')+'" aria-label="'+v[0]+' 种子 '+k+' '+a+' '+percent(q)+'">'+percent(q)+'</button></td>';
    });
    return '<tr><th>'+v[0]+' <small>'+k+'</small></th>'+cells.join('')+'</tr>';
  }).join('')).join('');
}
$('matrix').onclick=e=>{
  const b=e.target.closest('[data-id]');if(!b)return;
  const r=byKey.get(b.dataset.id);
  if(blind){blind=false;repaint()}
  openModal(groups.all.map(a=>find(r.scene,r.seed,a)),groups.all.indexOf(r.arm),'photo',source);
};
onChoose('raters',key=>{source=key;paintStats()});
$('definitions').innerHTML=Object.entries(arms).map(([key,x])=>'<dt>'+key+' · '+x[0]+'</dt><dd>'+x[1]+'</dd>').join('');
const nav=[...document.querySelectorAll('nav a')];
function highlight() {
  const current=nav.filter(a=>document.querySelector(a.hash).getBoundingClientRect().top<145).pop()||nav[0];
  nav.forEach(a=>a.classList.toggle('active',a===current));
}
window.addEventListener('scroll',highlight,{passive:true});
repaint();paintStats();highlight();
