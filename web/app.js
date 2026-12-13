'use strict';
let model, original, result, busy=false, fresh=false;
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n=(x,d=1)=>Number(x).toLocaleString('ru-RU',{maximumFractionDigits:d});
const money=x=>n(x,0)+' ₽';
function stale(){fresh=false;$('status').textContent='Параметры изменены. Нажмите «Рассчитать».';$('csv').disabled=$('json').disabled=true;}
function payload(){
 const options={deadline:Number($('deadline').value)};
 if(model.tasks.some(t=>t.id==='B'))options.delivery_delay=Number($('delay').value);
 if(model.resources.finish)options.finisher_capacity=Number($('finish').value);
 if(model.resources.electric)options.electrician_capacity=Number($('electric').value);
 return {model,baseline_model:original,options,policy:$('policy').value,runs:Number($('runs').value),seed:Number($('seed').value)};
}
function configureAvailability(){
 const delivery=model.tasks.some(t=>t.id==='B');
 $('delay').disabled=busy||!delivery;
 for(const [id,key] of [['finish','finish'],['electric','electric']]){
  $(id).disabled=busy||!model.resources[key];
 }
 document.querySelectorAll('[data-preset]').forEach(button=>{
  const key=button.dataset.preset;
  const unavailable=key.startsWith('delay')?!delivery:key==='finish2'?!model.resources.finish||original.resources.finish.capacity>=100:key==='electric2'?!model.resources.electric||original.resources.electric.capacity>=100:false;
  button.disabled=busy||unavailable;
 });
}
function initializeControls(){
 $('delay').value=0;$('deadline').value=model.deadline??30;
 for(const [id,key] of [['finish','finish'],['electric','electric']]){
  $(id).value=model.resources[key]?.capacity??1;
  $(id).min=Math.max(1,...model.tasks.filter(t=>t.resource===key).map(t=>t.units??1));
 }
 $('policy').value='slack';
 configureAvailability();
}
function lockControls(lock){document.querySelectorAll('input,select,[data-preset],#reset').forEach(e=>e.disabled=lock);configureAvailability();}
async function calculate(){if(busy)return;const invalid=Array.from(document.querySelectorAll('input,select')).find(e=>!e.checkValidity());if(invalid){invalid.reportValidity();$('status').textContent='Исправьте неверное значение перед расчётом.';return;}document.querySelectorAll('[data-task]').forEach(input=>{const t=model.tasks.find(t=>t.id===input.dataset.task),d=Number(input.value),ratio=d/t.duration;t.optimistic*=ratio;t.pessimistic*=ratio;t.duration=d;});busy=true;lockControls(true);const requestPayload=payload();$('calculate').disabled=true;$('status').textContent='Рассчитываем расписание и риск…';$('error').hidden=true;
 try{const response=await fetch('/api/calculate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(requestPayload)});const data=await response.json();if(!response.ok)throw Error(data.error||'Ошибка расчёта');result=data;render();fresh=true;$('json').disabled=$('csv').disabled=false;$('status').textContent=`Рассчитано · ${data.model.tasks.length} работ · ${data.risk.runs} прогонов · seed ${data.risk.seed}`;}
 catch(e){$('error').hidden=false;$('error').textContent=e.message;$('status').textContent='Расчёт не выполнен.';fresh=false;$('csv').disabled=$('json').disabled=true;}
 finally{busy=false;lockControls(false);$('calculate').disabled=false;}}
function render(){const p=result.plan,r=result.risk,b=result.baseline,delta=p.duration-b.duration;
 $('duration').textContent=n(p.duration)+' дн.';$('delta').textContent=delta===0?'Как в исходном плане':`${delta>0?'+':''}${n(delta)} дн. к исходному плану`;
 $('cpm').textContent=n(p.cpm.duration)+' дн.';$('prob').textContent=n(r.on_time*100,1)+'%';$('ci').textContent=`95% интервал: ${n(r.on_time_ci95[0]*100)}–${n(r.on_time_ci95[1]*100)}%`;
 $('cost').textContent=money(p.cost);const dc=p.cost-b.cost;$('costdelta').textContent=dc===0?'Как в исходном плане':`${dc>0?'+':''}${money(dc)} к исходному плану`;
 renderGantt();renderTable();renderRisk();
 const waits=Object.entries(p.tasks).filter(([,v])=>v.resource_wait>1e-8).sort((a,b)=>b[1].resource_wait-a[1].resource_wait);
 const t=Object.fromEntries(result.model.tasks.map(t=>[t.id,t]));
 const lines=[['Ресурсные ограничения',`Добавляют ${n(p.duration-p.cpm.duration)} дн. к нижней границе CPM. Это разница двух расчётов, не резерв всего проекта.`],['Соблюдение заданного срока',p.late?`Расписание выходит за срок на ${n(p.late)} дн.`:`Запас до заданного срока: ${n(p.deadline-p.duration)} дн.; неопределённость учитывается в риск-эксперименте.`]];
 if(waits.length){const [i,v]=waits[0];lines.push([`${i} · ${t[i].name}`,`${v.reason}. Ожидание после готовности: ${n(v.resource_wait)} дн.`]);}
 $('explain').innerHTML=lines.map(([a,b])=>`<div class="why"><b>${esc(a)}</b><span>${esc(b)}</span></div>`).join('');}
function renderGantt(){const p=result.plan,ts=result.model.tasks,W=900,L=230,R=18,H=38+ts.length*28+24,max=Math.max(p.duration,p.deadline)*1.06,scale=(W-L-R)/max;
 let svg=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Диаграмма Ганта с ресурсными ограничениями">`;
 for(let d=0,step=Math.max(1,Math.ceil(max/12));d<=max;d+=step){const x=L+d*scale;svg+=`<line x1="${x}" y1="22" x2="${x}" y2="${H-15}" stroke="#e9ece4"/><text x="${x}" y="13" font-size="10" fill="#7b847a">${d}</text>`;}
 ts.forEach((t,i)=>{const v=p.tasks[t.id],y=30+i*28,color=p.cpm.critical.includes(t.id)?'#385b78':'#94a0aa';svg+=`<text x="0" y="${y+13}" font-size="11" fill="#354337">${esc(t.id+'  '+t.name)}</text><rect x="${L+v.start*scale}" y="${y}" width="${Math.max(2,(v.finish-v.start)*scale)}" height="18" rx="0" fill="${color}"><title>${esc(t.name)}: ${n(v.start)}–${n(v.finish)}. ${esc(v.reason)}</title></rect>`;});
 const x=L+p.deadline*scale;svg+=`<line x1="${x}" y1="20" x2="${x}" y2="${H-15}" stroke="#263e34" stroke-dasharray="4 4"/><text x="${x}" y="${H}" text-anchor="end" font-size="10" fill="#354337">Срок: ${n(p.deadline)}</text></svg>`;$('gantt').innerHTML=svg;}
function renderTable(){const p=result.plan;
 $('tasktable').innerHTML=model.tasks.map(t=>{const v=p.tasks[t.id];return `<tr><td>${esc(t.id)}</td><td>${esc(t.name)}</td><td>${esc(t.predecessors.join(', ')||'—')}</td><td>${esc(t.resource?model.resources[t.resource].name:'Не требуется')}</td><td><input aria-label="Длительность ${esc(t.id)}" data-task="${esc(t.id)}" type="number" min="0" max="10000" step="any" value="${t.duration}"></td><td class="riskrange">${n(t.optimistic,2)}–${n(t.pessimistic,2)}</td><td>${n(v.start)} → ${n(v.finish)}</td><td title="${esc(v.reason)}">${n(v.resource_wait)} дн.</td></tr>`;}).join('');
 $('tasktable').querySelectorAll('input').forEach(input=>{input.addEventListener('input',()=>{input.setCustomValidity('');stale();});input.addEventListener('change',()=>{const t=model.tasks.find(t=>t.id===input.dataset.task),d=Number(input.value);if(!Number.isFinite(d)||d<=0){input.setCustomValidity('Введите положительную длительность');input.reportValidity();return;}input.setCustomValidity('');const ratio=d/t.duration;t.optimistic*=ratio;t.pessimistic*=ratio;t.duration=d;stale();});});}
function renderRisk(){const r=result.risk,values=r.durations,lo=Math.min(...values),hi=Math.max(...values),width=(hi-lo||1)/12,bins=Array(12).fill(0);values.forEach(v=>bins[Math.min(11,Math.floor((v-lo)/width))]++);const top=Math.max(...bins);let s='<svg viewBox="0 0 270 110" role="img" aria-label="Распределение срока сдачи">';bins.forEach((count,i)=>{const h=72*count/top;s+=`<rect x="${12+i*20}" y="${80-h}" width="16" height="${h}" rx="0" fill="${lo+i*width>=result.plan.deadline?'#8e5353':'#94a0aa'}"><title>${n(lo+i*width)}–${n(lo+(i+1)*width)} дней: ${count} прогонов</title></rect>`;});s+=`<text x="12" y="101" font-size="10" fill="#6d766e">${n(lo)} дн.</text><text x="248" y="101" text-anchor="end" font-size="10" fill="#6d766e">${n(hi)} дн.</text></svg>`;$('histogram').innerHTML=s;$('riskmeta').textContent=`P50: ${n(r.p50)} дн. · P90: ${n(r.p90)} дн. В 90% прогонов срок не превышал P90.`;}
function csvText(data){
 const rows=[['Код','Работа','Старт, дни','Финиш, дни','Резерв CPM, дни','Ожидание бригады, дни','Объяснение']];
 for(const task of data.model.tasks){const v=data.plan.tasks[task.id];rows.push([task.id,task.name,v.start,v.finish,data.plan.cpm.tasks[task.id].slack,v.resource_wait,v.reason]);}
 const cell=value=>{const s=String(value);return /[",\r\n]/.test(s)?'"'+s.replaceAll('"','""')+'"':s;};
 return rows.map(row=>row.map(cell).join(',')).join('\r\n')+'\r\n';
}
function exportFile(format){
 if(!fresh)return;
 const isCSV=format==='csv';
 const blob=new Blob(isCSV?['\ufeff',csvText(result)]:[JSON.stringify(result,null,2)],{type:isCSV?'text/csv;charset=utf-8':'application/json;charset=utf-8'});
 const url=URL.createObjectURL(blob),a=document.createElement('a');
 a.href=url;a.download=isCSV?'stroyplan-schedule.csv':'stroyplan-result.json';
 document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('calculate').onclick=calculate;
$('json').onclick=()=>exportFile('json');
$('csv').onclick=()=>exportFile('csv');
function preset(key){
 initializeControls();
 if(key==='delay3')$('delay').value=3;
 if(key==='delay8')$('delay').value=8;
 if(key==='finish2')$('finish').value=original.resources.finish.capacity+1;
 if(key==='electric2')$('electric').value=original.resources.electric.capacity+1;
 document.querySelectorAll('[data-preset]').forEach(b=>b.classList.toggle('active',b.dataset.preset===key));stale();calculate();
}
document.querySelectorAll('[data-preset]').forEach(b=>b.onclick=()=>preset(b.dataset.preset));
$('reset').onclick=()=>{model=structuredClone(original);$('tasktable').innerHTML='';$('runs').value=5000;$('seed').value=430912;preset('base');};
for(const id of ['delay','finish','electric','deadline','policy','runs','seed'])$(id).addEventListener('input',stale);
fetch('/api/project').then(r=>{if(!r.ok)throw Error('Не удалось загрузить модель');return r.json()}).then(m=>{
 for(const t of m.tasks){t.optimistic??=t.duration;t.pessimistic??=t.duration;t.predecessors??=[];t.resource??=null;}
 model=m;original=structuredClone(m);initializeControls();
 $('projectname').textContent=m.name||'Своя модель';
 $('scopenote').textContent=m.scope_note||'Проверьте ограничения рабочих зон и технологические зависимости своей модели.';
 $('costnote').textContent=`Все данные учебные. Накладные: ${money(m.overhead_per_day??0)} за день. Оплата работы и резерв дополнительных бригад — по ставкам модели. Материалы и штрафы не включены.`;
 calculate();
}).catch(e=>{$('error').hidden=false;$('error').textContent=e.message;});
