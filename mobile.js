'use strict';
const $=id=>document.getElementById(id), O=SmartOps;
let catalog=[], release=null, selected=null, after=0, started=false, sessionSaved=false;
const node=(tag,value,parent)=>{const e=document.createElement(tag);e.textContent=value;parent.appendChild(e);return e};
function show(id,value=true){$(id).hidden=!value}
function tv(){return {brand:$('brand').value.trim(),model:$('model').value.trim(),platform:$('platform').value,firmware:$('firmware').value.trim()||selected?.firmware||'',firmwareStatus:$('firmwareStatus').value}}
function resetInstall(){started=false;sessionSaved=false;$('auth').checked=false;$('installed').checked=false;$('opened').checked=false;$('route').replaceChildren();$('saved').textContent='';show('accept',false);show('pending',false);$('finish').disabled=false;$('savepending').disabled=false}
function refresh(){const d=tv();show('androidcheck',d.platform==='android');$('diagnosis').textContent=O.diagnose(d,catalog);$('installbtn').disabled=!$('auth').checked||d.platform==='unknown'||sessionSaved||O.blocked(d,catalog)||d.platform==='android'&&d.firmwareStatus!=='certified';}
function select(d){selected=d;resetInstall();$('brand').value=d.brand||'';$('model').value=d.model||'';$('platform').value=d.platform||'unknown';$('firmware').value=d.firmware||'';$('firmwareStatus').value='unknown';$('selected').textContent=d.label+(d.ip?' • '+d.ip:'');$('identity').open=d.platform==='unknown'||!d.model;show('install');refresh();$('install').scrollIntoView({behavior:'smooth'});}
function clearScan(){selected=null;resetInstall();show('install',false);$('devices').replaceChildren();$('others').replaceChildren();show('otherdevices',false);}
function display(raw){
 const scan=O.parseScan(raw,after);clearScan();
 $('scanstatus').textContent=scan.devices.length+' equipamento(s) localizado(s). '+scan.devices.filter(x=>x.candidate).length+' candidato(s) a TV ou box. Se não aparecer, selecione manualmente.';
 for(const d of scan.devices.sort((a,b)=>Number(b.candidate)-Number(a.candidate))){
 const holder=d.candidate?$('devices'):$('others');if(!d.candidate)show('otherdevices');
 const card=node('div','',holder);card.className='device';node('h3',d.label,card);node('small',d.ip,card);node('p',O.diagnose(d,catalog),card);
 const b=node('button','Selecionar',card);b.onclick=()=>select(d);
 const more=node('details','',card);node('summary','Detalhes técnicos',more);node('p',d.evidence.join('; '),more);
 }
}
function load(raw){try{if(raw.length>2*1024*1024)throw Error('Arquivo excede 2 MB.');display(raw)}catch(e){clearScan();$('scanstatus').textContent=e.message}}
$('search').onclick=()=>{if(!release||release.version!==O.VERSION){$('scanstatus').textContent='Confira a versão em Configuração antes de buscar.';return}if(!confirm('Possui autorização para diagnosticar a rede atual?'))return;clearScan();after=Date.now();$('scanstatus').textContent='Busca ampliada iniciada. Pode demorar mais. Ao terminar, volte e cole ou importe o JSON.';location.href='shortcuts://run-shortcut?name=SmartInstaller%20Scan';};
$('paste').onclick=async()=>{try{load(await navigator.clipboard.readText())}catch(e){const value=prompt('Cole aqui o conteúdo do arquivo JSON do scanner.');if(value)load(value)}};
$('file').onchange=async()=>{const f=$('file').files[0];if(!f)return;try{if(f.size>2*1024*1024)throw Error('Arquivo excede 2 MB.');load(await f.text())}catch(e){$('scanstatus').textContent=e.message}finally{$('file').value=''}};
$('manual').onclick=()=>select({label:'TV selecionada presencialmente',platform:'unknown'});
for(const id of ['brand','model','platform','firmware','firmwareStatus'])$(id).onchange=()=>{resetInstall();refresh()};
$('auth').onchange=()=>{if(!$('auth').checked){started=false;show('accept',false);$('route').replaceChildren();$('installed').checked=false;$('opened').checked=false}refresh()};
$('installbtn').onclick=()=>{if(!$('auth').checked||tv().platform==='unknown'||sessionSaved||O.blocked(tv(),catalog)||tv().platform==='android'&&tv().firmwareStatus!=='certified')return;started=true;$('route').replaceChildren();node('p',O.diagnose(tv(),catalog),$('route'));node('p',O.routes[tv().platform],$('route'));
 if(tv().platform==='android'){const a=node('a','Módulo Android para computador',$('route'));a.href='https://github.com/mayconcarvalho420/SmartInstaller/blob/bdea17fe734b21aa172920f12e100798d13ba33f/android_tools.py';a.target='_blank';a.rel='noopener';node('p','No computador com ADB autorizado, execute: python android_tools.py wizard. Escolha a TV e confirme a certificação.',$('route'))}
 const b=node('button','Instalação realizada / conferir abertura',$('route'));b.onclick=()=>{if(started&&$('auth').checked){show('accept');$('accept').scrollIntoView({behavior:'smooth'})}};
 node('small','Esta etapa orienta a instalação. O navegador não instala o aplicativo remotamente.',$('route'));
};
$('pendingbtn').onclick=()=>{show('pending');$('pending').scrollIntoView({behavior:'smooth'})};
function save(status){
 if(sessionSaved)return;
 if(!$('auth').checked){$('saved').textContent='Confirme autorização e TV correta.';return}
 if(status==='installed'&&!O.accept({authorized:$('auth').checked,started,installed:$('installed').checked,opened:$('opened').checked,platform:tv().platform})){$('saved').textContent='Conclua a instalação e confirme a abertura.';return}
 try{const tech=O.internal($('tech').value,30),os=O.internal($('os').value,40);if(!tech){$('settings').open=true;throw Error('Informe seu identificador interno de técnico.')}
 const d=tv(), j=O.normalizeJob({id:crypto.randomUUID?crypto.randomUUID():Date.now()+'-'+Math.random().toString(36).slice(2),date:new Date().toISOString(),tech,os,brand:d.brand,model:d.model,platform:d.platform,status,reason:status==='pending'?$('reason').value:'',version:O.VERSION});
 O.saveJobs(localStorage,O.mergeJobs(O.readJobs(localStorage),[j]));sessionSaved=true;$('finish').disabled=true;$('savepending').disabled=true;refresh();$('saved').textContent=status==='installed'?'Instalação concluída e registrada. Login e liberação são manuais.':'Pendência registrada.';$('os').value='';
 }catch(e){$('saved').textContent=e.message}}
