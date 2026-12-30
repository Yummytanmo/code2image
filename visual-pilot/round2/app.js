'use strict';

const {trials} = round2;
const $ = id => document.getElementById(id);
const safe = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const titles = {V01:'陶瓷圆锥', V02:'方尖碑', V03:'尖顶毡帽', V04:'木塔'};
const requests = {
  V01:'两只圆锥在底部都要有一圈凸环',
  V02:'三座方尖碑都要有宽于柱身的阶梯方座',
  V03:'三顶帽子都要在帽檐上方有一圈同色凸褶',
  V04:'两座木塔的彩色屋顶都要从柱身两侧挑出'
};
const names = {
  C:'两项粗算', SF:'仅精算阴影', MF:'仅精算镜像', SM:'两项精算',
  GW:'弱轮廓', GS:'深轮廓', LY:'图层配色', TP:'加强物理提示',
  BP:'基础建模', BF:'精细建模', DP:'基础建模＋细节', DF:'精细建模＋细节',
  TXT:'纯文本＋细节', D2:'平面精算＋细节', 'direct-BP':'基础渲染原图', 'direct-BF':'精细渲染原图'
};
const mainArms = ['C','SF','MF','SM','GW','GS','LY','TP','BP','BF'];
const groups = [
  ['原题 · 平面与 Blender', ['SM','BP','BF']],
  ['原题 · 阴影与镜像精度', ['C','SF','MF','SM']],
  ['原题 · 轮廓、配色与提示词', ['SM','GW','GS','LY','TP']],
  ['原题 · 全部十组', mainArms],
  ['追加题 · 明确要求细节', ['TXT','D2','DP','DF']],
  ['原题与追加题 · 同一引导图', ['BP','DP','BF','DF']],
  ['直接渲染与重绘', ['direct-BP','BP','direct-BF','BF']]
];
let scene = 'V04', seed = 42, mode = 'image', group = 4;
let deck = [], index = 0;
const sum = list => list.reduce((a,b) => a+b, 0);
const quality = row => row.quality.scores;
const details = row => [...row.detail.scores, ...quality(row)];
const full = row => Number(quality(row).every(Boolean));
const six = row => Number(details(row).every(Boolean));
const label = arm => '<span class="tag">'+arm+'</span>'+names[arm];
const buttons = entries => entries.map(([key,text]) =>
  '<button data-k="'+key+'">'+text+'</button>').join('');
