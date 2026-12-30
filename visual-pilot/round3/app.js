'use strict';
const $=id=>document.getElementById(id);
const safe=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const scenes={V01:'陶瓷圆锥',V02:'方尖碑',V03:'尖顶毡帽',V04:'木塔'};
const demands={V01:'蓝色高锥和赭色矮锥的底部都要有一圈凸环。',V02:'红、青、黄三座方尖碑都要有宽于柱身的阶梯方座。',V03:'紫、绿、橙三顶毡帽都要有帽檐上方的同色凸褶。',V04:'红、蓝两座木塔的彩色屋顶都要从柱身两侧挑出。'};
const names={FULL:'完整渲染',GEO:'几何色块',PHY:'阴影与倒影',SEL:'实物与倒影',ROI:'三个区域',ADP:'指定部件',EDIT:'重绘指令',REF:'双图参考'};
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
const groups=[
 ['完整渲染与区域引导',['FULL','GEO','ROI']],
 ['逐步加入局部渲染',['GEO','PHY','SEL','ROI']],
 ['只传指定部件',['FULL','ADP','SEL']],
 ['改变指令与参考图',['FULL','EDIT','REF']],
 ['同提示词六组',arms.slice(0,6)],['全部八组',arms],['与完整渲染配对',[]],['完整渲染、区域引导与重绘',['FULL','ROI','EDIT']]
];
const fields=['布局','阴影','镜像','照片感','实物细节','镜中细节'];
const url=new URLSearchParams(location.search);
let scene=Object.hasOwn(scenes,url.get('scene'))?url.get('scene'):'V03';
let seed=url.get('seed')==='42'?42:137, mode='image', group=7, compare='ROI', deck=[], index=0, vote=-1;
if(arms.includes(url.get('arm'))){group=6;compare=url.get('arm');}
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
function card(r,n){
 const blind=mode==='blind', title=blind?'样例 '+(n+1):r.arm, s=rating(r,-1), j=r.quality.judges;
 function pic(k){
   const tag={image:'成图',guide:'引导',aux:'外观参考'}[k];
   const i=deck.push({src:r[k],title:[scenes[scene],seed,title,tag].join(' · '),r,k})-1;
   return '<button data-i="'+i+'" class="media" aria-label="放大'+title+tag+'"><img src="'+preview(r[k])+'" data-original="'+r[k]+'" alt="'+title+tag+'"><span>'+tag+'</span></button>';
 }
 const media=mode==='both'?pic('guide')+pic('image'):pic(mode==='guide'?'guide':'image');
 const aux=(!blind&&r.aux)?'<div class="aux">'+pic('aux')+'<span>第二张输入取自上轮纯文本成图</span></div>':'';
 const foot=blind?'':'<div class="cardfoot">'+flags(s,j)+aux+
   '<div class="meta"><span>'+ (phys(s)?'物理三项通过':'物理有误')+' · '+(s[3]?'有照片感':'照片感未过')+'</span><span>'+r.total.toFixed(2)+' 秒</span></div>'+
   '<details><summary>提示词、耗时与评审理由</summary><p>'+descriptions[r.arm]+'</p><p>准备 '+r.guideTime.toFixed(3)+' 秒 · 另备参考 '+r.auxiliaryTime.toFixed(3)+' 秒 · 推理 '+r.elapsed.toFixed(3)+' 秒</p><p lang="en">'+safe(r.prompt)+'</p>'+
   j.map((v,i)=>'<div class="judge"><b>AI 评审 '+('ABC'[i])+'</b>'+flags(v.scores)+'<p>'+safe(v.note)+'</p></div>').join('')+'</details></div>';
 return '<article class="card" id="card-'+n+'"><div class="cardhead"><div>'+(blind?title:badge(r.arm))+'</div>'+(blind?'':'<strong>'+s.reduce((x,y)=>x+y,0)+' / 6</strong>')+'</div><div class="figures">'+media+'</div>'+foot+'</article>';
}
function render(){
 $('scenes').innerHTML=btns(Object.entries(scenes),scene);
 $('seeds').innerHTML=btns([[42,42],[137,137]],seed);
 $('conditions').innerHTML=groups.map(([n],i)=>'<option value="'+i+'">'+(i===6?'FULL 与 '+compare:n)+'</option>').join('');
 $('conditions').value=group;
 $('modes').innerHTML=btns([['image','成图'],['guide','引导图'],['both','并排'],['blind','盲看']],mode);
 const shown=group===6?['FULL',compare==='FULL'?'ROI':compare]:groups[group][1];
 deck=[];
 const rows=shown.map(a=>record(scene,seed,a));
 $('gallery').className=mode==='both'||rows.length===2?'pairs':rows.length%4===0?'four':'';
 $('help').textContent=demands[scene]+(mode==='both'?' 左侧为引导，右侧为成图。':'')+(mode==='blind'?' 仅隐藏标签，顺序与成图视图一致。':'');
 $('gallery').innerHTML=rows.map(card).join('');
}
function pick(a,s=scene,t=seed,m='image'){
 compare=a==='FULL'?'ROI':a;group=6;scene=s;seed=t;mode=m;
 render();$('compare').scrollIntoView({block:'start'});
}
function zoom(n){
 index=(n+deck.length)%deck.length;
 const v=deck[index];$('large').src=v.src;$('current').textContent=$('large').alt=v.title;
 $('links').innerHTML='<div class="row">'+(v.k==='image'&&mode!=='blind'?flags(rating(v.r,-1),v.r.quality.judges):'')+
   (mode==='blind'?'':'<a href="'+v.src+'" target="_blank" rel="noopener">打开原图 ↗</a>')+'</div>';
 if(!$('zoom').open)$('zoom').showModal();
}
$('prev').onclick=()=>zoom(index-1);$('next').onclick=()=>zoom(index+1);$('exit').onclick=()=>$('zoom').close();
$('zoom').onclick=e=>{if(e.target===$('zoom'))$('zoom').close()};
document.addEventListener('keydown',e=>{
 if($('zoom').open&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();zoom(index+(e.key==='ArrowLeft'?-1:1))}
});
$('conditions').onchange=e=>{group=Number(e.target.value);render()};
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.i!==undefined){zoom(Number(b.dataset.i));return}
 if(b.dataset.arm){pick(b.dataset.arm,b.dataset.scene,Number(b.dataset.seed)||seed,b.dataset.mode);return}
 const k=b.dataset.k;if(k===undefined)return;
 switch(b.parentNode.id){
  case 'seeds':seed=Number(k);break;
  case 'scenes':scene=k;break;
  case 'modes':mode=k;break;
  case 'raters':vote=Number(k);stats();return;
 }
 render();
});
const median=arr=>{const v=arr.slice().sort((a,b)=>a-b);return .5*(v[3]+v[4])};
const titleButton=a=>'<th><button data-arm="'+a+'">'+badge(a)+'</button></th>';
const rowcells=(counts,highlight)=>counts.map((x,i)=>'<td'+(i===highlight?' class="avg"':'')+'>'+x+'</td>').join('');
const tested=arms.map(a=>data.filter(r=>r.arm===a));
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
 return '<article><div><button class="link" data-mode="both" data-arm="'+a+'">'+a+' · '+names[a]+' ↗</button><small>渲染像素 '+Number(p.toFixed(2))+'%</small></div><p>'+descriptions[a]+'</p></article>';
}).join('');
$('npass').innerHTML=quantity(data,r=>good(rating(r,-1)))+'<small> / 64</small>';
render();stats();
