'use strict';
const $=id=>document.getElementById(id);
const safe=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const scenes={V01:'陶瓷圆锥',V02:'方尖碑',V03:'尖顶毡帽',V04:'木塔'};
const demands={V01:'蓝色高锥和赭色矮锥的底部都要有一圈凸环。',V02:'红、青、黄三座方尖碑都要有宽于柱身的阶梯方座。',V03:'紫、绿、橙三顶毡帽都要有帽檐上方的同色凸褶。',V04:'红、蓝两座木塔的彩色屋顶都要从柱身两侧挑出。'};
const names={FULL:'完整渲染',GEO:'几何色块',PHY:'阴影与倒影',SEL:'实物与倒影',ROI:'三区域引导',ADP:'指定部件',EDIT:'定向重绘',REF:'双图参考'};
const descriptions={
 FULL:'完整的精细 Blender 渲染，包括灯、桌面和背景。重新生成第二轮 DF 的八张图并对照原始像素。',
 GEO:'按精细网格投影形成纯色轮廓。明确给出实物、倒影、阴影、镜框与灯位，省去材质和明暗。',
 PHY:'在 GEO 上只还原阴影和镜中物体的渲染像素，实物保持平面色块。',
 SEL:'在 GEO 上还原实物和镜中物体的渲染像素，保留色块投影。',
 ROI:'在 GEO 上还原实物、镜中物体和投影。其余区域仍用平面示意，放开背景和桌面质感。',
 ADP:'根据题干选择实物和倒影的同一部件，仅露出相应高度带。由底向上量，瓷环为 0–34%，碑座 0–32%，帽褶 4–40%，屋檐 49–87%。这是手写规则，没有训练策略。',
 EDIT:'使用 FULL 输入，追加重绘指令。明确要求锁定相机和投影关系，同时将桌面、墙面和物体改成真实材质。',
 REF:'在 EDIT 的基础上再给一张同题同种子的纯文本成图，指定其只提供材质和氛围。使用第二轮 TXT 的首次输出，未挑图，耗时包含这张参考的生成。'
};
const arms=Object.keys(names),data=round3.trials;
const captions={
 FULL:'用整张 Blender 渲染图作引导',
 GEO:'用色块标出物体、光影和镜框',
 PHY:'只还原阴影和倒影的渲染像素',
 SEL:'只还原实物和倒影的渲染像素',
 ROI:'只保留实物、倒影和阴影的渲染',
 ADP:'只还原指定部件和对应倒影',
 EDIT:'与 FULL 同图，加材质重绘指令',
 REF:'在 EDIT 上增加一张外观参考图'
};
const groups=[
 ['完整渲染与区域引导',['FULL','GEO','ROI']],
 ['局部渲染对照',['GEO','PHY','SEL','ROI']],
 ['指定部件与整体',['FULL','ADP','SEL']],
 ['重绘与双图参考',['FULL','EDIT','REF']],
 ['相同提示词的 6 种方法',arms.slice(0,6)],
 ['全部 8 种方法',arms],
 ['自选两种方法',null],
 ['主对照 · 三种引导',['FULL','ROI','EDIT']]
];
const fields=['布局','阴影','镜像','照片感','实物细节','镜中细节'];
const url=new URLSearchParams(location.search);
let scene=Object.hasOwn(scenes,url.get('scene'))?url.get('scene'):'V03';
let seed=url.get('seed')==='42'?42:137, mode='both', vote=-1;
let group=groups.some((_,i)=>String(i)===url.get('group'))?Number(url.get('group')):7;
let baseline='FULL', compare='ROI', rows=[], index=0, zoomMode='both';
if(arms.includes(url.get('arm'))){
 group=6;
 if(arms.includes(url.get('base'))) baseline=url.get('base');
 compare=url.get('arm');
 if(compare===baseline)compare=baseline==='FULL'?'ROI':'FULL';
}
const record=(s,t,a)=>data.find(r=>r.scene===s&&r.seed===t&&r.arm===a);
const rating=(r,i=vote)=>i===-1?r.quality.scores:r.quality.judges[i].scores;
const quantity=(xs,p)=>xs.filter(p).length;
const good=s=>s.every(Boolean);
const phys=s=>good(s.slice(0,3));
const five=s=>phys(s)&&s[4]&&s[5];
const btns=(items,k)=>items.map(([v,n])=>'<button data-k="'+v+'" aria-pressed="'+(String(v)===String(k))+'">'+n+'</button>').join('');
const badge=a=>'<span class="tag">'+a+'</span>'+names[a];
function flags(s,j){
 return '<div class="scores">'+s.map((x,k)=>'<span class="bit '+(x?'pass':'fail')+(j&&j.some(v=>v.scores[k]!==x)?' contested':'')+'">'+fields[k]+(x?' ✓':' ×')+'</span>').join('')+'</div>';
}
function preview(path) {
  return location.protocol === 'file:' ? path : 'preview/'+path.replace(/\.png$/,'.webp');
}
document.addEventListener('error',event=>{
  const target=event.target;
  if(target instanceof HTMLImageElement && target.dataset.original && target.src.endsWith('.webp')){
    target.src=target.dataset.original;
  }
},true);
const tags={guide:'引导图',image:'生成图',aux:'外观参考'};
const tested=arms.map(a=>data.filter(r=>r.arm===a));
function resultSummary(r){
 const s=rating(r,-1), first=rows[0], ref=rating(first,-1);
 const changes=[];
 for(const [v,cls,label] of [[1,'gain','新增通过'],[0,'loss','退步']]){
   const delta=fields.filter((_,k)=>s[k]===v&&s[k]!==ref[k]);
   if(delta.length)changes.push('<span class="'+cls+'">'+label+'　'+delta.join('、')+'</span>');
 }
 const note=r===first?'本图基准':('对比 '+first.arm);
 const difference=r===first?(phys(s)?'物理三项通过':'物理未全过')+' · '+(s[3]?'照片感通过':'照片感未过'):
   changes.join('')||'六项判定相同';
 return '<div class="difference"><b>'+note+'</b><div>'+difference+'</div></div>';
}
function totals(arm){
 const scores=tested[arms.indexOf(arm)].map(r=>rating(r,-1));
 return '<div class="totals"><b>全组</b>物理 '+quantity(scores,phys)+'/8<span>照片感 '+quantity(scores,s=>s[3])+
   '/8</span><span>六项全过 '+quantity(scores,good)+'/8</span></div>';
}
function card(r,n){
 const blind=mode==='blind', title=blind?'样例 '+(n+1):r.arm, s=rating(r,-1), j=r.quality.judges;
 function pic(k){
   const alt=title+' · '+tags[k];
   return '<button data-i="'+n+'" data-kind="'+k+'" class="media" aria-label="放大'+alt+'"><img src="'+preview(r[k])+
     '" data-original="'+r[k]+'" alt="'+alt+'"><span>'+tags[k]+'</span></button>';
 }
 const head='<div class="cardhead"><div>'+(blind?title:badge(r.arm))+'</div>'+
   (blind?'':'<strong class="'+(good(s)?'perfect':'')+'">本图 '+s.reduce((x,y)=>x+y,0)+' / 6</strong>')+'</div>';
 const caption=blind?'':'<p class="caption">'+captions[r.arm]+'</p>';
 const media=mode==='both'?pic('guide')+pic('image'):pic(mode==='guide'?'guide':'image');
 const aux=(mode==='both'||mode==='guide')&&r.aux?'<div class="aux">'+pic('aux')+
   '<span><b>第二张输入</b>同场景、同种子的外观参考图</span></div>':'';
 const foot=blind?'':'<div class="cardfoot">'+flags(s,j)+resultSummary(r)+totals(r.arm)+aux+
   '<details><summary>提示词与逐票理由<span>'+r.total.toFixed(2)+' 秒</span></summary><p>'+descriptions[r.arm]+'</p>'+
   '<p>渲染像素占主引导图的 '+Number((100*r.fraction).toFixed(2))+'%。准备 '+r.guideTime.toFixed(3)+' 秒 · 另备参考 '+r.auxiliaryTime.toFixed(3)+' 秒 · 推理 '+r.elapsed.toFixed(3)+' 秒</p><p lang="en">'+safe(r.prompt)+'</p>'+
   j.map((v,i)=>'<div class="judge"><b>AI 评审 '+('ABC'[i])+'</b>'+flags(v.scores)+'<p>'+safe(v.note)+'</p></div>').join('')+'</details></div>';
 return '<article class="card" id="card-'+n+'">'+head+caption+'<div class="figures">'+media+'</div>'+foot+'</article>';
}
const modes=[['both','引导 + 生成'],['image','只看生成图'],['guide','只看引导图'],['blind','盲看']];
$('conditions').innerHTML=[7,0,1,2,3,4,5,6].map(i=>'<option value="'+i+'">'+groups[i][0]+'</option>').join('');
$('baseline').innerHTML=$('alternative').innerHTML=arms.map(a=>'<option value="'+a+'">'+a+' · '+names[a]+'</option>').join('');
function render(){
 $('scenes').innerHTML=btns(Object.entries(scenes),scene);
 $('seeds').innerHTML=btns([[42,42],[137,137]],seed);
 $('conditions').value=group;
 $('shortcuts').innerHTML=btns([[7,'主对照'],[5,'全部 8 种'],[6,'自选两种']],group);
 $('custom').hidden=group!==6;
 $('baseline').value=baseline;
 $('alternative').value=compare;
 $('modes').innerHTML=btns(modes,mode);
 rows=(groups[group][1]||[baseline,compare]).map(a=>record(scene,seed,a));
 $('gallery').className=(rows.length===2?'pairs':rows.length%4===0?'four':'')+' '+mode;
 $('controls').classList.toggle('blind',mode==='blind');
 $('help').textContent=demands[scene];
 $('legend').textContent=mode==='blind'?'隐藏方法和评分，保持原顺序。切换视图可核对方法。':
   '✓ 通过　× 未通过　虚线表示评审有分歧。每组共 8 张生成图。';
 $('gallery').innerHTML=rows.map(card).join('');
}
function update(){
 render();
 if(location.protocol==='file:')return;
 const query=new URLSearchParams({scene,seed});
 if(group===6){query.set('base',baseline);query.set('arm',compare)}
 else if(group!==7)query.set('group',group);
 history.replaceState(null,'','?'+query+'#compare');
}
function pick(a,s=scene,t=seed){
 baseline='FULL';compare=a==='FULL'?'ROI':a;group=6;scene=s;seed=t;mode='both';
 update();$('compare').scrollIntoView({block:'start'});
}
function zoom(n,view=zoomMode){
 // Keep the first method fixed when comparing outputs.
 if(view==='compare'&&n===0&&zoomMode!=='compare')n=1;
 const start=view==='compare'?1:0, count=rows.length-start;
 index=start+(n-start+count)%count;
 const r=rows[index], blind=mode==='blind';
 zoomMode=blind?'image':view==='aux'&&!r.aux?'both':view;
 const title=blind?'样例 '+(index+1):r.arm+' · '+names[r.arm];
 $('current').textContent=[scenes[scene],seed,title].join(' · ');
 $('prev').hidden=$('next').hidden=count===1;
 const choices=[['both','引导 + 生成'],['compare','成图对比'],['guide','引导图'],['image','生成图']];
 if(r.aux)choices.push(['aux','参考 + 生成']);
 $('zoomModes').hidden=blind;
 $('zoomModes').innerHTML=blind?'':btns(choices,zoomMode);
 const items=zoomMode==='compare'?[[rows[0],'image'],[r,'image']]:
   zoomMode==='both'?[[r,'guide'],[r,'image']]:zoomMode==='aux'?[[r,'aux'],[r,'image']]:[[r,zoomMode]];
 $('large').className=items.length===2?'dual':'';
 $('large').innerHTML=items.map(([trial,k])=>{
   const label=zoomMode==='compare'?trial.arm+' · '+names[trial.arm]:tags[k];
   const link=blind?'':'<a href="'+trial[k]+'" target="_blank" rel="noopener">打开原图 ↗</a>';
   return '<figure><img src="'+trial[k]+'" alt="'+label+'"><figcaption>'+label+link+'</figcaption></figure>';
 }).join('');
 $('links').innerHTML=blind?'':zoomMode==='compare'?resultSummary(r):flags(rating(r,-1),r.quality.judges);
 if(!$('zoom').open)$('zoom').showModal();
}
$('prev').onclick=()=>zoom(index-1);$('next').onclick=()=>zoom(index+1);$('exit').onclick=()=>$('zoom').close();
$('zoom').onclick=e=>{if(e.target===$('zoom'))$('zoom').close()};
document.addEventListener('keydown',e=>{
 if($('zoom').open&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();zoom(index+(e.key==='ArrowLeft'?-1:1))}
});
$('conditions').onchange=e=>{group=Number(e.target.value);update()};
$('baseline').onchange=e=>{
 if(e.target.value===compare)compare=baseline;
 baseline=e.target.value;update();
};
$('alternative').onchange=e=>{
 if(e.target.value===baseline)baseline=compare;
 compare=e.target.value;update();
};
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.i!==undefined){zoom(Number(b.dataset.i),b.dataset.kind==='aux'?'aux':mode);return}
 if(b.dataset.arm){pick(b.dataset.arm,b.dataset.scene,Number(b.dataset.seed)||seed);return}
 const k=b.dataset.k;if(k===undefined)return;
 switch(b.parentNode.id){
  case 'seeds':seed=Number(k);break;
  case 'scenes':scene=k;break;
  case 'modes':mode=k;break;
  case 'shortcuts':group=Number(k);break;
  case 'zoomModes':zoom(index,k);return;
  case 'raters':vote=Number(k);stats();return;
 }
 update();
});
const median=arr=>{const v=arr.slice().sort((a,b)=>a-b);return .5*(v[3]+v[4])};
const titleButton=a=>'<th><button data-arm="'+a+'">'+badge(a)+'</button></th>';
const rowcells=(counts,highlight)=>counts.map((x,i)=>'<td'+(i===highlight?' class="avg"':'')+'>'+x+'</td>').join('');
function stats(){
 $('raters').innerHTML=btns([[-1,'多数票'],[0,'评审 A'],[1,'评审 B'],[2,'评审 C']],vote);
 $('summary').innerHTML=tested.map((group,i)=>{
   const g=group.map(r=>rating(r));
   const values=[...[0,1,2,4,5,3].map(k=>quantity(g,s=>s[k])),quantity(g,phys),quantity(g,five),quantity(g,good)];
   return '<tr>'+titleButton(arms[i])+rowcells(values.map(x=>x+' / 8'),8)+'<td>'+median(group.map(r=>r.total)).toFixed(2)+'</td></tr>';
 }).join('');
 $('score-note').textContent='当前口径共 '+quantity(data,r=>good(rating(r)))+' / 64 张六项全过。时间为重新准备一张引导图与一次热推理之和的中位数，REF 含参考图推理。未计权重加载、机器间传输与人工编程。各组均在 30 秒参考上限内。';
 $('effects').innerHTML=tested.slice(1).map((g,i)=>{
   const pairs=g.map(r=>[rating(r),rating(record(r.scene,r.seed,'FULL'))]);
   const both=pairs.filter(([x,y])=>phys(x)&&phys(y));
   const nums=[both.length,quantity(pairs,([x,y])=>!phys(x)&&phys(y)),quantity(pairs,([x,y])=>phys(x)&&!phys(y)),
     quantity(both,([x,y])=>x[3]>y[3]),quantity(both,([x,y])=>x[3]<y[3]),quantity(both,([x,y])=>five(x)&&five(y)&&x[3]>y[3])];
   return '<tr>'+titleButton(arms[i+1])+rowcells(nums,5)+'</tr>';
 }).join('');
 $('matrix-head').innerHTML='<tr><th>逐图核对</th>'+tested[0].map(r=>'<th>'+scenes[r.scene]+'<span>'+r.seed+'</span></th>').join('')+'</tr>';
 $('matrix').innerHTML=tested.map((g,i)=>'<tr>'+titleButton(arms[i])+g.map(r=>{
   const s=rating(r),z=good(s)?'all':phys(s)?'physical':s[3]?'photo':'';
   return '<td><button class="'+z+'" data-scene="'+r.scene+'" data-seed="'+r.seed+'" data-arm="'+r.arm+'" title="'+fields.map((f,j)=>f+(s[j]?'✓':'×')).join('　')+'">'+(s[0]+s[1]+s[2])+'/3　'+(s[3]?'✓':'×')+'</button></td>';
 }).join('')+'</tr>').join('');
}
$('methods').innerHTML=arms.map((a,i)=>{
 const groups=tested[i],p=groups.reduce((sum,r)=>sum+r.fraction,0)*100/groups.length;
 return '<article><div><button class="link" data-arm="'+a+'">'+a+' · '+names[a]+' ↗</button><small>渲染像素 '+Number(p.toFixed(2))+'%</small></div><p>'+descriptions[a]+'</p></article>';
}).join('');
$('npass').innerHTML=quantity(data,r=>good(rating(r,-1)))+'<small> / 64</small>';
render();stats();
