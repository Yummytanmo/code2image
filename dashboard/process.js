'use strict';

// Short Chinese summaries of the logged decisions. The complete model text is
// available alongside each summary, separately from the blind evaluation.
const judgements = {
  c01:['能辨认出前后两排各两只玩具熊，照片感符合要求。'],
  c02:['前景有五头牛，模型认为草地最左边还有一头很小的牛。', '现在能看到五头牛，背景里没有多余的牛。'],
  c03:['初稿只有五个花瓶，题目要求六个。', '共六个花瓶。左后方的紫色花瓶虽然被遮挡，但有独立的瓶口、瓶颈和瓶身。'],
  c04:['前排三个、中间一个、后排三个，共七只杯子，符合题目要求。'],
  s01:['三只钟和一只猫的数量正确。钟横跨整面墙，最右边的钟在猫的上方，位置不符合要求。', '三只钟都在猫的左侧，右侧有一只猫，数量和位置符合要求。'],
  s02:['上方两台电视，下方两把伞。题目没有限定颜色或材质。'],
  s03:['左侧两只熊后露出一块电脑屏幕，右侧另有一台电脑几乎被挡住。无法确认三台电脑都清楚地出现在右侧。', '左边两只玩具熊，右边三台打开的笔记本电脑，均能清楚辨认。'],
  s04:['两个行李箱叠放在三个甜甜圈上方，符合模型对相对位置的判断。']
};
const editsInWords = {
  c02:'从相邻草地取样，用柔化边缘的小块草地覆盖最左边的黑白斑点，保留前景的牛。',
  c03:'提取琥珀色花瓶的轮廓，缩小并调成紫色，放到左后方。保留前排花瓶的遮挡关系。',
  s01:'用周围墙面的颜色填补旧钟的位置，把三只钟缩小至原来的 71%，在左侧排成三角形并补上阴影。',
  s03:'修补玩具熊身后的屏幕，拆开右侧重叠的电脑并缩小重排，让键盘可见。'
};

function initProcess(){
  $('traceCase').innerHTML=cases.map((c,i)=>
    `<option value="${c.id}">0${i+1}　${labels[c.id][0]} · ${c.cap.edits?'编辑':'未编辑'}</option>`
  ).join('');
  $('traceCase').onchange=e=>selectCase(e.target.value);
  $('tracePrevious').onclick=()=>advance(-1);
  $('traceNext').onclick=()=>advance(1);
  // The navigation entry also works from GenClaw and keeps the selected question.
  $('processLink').onclick=()=>{if(!cap())selectPair('EF')};
  window.addEventListener('hashchange',()=>{
    if(location.hash==='#process'&&!cap()){
      selectPair('EF');
      $('process').scrollIntoView();
    }
  });
  $('trajectory').onclick=event=>{
    const button=event.target.closest('button');
    if(!button)return;
    if(button.id==='openPython')return openPython();
    if(button.id==='compareFrames')return showFrame(2,task.cap.history[0].applied_edit_step,true);
    if(button.hasAttribute('data-step')){
      const round=Number(button.closest('[data-round]').dataset.round);
      showFrame(round, Number(button.dataset.step));
    }
  };
  $('modal').addEventListener('keydown',event=>{
    if(!$('modal').classList.contains('frameview')||event.target.matches('input'))return;
    if(event.key==='ArrowLeft'||event.key==='ArrowRight'){
      event.preventDefault();
      $('body').querySelector(event.key==='ArrowLeft'?'[data-frame-prev]':'[data-frame-next]').click();
    }
  });
}

function renderProcess(){
  $('process').hidden=$('jumpProcess').hidden=!cap();
  if(!cap()){
    $('trajectory').replaceChildren();
    return;
  }
  $('traceCase').value=task.id;
  const run=task.cap;
  const [first,second]=run.history;
  const status=run.edits?`第 ${first.applied_edit_step} 步编辑 → 第 ${first.applied_reentry_step} 步重新去噪`:'直接接受初稿';
  $('trajectory').innerHTML=`
    <div class="trace-intro">
      <div><strong>${title(task)}</strong><span class="meta">GenEval++ #${task.original_id}</span></div>
      <p lang="en">${html(task.prompt)}</p>
      <div class="trace-totals"><b>${status}</b><span>VLM 调用 ${run.vlm_calls} 次</span><span>去噪网络调用 ${run.nfe} 次</span></div>
    </div>
    ${samplingStage(first)}
    ${first.code_ok?editStage(first)+samplingStage(second):''}
    ${outcome()}`;
}

function stageHeading(n,heading,note){
  return `<div class="stage-heading"><span class="stage-index">${n}</span><h3>${heading}</h3><span>${note}</span></div>`;
}