$('finish').onclick=()=>save('installed');$('savepending').onclick=()=>save('pending');
try{$('tech').value=localStorage.getItem(O.PREF)||''}catch(e){}
$('saveprefs').onclick=()=>{try{localStorage.setItem(O.PREF,O.internal($('tech').value,30));$('saved').textContent='Identificação salva neste aparelho.'}catch(e){$('saved').textContent=e.message}};
async function init(){
 try{const r=await fetch('release.json',{cache:'no-store'});if(!r.ok)throw Error();const x=await r.json();if(!O.validRelease(x))throw Error();release=x;$('versionstatus').textContent=x.version===O.VERSION?'Versão de piloto atual: '+x.version+'; o JSON deve ser desta versão.':'Atualize a página antes de continuar. Versão disponível: '+x.version;}
 catch(e){$('versionstatus').textContent='Não foi possível consultar a versão central. Busca indisponível até reconectar.'}
 try{const r=await fetch('compatibility.json',{cache:'no-store'});if(r.ok){const x=await r.json();if(x.schema==='smartinstaller.catalog.v1'&&Array.isArray(x.cases))catalog=x.cases; if(selected)refresh();}}catch(e){}
}
$('copyupdate').onclick=async()=>{if(!release){$('versionstatus').textContent='Versão central indisponível.';return}const cmd='curl -fL https://raw.githubusercontent.com/mayconcarvalho420/SmartInstaller/'+release.scanner_commit+'/scanner.py -o scanner.py';try{await navigator.clipboard.writeText(cmd);$('versionstatus').textContent='Comando copiado. Execute no a-Shell e confirme --version.'}catch(e){prompt('Copie o comando:',cmd)}};
init();