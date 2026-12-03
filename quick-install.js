'use strict';
function plan(platform,blocked){
 if(blocked)return {title:"Não forçar instalação",note:"Caso conhecido sem método suportado ou firmware inconsistente. Encaminhe para avaliação ou equipamento oficialmente compatível.",steps:["Não instale APK por fora da loja.","Registre a pendência."],allow:false};
 const routes={
 android:["Google Play / Android TV","A disponibilidade depende do modelo e da certificação.",["Abra Apps ou Google Play na TV.","Pesquise SKY+ e selecione Instalar.","Abra o aplicativo. Se não aparecer, veja a alternativa Downloader abaixo."]],
 tizen:["Samsung Apps","A SKY+ depende do modelo e da versão do sistema.",["Pressione Home no controle.","Abra Apps, pesquise SKY+ e instale se disponível.","Abra o aplicativo."]],
 webos:["LG Apps / Content Store","Confirme a versão do webOS e a disponibilidade na loja.",["Pressione Home.","Abra Apps ou LG Content Store e pesquise SKY+.","Instale e abra se estiver disponível."]],
 roku:["Loja Roku","A disponibilidade depende do modelo, da região e da loja.",["Pressione Home.","Abra a loja de streaming e pesquise SKY+.","Adicione o app e abra."]],
 fire:["Amazon Appstore","A disponibilidade depende da geração e do sistema do dispositivo.",["Abra a busca de Apps.","Pesquise SKY+ na Amazon Appstore.","Instale e abra se disponível."]],
 saphi:["Loja da TV Philips","Não há instalação de APK Android em SAPHI.",["Abra a loja de aplicativos do modelo.","Pesquise SKY+. Se não aparecer, consulte o fabricante ou registre a pendência."]],
 other:["Verificar loja nativa","A marca não determina o sistema. Não há método universal para APK em Smart TV.",["Verifique se existe uma loja de apps.","Procure SKY+. Se não existir, encaminhe para dispositivo externo compatível."]],
 unknown:["Identificar sistema","Ainda não é possível selecionar o instalador.",["Abra Configurações > Sobre / Informações da TV.","Confirme o sistema e volte para escolher a opção correta."]]
 };
 const r=routes[platform]||routes.unknown;
 return {title:r[0],note:r[1],steps:r[2],allow:platform!=="unknown"};
}
const $=id=>document.getElementById(id);
async function distribution(){
 try{const r=await fetch('downloads.json',{cache:'no-store'});if(!r.ok)throw Error();const m=await r.json();
 if(m.schema!=='smartinstaller.download.v1'||m.status!=='pending'||m.package!==null||m.downloader_code!==null)throw Error();
 $('package').textContent=m.note;
 }catch(e){$('package').textContent='Catálogo indisponível ou não reconhecido. Nenhum download liberado.'}
}
distribution();
if($('choose')){
 const O=SmartOps, labels={android:'Android / Google TV / Box',tizen:'Samsung Tizen',webos:'LG webOS',roku:'Roku TV',fire:'Fire TV',saphi:'Philips SAPHI',other:'Outro sistema',unknown:'Não sei'};
 let platform='',cases=[],catalogReady=false,outcome='',saved=false,route=null,revision=0;
 const show=(id,v=true)=>$(id).hidden=!v;
 const message=t=>$('message').textContent=t;
 const field=()=>({brand:$('brand').value,model:$('model').value.trim(),firmware:$('firmware').value.trim(),firmwareStatus:$('cert').value,platform});
 function validate(){$('start').disabled=!$('brand').value||!platform;}
 function selectPlatform(k){platform=k;for(const b of $('platforms').children)b.setAttribute('aria-pressed',String(b.dataset.platform===k));validate()}
 for(const [k,label] of Object.entries(labels)){const b=document.createElement('button');b.type='button';b.textContent=label;b.dataset.platform=k;b.setAttribute('aria-pressed','false');b.onclick=()=>selectPlatform(k);$('platforms').append(b)}
 $('brand').onchange=()=>{selectPlatform('');validate()};
 function blocked(d){return O.blocked(d,cases)}
 function updateButtons(){const auth=$('authorized').checked;$('success').disabled=!auth||!route?.allow||saved;$('pending').disabled=!auth||saved;}
 function renderRoute(){
 const d=field(),blockedCase=blocked(d);route=plan(platform,blockedCase);
 $('method').textContent=route.title;$('device').textContent=[d.brand,d.model,labels[platform]].filter(Boolean).join(' · ');
 $('note').textContent=route.note+(catalogReady?'':' Catálogo de campo ainda não confirmado; verifique o modelo e use apenas a loja oficial.');
 $('steps').replaceChildren();for(const t of route.steps){const li=document.createElement('li');li.textContent=t;$('steps').append(li)}
 $('links').replaceChildren();
 if(platform==='android'&&!blockedCase){const a=document.createElement('a');a.href='https://play.google.com/store/apps/details?id=br.com.skymais';a.textContent='Consultar SKY+ no Google Play (neste aparelho)';a.target='_blank';a.rel='noopener';a.className='button';$('links').append(a)}
 show('fallback',platform==='android'&&!blockedCase);updateButtons();
 }
 $('start').onclick=()=>{if($('start').disabled)return;revision++;saved=false;outcome='';$('cert').value='unknown';$('authorized').checked=false;show('choose',false);show('procedure');show('record',false);renderRoute();message('');window.scrollTo(0,0)};
 $('cert').onchange=()=>{renderRoute();if(blocked(field()))message('Firmware não certificado. Não prossiga com instalação externa.')};
 $('authorized').onchange=updateButtons;
 $('back').onclick=()=>{revision++;show('choose');show('procedure',false);show('record',false);$('authorized').checked=false;message('')};
 $('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('tvurl').textContent);message('Endereço copiado. Digite no Downloader da TV.')}catch(e){message('Copie manualmente o endereço exibido.')}};
 function record(status){if(saved||!$('authorized').checked||status==='installed'&&(!route?.allow||!confirm('Confirma que o SKY+ foi instalado na TV correta e abriu normalmente?')))return;outcome=status;show('reasonlabel',status==='pending');$('recordtitle').textContent=status==='installed'?'Instalação concluída':'Registrar pendência';show('procedure',false);show('record');$('record').scrollIntoView();message('')}
 $('success').onclick=()=>record('installed');$('pending').onclick=()=>record('pending');
 $('cancel').onclick=()=>{outcome='';show('record',false);show('procedure');renderRoute()};
 try{$('tech').value=localStorage.getItem(O.PREF)||''}catch(e){}
 $('save').onclick=()=>{if(saved||!outcome||!$('authorized').checked)return;try{
 const d=field();if(outcome==='installed'&&(!route?.allow||blocked(d)))throw Error('Procedimento bloqueado. Volte e registre pendência.');
 const tech=O.internal($('tech').value,30),os=O.internal($('os').value,40);if(!tech)throw Error('Informe o identificador interno do técnico.');
 const job=O.normalizeJob({id:globalThis.crypto?.randomUUID?.()||Date.now()+'-'+Math.random().toString(36).slice(2),date:new Date().toISOString(),tech,os,brand:d.brand,model:d.model,platform:d.platform,status:outcome,reason:outcome==='pending'?$('reason').value:'',version:'0.15'});
 O.saveJobs(localStorage,O.mergeJobs(O.readJobs(localStorage),[job]));saved=true;try{localStorage.setItem(O.PREF,tech)}catch(e){}
 $('os').value='';show('record',false);show('procedure',false);show('choose');message(outcome==='installed'?'Instalação registrada. Login, ativação e reprodução não foram validados.':'Pendência registrada.');outcome='';selectPlatform('');$('brand').value='';$('model').value='';$('firmware').value='';validate();
 }catch(e){message(e.message)}};
 fetch('compatibility.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(x=>{if(x.schema!=='smartinstaller.catalog.v1'||!Array.isArray(x.cases))throw Error();cases=x.cases;catalogReady=true;if(!$('procedure').hidden||!$('record').hidden)renderRoute()}).catch(()=>{});
}