function samplingStage(h){
  const run=task.cap;
  const resumed=h.round===2;
  const chosen=run.history[0];
  const first=chosen.applied_reentry_step;
  const head=resumed
    ? stageHeading(3,'重新去噪',`第 ${first} → ${run.steps} 步 · 追加 ${run.steps-first} 次去噪`)
    : stageHeading(1,'初次采样',`LongCat-Image · ${run.steps} 步`);
  const note=resumed
    ? `将编辑稿编码回潜空间，在白色掩码内加入新噪声，掩码外沿用原轨迹的估计。恢复到第 ${first} 步的噪声水平后，继续对整张图去噪。`
    : 'LongCat 先完成整轮采样。视觉模型（VLM）查看各步的预测图和初稿，再决定是否回到某一步编辑。点击图片可逐帧查看。';
  const frames=h.frames.map(f=>{
    const selected=h.code_ok && f.step===h.applied_edit_step;
    const label=f.step===run.steps?(resumed?'最终图':'初稿'):selected?'编辑输入':'';
    const alt=`${resumed?'重新去噪':'初次采样'} · 第 ${f.step} 步 ${label}`;
    return `<button data-step="${f.step}" class="trace-frame${selected?' selected':''}" aria-label="放大${alt}">
      <span class="trace-image"><img src="${f.src}" alt="${alt}"><span class="magnify">${icon('expand',15)}</span></span>
      <span class="frame-label">第 ${f.step} 步${label?`<em>${label}</em>`:''}</span>
    </button>`;
  }).join('');
  const compare=resumed?`<button id="compareFrames" style="--span:${chosen.frames.length-h.frames.length}">
      ${icon('split',24)}<b>同一步数对比</b><span>滑动查看两轮差异</span></button>`:'';
  return `<article class="stage" data-round="${h.round}">
    ${head}<p class="stage-note">${note}</p>
    ${resumed?noiseSettings(chosen):''}
    <div class="filmstrip frames-${h.frames.length}">${compare}${frames}</div>
    ${decision(h)}
  </article>`;
}

function noiseSettings(h){
  const sigma=`${h.applied_edit_sigma.toFixed(5)} → ${h.applied_reentry_sigma.toFixed(5)}`;
  return `<div class="noise-settings">
    <span>噪声水平 σ　<b>${sigma}</b></span>
    <span>噪声来源　<b>${html(h.eps_mode)}</b></span>
    <span>随机去噪 SDE　<b>前 ${h.sde_steps} 步</b></span>
    <span>强度 η　<b>${h.eta}</b></span>
    <span>作用范围　<b>${h.sde_region==='mask'?'掩码内':'全图'}</b></span>
  </div>`;
}

function decision(h){
  const editing=h.action==='EDIT';
  const action=editing?'需要编辑':h.round===1?'直接接受':'接受结果';
  return `<div class="decision ${editing?'needs-edit':''}">
    <div class="decision-heading"><b>第 ${h.round} 轮 VLM 判断</b><span>${action}</span></div>
    <p>${html(judgements[task.id][h.round-1])}</p>
    <details class="diagnosis"><summary>查看模型原文${editing?'与编辑计划':''}</summary>
      <div lang="en"><b>GPT-6.2-Sol · ${html(h.action)}</b><p>${html(h.diagnosis)}</p>
      ${h.code_plan?`<b>Code plan</b><p>${html(h.code_plan)}</p>`:''}</div>
    </details>
  </div>`;
}

function editStage(h){
  const input=h.frames.find(f=>f.step===h.applied_edit_step);
  const fraction=(h.mask_frac*100).toFixed(2)+'%';
  function photo(asset,caption,info){
    return `<figure>
      <button class="trace-image" data-full="${asset.full}" data-caption="${caption}" aria-label="放大${caption}">
        <img src="${asset.src}" alt="${caption}"><span class="magnify">${icon('expand',16)}</span>
      </button>
      <figcaption><b>${caption}</b> ${info}</figcaption>
    </figure>`;
  }
  return `<article class="stage">
    ${stageHeading(2,'Python 像素编辑',`编辑第 ${h.applied_edit_step} 步的预测图`)}
    <p class="stage-note">${editsInWords[task.id]}</p>
    <div class="edit-split">
      <div class="edit-media">
        ${photo(input,'编辑前',`第 ${input.step} 步`)}
        ${photo(h.draft,'编辑后','去噪前')}
        ${photo(h.mask,'掩码 Mask',fraction)}
      </div>
      <div class="source-card">
        <div class="source-bar"><b>${icon('code')} Python</b><button id="openPython">完整代码 ${icon('expand',14)}</button></div>
        ${pythonBlock(h.python)}
      </div>
    </div>
    <div class="mask-note">代码在 512 × 512 预览上执行，修改区域合并回 1024 × 1024 的预测图。白色掩码由像素差异向外扩展 16 像素得到，占全图 ${fraction}。</div>
    ${h.code_repaired?'<div class="repair-note">初版代码未能执行，系统额外调用了一次 VLM 修复代码。这里展示实际运行的版本。</div>':''}
  </article>`;
}