const bits = ['布局','阴影','镜像','照片感'];
function flags(scores, judges) {
  const labels = scores.length === 2 ? ['实物细节','镜中细节'] : bits;
  return '<div class="scores">'+scores.map((x,i) => {
    const split = judges && judges.some(j => j.scores[i] !== x);
    return '<span class="bit '+(x?'pass':'fail')+(split?' contested" title="三份评分有分歧':'')+
      '">'+labels[i]+' '+x+'</span>';
  }).join('')+'</div>';
}
function votes(review) {
  const name = review.scores.length === 2 ? '细节 D / DM' : '整图 LSMP';
  const caption = name+' · 第 '+review.batch+' 批 · 编号 '+review.number;
  return '<b class="group">'+caption+'</b>'+review.judges.map((j,i) =>
    '<div class="judge"><b>评审 '+'ABC'[i]+'</b>'+flags(j.scores)+
    '<p>'+safe(j.note)+'</p></div>').join('');
}
function grade(row) {
  const marks = [row.quality];
  if (row.detail) marks.unshift(row.detail);
  return marks.map(m => flags(m.scores,m.judges)).join('');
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
function card(row) {
  function picture(field) {
    if (!row[field]) return '';
    const caption = !row.seed ? '原始渲染' : field === 'image' ? '成图' : '引导图';
    const title = [titles[scene],row.seed || '共享',row.arm,caption].join(' · ');
    const i = deck.push({title,src:row[field],row,field})-1;
    return '<button class="media" data-i="'+i+'" aria-label="放大 '+title+'"><img src="'+preview(row[field])+'" data-original="'+row[field]+
      '" alt="'+title+'" width="1024" height="1024"><span>'+caption+'</span></button>';
  }
  const media = !row.seed ? picture('image') : mode === 'both' ?
    picture('guide')+picture('image') : picture(mode);
  const score = row.quality.batch === 5 ? details(row) : quality(row);
  return '<article class="card" id="arm-'+row.arm+'"><div class="cardhead"><div>'+label(row.arm)+
    '</div><strong>'+sum(score)+' / '+score.length+'</strong></div><div class="figures">'+
    (media || '<p class="empty">纯文本没有引导图</p>')+'</div><div class="cardfoot">'+grade(row)+
    '<div class="meta"><span>准备 '+row.guideTime.toFixed(3)+' 秒</span><span>'+
    (row.seed ? '生成 '+row.elapsed.toFixed(2)+' 秒' : '直接渲染')+'</span></div>'+
    '<details><summary>提示词与逐票意见</summary><p lang="en">'+safe(row.prompt)+'</p>'+
    (row.detail ? votes(row.detail) : '')+votes(row.quality)+'</details></div></article>';
}
function render() {
  $('conditions').value = group;
  for (const [id,value] of [['scenes',scene],['seeds',seed],['modes',mode]]) {
    $(id).querySelectorAll('button').forEach(b =>
      b.setAttribute('aria-pressed', b.dataset.k === String(value)));
  }
  const rows = trials.filter(r => r.scene === scene && (r.seed === seed || !r.seed));
  deck = [];
  const arms = groups[group][1];
  $('gallery').className = mode === 'both' ? 'pairs' : arms.length === 4 ? 'four' : '';
  $('gallery').innerHTML = arms.map(a => card(rows.find(r => r.arm === a))).join('');
  const hint = group === 4 || group === 5 ? requests[scene]+'。' :
    group === 6 ? '原始渲染由两个种子共享。' : '';
  $('help').textContent = hint+'原题按四项计分，追加题按六项计分。原题 BP、BF 的额外细节评分仅供参考。'+
    (mode === 'both' ? '有引导的组左为输入，右为成图。' : '');
}
$('scenes').innerHTML = buttons(Object.entries(titles));
$('seeds').innerHTML = buttons([[42,42],[137,137]]);
$('conditions').innerHTML = groups.map(([name],i) => '<option value="'+i+'">'+name+'</option>').join('');
$('conditions').onchange = e => {group = Number(e.target.value); render();};
for (const id of ['scenes','seeds','modes']) {
  $(id).onclick = e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (id === 'scenes') scene = b.dataset.k;
    if (id === 'seeds') seed = Number(b.dataset.k);
    if (id === 'modes') mode = b.dataset.k;
    render();
  };
}

function zoom(i) {
  index = (i+deck.length)%deck.length;
  const item = deck[index];
  $('large').src = item.src;
  $('large').alt = $('current').textContent = item.title;
  $('links').innerHTML = '<div class="row"><div>'+(item.field === 'image' ? grade(item.row) : '引导输入')+
    '</div><a href="'+item.src+'" target="_blank" rel="noopener">打开原图 ↗</a></div>';
  if (!$('zoom').open) $('zoom').showModal();
}
$('gallery').onclick = e => {
  const b = e.target.closest('button[data-i]');
  if (b) zoom(Number(b.dataset.i));
};
$('prev').onclick = () => zoom(index-1);
$('next').onclick = () => zoom(index+1);
$('exit').onclick = () => $('zoom').close();
$('zoom').onclick = e => {if (e.target === $('zoom')) $('zoom').close();};
document.addEventListener('keydown', e => {
  if ($('zoom').open && ['ArrowLeft','ArrowRight'].includes(e.key)) {
    e.preventDefault();
    zoom(index+(e.key === 'ArrowRight' ? 1 : -1));
  }
});

