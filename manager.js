'use strict';
const O=SmartOps,$=id=>document.getElementById(id);
let jobs=[];
function el(tag,value,p){const n=document.createElement(tag);n.textContent=value;p.appendChild(n);return n}
function tr(parent,values){const r=el('tr','',parent);for(const v of values)el('td',v,r)}
function render(){
 const chosen=$('tech').value,query=$('os').value.trim().toLowerCase();
 $('tech').replaceChildren();const all=el('option','Todos',$('tech'));all.value='';
 const names=[...new Set(jobs.map(x=>x.tech).filter(Boolean))].sort();for(const name of names){const o=el('option',name,$('tech'));o.value=name}
 $('tech').value=names.includes(chosen)?chosen:'';
 const filtered=jobs.filter(x=>(!$('tech').value||x.tech===$('tech').value)&&(!query||x.os.toLowerCase().includes(query)));
 const s=O.summary(filtered);for(const k of ['total','installed','pending'])$(k).textContent=s[k];
 $('rate').textContent=s.total?(100*s.installed/s.total).toFixed(1)+'% dos registros com instalação concluída. Não mede ativação ou reprodução.':'Nenhum atendimento neste filtro.';
 $('team').replaceChildren();for(const name of [...new Set(filtered.map(x=>x.tech))]){const t=O.summary(filtered.filter(x=>x.tech===name));tr($('team'),[name||'Sem técnico',t.installed,t.pending,t.total])}
 $('history').replaceChildren();for(const j of filtered)tr($('history'),[new Date(j.date).toLocaleString('pt-BR'),j.tech+' / '+(j.os||'—'),[j.brand,j.model,j.platform].filter(Boolean).join(' '),j.status==='installed'?'Instalado':'Pendente: '+j.reason]);
}
try{jobs=O.readJobs(localStorage);render()}catch(e){$('status').textContent='Histórico indisponível: '+e.message}
$('tech').onchange=render;$('os').oninput=render;
$('export').onclick=()=>{const blob=new Blob([JSON.stringify({schema:'smartinstaller.jobs.v1',records:jobs},null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='smartinstaller-atendimentos.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
$('import').onchange=async()=>{const f=$('import').files[0];if(!f)return;try{if(f.size>2*1024*1024)throw Error('Arquivo excede 2 MB.');const d=JSON.parse(await f.text());if(d.schema!=='smartinstaller.jobs.v1'||!Array.isArray(d.records)||d.records.length>5000)throw Error('Formato inválido.');const merged=O.mergeJobs(jobs,d.records);O.saveJobs(localStorage,merged);jobs=merged;render();$('status').textContent='Registros importados; duplicados ignorados.'}catch(e){$('status').textContent=e.message}finally{$('import').value=''}};
$('clear').onclick=()=>{if(!confirm('Apagar todos os registros deste navegador? Exporte antes se necessário.'))return;try{O.saveJobs(localStorage,[]);jobs=[];render()}catch(e){$('status').textContent=e.message}};
fetch('compatibility.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>{for(const c of d.cases){el('h3',c.brand+' — '+c.model,$('catalog'));el('p',c.note,$('catalog'))}}).catch(()=>$('catalog').textContent='Catálogo indisponível.');