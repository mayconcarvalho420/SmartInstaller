'use strict';
(function(root){
 const VERSION='0.14', KEY='smartinstaller.jobs.v1', PREF='smartinstaller.tech.v1';
 const platforms=['unknown','android','roku','webos','tizen','fire','saphi','other'];
 const routes={
 android:'Na TV, abra a Play Store e instale SKY+. No computador autorizado, o módulo ADB pode abrir a ficha ou instalar APK oficial validado. Não é executado pelo Safari.',
 roku:'Na Roku, abra a loja de streaming, pesquise SKY+ e adicione o app, se disponível.',
 webos:'Na LG, abra Apps / LG Content Store e instale SKY+, se disponível.',
 tizen:'Na Samsung, abra Apps e instale SKY+, se disponível.',
 fire:'Na Fire TV, pesquise SKY+ na Amazon Appstore e instale, se disponível.',
 saphi:'Consulte a loja oficial do modelo. Se não houver método suportado, registre pendência.',
 other:'Consulte a loja oficial do modelo. Não force APK em sistema proprietário.',
 unknown:'Confirme o sistema no menu Sobre da TV antes de instalar.'
 };
 function text(v,n=80){return typeof v==='string'?v.trim().slice(0,n):''}
 function privateIP(v){if(typeof v!=='string'||!/^\d{1,3}(\.\d{1,3}){3}$/.test(v))return false;let a=v.split('.').map(Number);return a.every(x=>x<=255)&&v===a.join('.')&&(a[0]===10||a[0]===172&&a[1]>=16&&a[1]<=31||a[0]===192&&a[1]===168);}
 function infer(d){
 const ids=d.identities.filter(x=>x&&typeof x==='object'),i=ids[0]||{},s=ids.map(x=>[x.brand,x.platform].join(' ')).join(' ').toLowerCase(),e=d.evidence.filter(x=>typeof x==='string').join(' ').toLowerCase(),h=d.hostnames.filter(x=>typeof x==='string').join(' ').toLowerCase();
 let platform='unknown',label='Equipamento não identificado';
 if(/roku/.test(s)){platform='roku';label='Roku — TV ou player'}
 else if(/webos|lg electronics/.test(s)){platform='webos';label='LG / webOS — confirmar modelo'}
 else if(/samsung|tizen/.test(s)){platform='tizen';label='Samsung — confirmar plataforma'}
 else if(/android tv|google tv/.test(s)){platform='android';label='Android TV — confirmar modelo'}
 else if(/philips/.test(s)){label='Philips — confirmar sistema'}
 else if(/roku|8060 aberto/.test(e+' '+h)){label='Possível Roku'}
 else if(/webos/.test(e)){label='Possível LG / webOS'}
 else if(/_androidtvremote2?\._tcp\.local/.test(e)){label='Provável Android TV / Box — confirme sistema e firmware'}
 else if(/android|googlecast|airplay|mediaremotetv|multimídia/.test(e+' '+h)){label='Possível receptor multimídia / Android'}
 else if(ids.length){label=text(i.brand)||'Dispositivo anunciado'}
 const normalized=x=>text(x).replace(/^não informado$/i,'');
 return {label,platform,brand:normalized(i.brand),model:normalized(i.model),firmware:normalized(i.version),candidate:label!=='Equipamento não identificado',ip:d.ip,evidence:d.evidence.filter(x=>typeof x==='string').slice(0,40)};
 }
 function parseScan(raw,after=0,now=Date.now()){
 const d=JSON.parse(raw);
 if(!d||d.schema!=='smartinstaller.scan.v1'||d.complete!==true||d.version!==VERSION||!Array.isArray(d.devices)||d.devices.length>254)throw Error('Use o JSON completo do scanner v'+VERSION+'.');
 const t=Date.parse(d.created_at);
 if(!Number.isFinite(t)||t<now-15*60*1000||t>now+60000||t<after-3000)throw Error('Relatório antigo ou data inválida. Faça nova busca.');
 if(d.devices.some(x=>!x||!privateIP(x.ip)||!Array.isArray(x.identities)||!Array.isArray(x.evidence)||!Array.isArray(x.hostnames)))throw Error('Formato de equipamento inválido.');
 return {...d,devices:d.devices.map(infer)};
 }
 function findCase(tv,cases){
 const m=text(tv.model).toUpperCase(),f=text(tv.firmware).toUpperCase();
 const hit=(cases||[]).find(c=>(m&&c.model&&c.model.toUpperCase()!=='NÃO CONFIRMADO'&&c.model.toUpperCase()===m)||(f&&c.firmware&&c.firmware.toUpperCase()===f));
 return hit||null;
 }
 function diagnose(tv,cases){if(tv.platform==='android'&&(tv.firmwareStatus==='inconsistent'||/\bNRD91N\b|test-keys|-eng\b|-userdebug\b/i.test(text(tv.firmware,180))))return 'Firmware antigo ou inconsistente: automação bloqueada neste piloto. Confirme versão, certificação e suporte oficial.';const hit=findCase(tv,cases);return hit?hit.note:routes[tv.platform]||routes.unknown;}
 function blocked(tv,cases){const hit=findCase(tv,cases);return !!(hit&&['blocked','no_supported_method'].includes(hit.status))||tv.platform==='android'&&(tv.firmwareStatus==='inconsistent'||/\bNRD91N\b|test-keys|-eng\b|-userdebug\b/i.test(text(tv.firmware,180)));}
 function accept(x){return !!(x.authorized&&x.started&&x.installed&&x.opened&&platforms.includes(x.platform)&&x.platform!=='unknown')}
 function internal(v,n){let s=text(v,n);if(!/^[A-Za-z0-9_-]*$/.test(s)||/^\d{11}$/.test(s))throw Error('Use referência interna sem CPF, espaços ou dados pessoais.');return s;}
 function normalizeJob(j){
 if(!j||typeof j!=='object'||!['installed','pending'].includes(j.status)||!platforms.includes(j.platform)||!Number.isFinite(Date.parse(j.date))||!text(j.id,80))throw Error('Registro inválido.');
 return {id:text(j.id,80),date:new Date(j.date).toISOString(),tech:internal(j.tech,30),os:internal(j.os,40),brand:text(j.brand,60),model:text(j.model,80),platform:j.platform,status:j.status,reason:j.status==='pending'?text(j.reason,120):'',version:text(j.version,12)};
 }
 function readJobs(storage){let d=JSON.parse(storage.getItem(KEY)||'[]');if(!Array.isArray(d))throw Error('Histórico inválido.');return d.map(normalizeJob)}
 function saveJobs(storage,items){storage.setItem(KEY,JSON.stringify(items.map(normalizeJob)))}
 function mergeJobs(old,incoming){const m=new Map(old.map(x=>[x.id,x]));for(const x of incoming.map(normalizeJob)){if(!m.has(x.id))m.set(x.id,x)}return [...m.values()].sort((a,b)=>b.date.localeCompare(a.date))}
 function summary(jobs){return {total:jobs.length,installed:jobs.filter(x=>x.status==='installed').length,pending:jobs.filter(x=>x.status==='pending').length}}
 function validRelease(r){return r&&r.schema==='smartinstaller.release.v1'&&/^\d+\.\d+(\.\d+)?$/.test(r.version)&&/^[a-f0-9]{40}$/.test(r.scanner_commit)&&/^[a-f0-9]{40}$/.test(r.android_commit)}
 const api={VERSION,KEY,PREF,platforms,routes,parseScan,infer,diagnose,blocked,accept,internal,normalizeJob,readJobs,saveJobs,mergeJobs,summary,validRelease};
 if(typeof module!=='undefined')module.exports=api;else root.SmartOps=api;
})(typeof globalThis!=='undefined'?globalThis:this);