function outcome(){
  const final=task.scores.F;
  let message=task.cap.edits?'':'模型接受了初稿，流程在此结束。本题没有生成编辑代码、掩码或第二轮采样图。';
  if(!final.joint)message+=' 盲评按物体中心所在半区判定。'+final.note+'，因此位置未通过。';
  else if(!final.photo)message+=' 结构合格，照片感未通过。'+final.note+'。';
  else if(task.id==='c02')message+=' 盲评在编辑前后都认出五头牛。原图左边缘的黑白斑点没有单独计数。';
  return `<div class="trace-outcome"><b>最终图盲评</b><span class="badges">${flags(final)}</span>
    ${message?`<span>${html(message)}</span>`:''}</div>`;
}

// Match a few Python token classes only for display. Escape every segment,
// including unmatched content. The model's source is never evaluated.
function pythonBlock(code){
  const chunks=code.split(/(#[^\n]*|'[^'\n]*'|"[^"\n]*"|\b(?:def|import|from|as|for|in|return|if|else|None)\b|\b\d+(?:\.\d+)?\b)/g);
  const rendered=chunks.map((part,i)=>{
    if(i%2===0)return html(part);
    const cls=part[0]==='#'?'comment':/^['"]/.test(part)?'string':/^\d/.test(part)?'number':'keyword';
    return `<span class="${cls}">${html(part)}</span>`;
  }).join('');
  return `<pre tabindex="0" aria-label="Python 编辑代码"><code>${rendered}</code></pre>`;
}

function openPython(){
  const h=task.cap.history[0];
  modal('Python 编辑代码 · '+labels[task.id][0],`
    <div class="source-actions"><span>第 ${h.applied_edit_step} 步 · ${h.code_repaired?'修复后执行':'执行成功'}</span>
      <a class="textlink" href="${h.draft.code}" download>${icon('download')} 下载代码</a>
    </div>${pythonBlock(h.python)}`);
  $('modal').classList.add('sourceview');
}

// Navigate only snapshots that actually exist. An early re-entry step does not
// imply a cached image at that step.
function showFrame(round,step,paired=false){
  const history=task.cap.history;
  const frames=history[round-1].frames;
  const index=frames.findIndex(f=>f.step===step);
  const frame=frames[index];
  const other=round===1?2:1;
  const match=history[other-1]?.frames.find(f=>f.step===step);
  const label=paired?'两轮对比':round===1?'初次采样':'重新去噪';
  const heading=`${labels[task.id][0]} · ${label} · 第 ${step} 步`;
  const swap=match?`<button class="textlink" id="swapRound">${icon('switch')} 切换到${round===1?'重新去噪':'初次采样'}</button>`:'';
  const photo=paired?splitViewer(match.full,frame.full,'初次采样','重新去噪'):`<img src="${frame.full}" alt="${heading}">`;
  const footer=paired?`<a href="${match.full}" download>初次采样 PNG ↓</a><a href="${frame.full}" download>重新去噪 PNG ↓</a>`
    :`${swap||'<span class="meta">采样快照</span>'}<a href="${frame.full}" download>下载 PNG ↓</a>`;
  modal(heading,`
    ${photo}
    <div class="frame-controls">
      <button class="square" aria-label="上一帧" data-frame-prev>${icon('prev')}</button>
      ${frames.map(f=>`<button data-goto="${f.step}" aria-pressed="${f.step===step}" aria-label="第 ${f.step} 步">${f.step}</button>`).join('')}
      <button class="square" aria-label="下一帧" data-frame-next>${icon('next')}</button>
    </div>
    <div class="fullfoot">${footer}</div>`,true);
  $('modal').classList.add('frameview');
  const go=delta=>showFrame(round,frames[(index+delta+frames.length)%frames.length].step,paired);
  $('body').querySelector('[data-frame-prev]').onclick=()=>go(-1);
  $('body').querySelector('[data-frame-next]').onclick=()=>go(1);
  $('body').querySelectorAll('[data-goto]').forEach(button=>button.onclick=()=>showFrame(round,+button.dataset.goto,paired));
  if(!paired&&match)$('swapRound').onclick=()=>showFrame(other,step);
  $('body').querySelector('[aria-pressed="true"]').focus({preventScroll:true});
}