const rowsFor = arm => trials.filter(r => r.arm === arm);
const armLink = arm => '<button data-arm="'+arm+'">'+label(arm)+'</button>';
const cells = values => values.map(value => '<td>'+value+'</td>').join('');
const totals = (rows,fields) => fields(rows[0]).map((_,i) => sum(rows.map(r => fields(r)[i])));
const countCells = (values,n) => cells(values.map(x => x+' / '+n));
const photoVotes = row => row.quality.judges.map(j => j.scores[3]);
function detailTable() {
  $('dt').innerHTML = [...groups[4][1],'BP','BF'].map(arm => {
    const rows = rowsFor(arm);
    return '<tr><th>'+armLink(arm)+'</th>'+
      countCells([...totals(rows,details), sum(rows.map(full))],rows.length)+
      '<td class="avg">'+(arm.startsWith('B') ? '—' : sum(rows.map(six))+' / '+rows.length)+'</td></tr>';
  }).join('');
  const df = rowsFor('DF');
  $('df-rows').innerHTML = df.map(row => {
    const name = titles[row.scene]+' · '+row.seed;
    return '<tr><th><button data-example="'+row.scene+'-'+row.seed+'">'+name+'</button></th>'+
      cells(details(row).map(x => '<span class="bit '+(x?'pass':'fail')+'">'+x+'</span>'))+
      cells([photoVotes(row).join(' / '),six(row) ? '通过' : '未过'])+'</tr>';
  }).join('');
  $('df-total').innerHTML = '<tr><th>通过数 / 8 张</th>'+
    cells([...totals(df,details),totals(df,photoVotes).join(' / '),sum(df.map(six))])+'</tr>';
}
function mainTable() {
  $('summary').innerHTML = [...mainArms,'direct-BP','direct-BF'].map(arm => {
    const rows = rowsFor(arm);
    const counts = totals(rows,quality);
    const times = rows.map(r => r.elapsed+r.guideTime).sort((a,b) => a-b);
    const n = rows.length;
    const median = (times[n/2-1]+times[n/2])/2;
    return '<tr><th>'+armLink(arm)+'</th>'+countCells(counts,n)+
      '<td class="avg">'+(100*sum(counts)/(4*n)).toFixed(1)+'%</td>'+
      cells([sum(rows.map(full))+' / '+n,median.toFixed(2)+' 秒'])+'</tr>';
  }).join('');
}
function pairTable() {
  const comparisons = ['BP-SM','BF-SM','BF-BP','SF-C','MF-C','SM-SF','SM-MF',
    'SM-C','GW-GS','GW-SM','GS-SM','LY-SM','TP-SM'];
  const signed = x => (x>0?'+':'')+x;
  $('effects').innerHTML = comparisons.map(pair => {
    const [a,b] = pair.split('-');
    const pairs = rowsFor(a).map(x => [x,rowsFor(b).find(y => y.scene === x.scene && y.seed === x.seed)]);
    const diff = pairs.map(([x,y]) => sum(quality(x))-sum(quality(y)));
    const outcomes = [1,0,-1].map(sign => diff.filter(d => Math.sign(d) === sign).length);
    const gain = fn => signed(sum(pairs.map(([x,y]) => fn(x)-fn(y))));
    return '<tr><th>'+a+' − '+b+'</th>'+cells([outcomes.join(' / '),
      signed(Number((25*sum(diff)/pairs.length).toFixed(2))),gain(r => quality(r)[1]),
      gain(r => quality(r)[2]),gain(full)])+'</tr>';
  }).join('');
}
document.addEventListener('click', e => {
  const button = e.target.closest('button[data-arm],button[data-example]');
  if (!button) return;
  const arm = button.dataset.arm || 'DF';
  if (button.dataset.example) {
    const [s,n] = button.dataset.example.split('-');
    scene = s;
    seed = Number(n);
  }
  group = arm.startsWith('direct-') ? 6 : groups[4][1].includes(arm) ? 4 :
    button.closest('#dt') ? 5 : 3;
  mode = 'image';
  render();
  const selected = $('arm-'+arm);
  if (button.closest('#df-rows')) selected.querySelector('details').open = true;
  selected.querySelector('.media').focus({preventScroll:true});
  selected.scrollIntoView({block:'start'});
});
detailTable();
mainTable();
pairTable();
render();
