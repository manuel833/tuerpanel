#pragma once
// Einrichtungsseite, die das Handy im Einrichtungs-WLAN öffnet.
namespace esphome::captive_portal {
inline constexpr char PAGE[] = R"PAGE(<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Türpanel</title><style>
*{box-sizing:border-box}body{margin:0;background:#101928;color:#fff5e7;font:16px/1.4 system-ui,-apple-system,sans-serif}
main{max-width:440px;margin:auto;padding:20px 18px 32px}[hidden]{display:none!important}
header{display:flex;justify-content:space-between;align-items:center;color:#ffcd87;font-weight:700}
h1{font-size:26px;margin:22px 0 6px}h2{font-size:20px;margin:0 0 4px;overflow-wrap:anywhere}p{color:#b4c4d7;margin:0 0 18px}
button,input{font:inherit;color:inherit}button{cursor:pointer;border:0;background:none}
#lang,#back,#show{color:#ffcd87;padding:8px 0}
.net{display:flex;align-items:center;gap:12px;width:100%;background:#1d2d40;border-radius:14px;padding:15px 16px;margin-bottom:8px;text-align:left}
.net span{flex:1;overflow-wrap:anywhere}svg{flex:none;fill:none;stroke:#b4c4d7;stroke-width:2;stroke-linecap:round}
.bars{display:flex;align-items:flex-end;gap:2px;height:16px}.bars i{width:4px;background:#3a4b60;border-radius:1px}.bars i.on{background:#ffcd87}
.card{background:#1d2d40;border-radius:16px;padding:18px}label{display:block;color:#b4c4d7;font-size:14px;margin:14px 0 6px}
.f{display:flex;align-items:center;background:#101928;border:1px solid #3a4b60;border-radius:10px;padding-right:12px}.f:focus-within{border-color:#ffcd87}
input{flex:1;min-width:0;width:100%;background:none;border:0;outline:0;padding:13px 12px}
.go{width:100%;background:#ffcd87;color:#17202d;font-weight:700;border-radius:12px;padding:14px;margin-top:20px}.go:disabled{opacity:.5}
.alt{width:100%;color:#ffcd87;padding:14px;margin-top:4px}#err{color:#ff987e;margin:12px 0 0}
#done{text-align:center;padding-top:50px}#done svg{stroke:#7be7c4;stroke-width:3;background:#1d2d40;border-radius:50%;padding:18px;width:84px;height:84px}
</style></head><body><main>
<header><span>Türpanel</span><button id="lang" type="button"></button></header>
<section id="pick"><h1 data-t="title"></h1><p data-t="sub"></p><div id="list"></div><p id="none" data-t="none" hidden></p>
<button class="alt" id="other" type="button" data-t="other"></button></section>
<section id="form" hidden><button id="back" type="button" data-t="back"></button>
<form class="card" id="f"><h2 id="name"></h2>
<div id="own"><label for="ssid" data-t="ssid"></label><div class="f"><input id="ssid" maxlength="32" autocapitalize="off" autocorrect="off" spellcheck="false"></div></div>
<div id="pw"><label for="psk" data-t="psk"></label><div class="f"><input id="psk" type="password" maxlength="64" autocapitalize="off" autocorrect="off" spellcheck="false" autocomplete="off"><button id="show" type="button"></button></div></div>
<p id="err" role="alert" hidden></p><button class="go" id="go" data-t="go"></button></form></section>
<section id="done" hidden><svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg><h1 data-t="done"></h1><p id="msg"></p><p data-t="fail"></p>
<button class="alt" id="again" type="button" data-t="again"></button></section>
</main><script>
const T={de:{lang:'English',title:'WLAN einrichten',sub:'Wähle das WLAN, mit dem sich dein Türpanel verbinden soll.',none:'Suche nach Netzwerken …',other:'Anderes Netzwerk eingeben',back:'‹ Zurück',ssid:'Name des WLANs',psk:'Passwort',show:'Anzeigen',hide:'Verbergen',go:'Verbinden',done:'Gespeichert',msg:'Das Türpanel verbindet sich jetzt mit „{}“. Sobald die Verbindung steht, schließt sich dieses Einrichtungs-WLAN.',fail:'Bleibt das Einrichtungs-WLAN offen, stimmt vermutlich das Passwort nicht.',again:'Erneut versuchen',e1:'Bitte gib den Namen des WLANs ein.',e2:'Das Passwort braucht mindestens 8 Zeichen.',e3:'Das Türpanel antwortet nicht. Prüfe, ob dein Handy noch mit seinem WLAN verbunden ist.'},
en:{lang:'Deutsch',title:'Set up Wi-Fi',sub:'Choose the Wi-Fi network your Türpanel should join.',none:'Looking for networks …',other:'Enter another network',back:'‹ Back',ssid:'Wi-Fi name',psk:'Password',show:'Show',hide:'Hide',go:'Connect',done:'Saved',msg:'Türpanel is now connecting to “{}”. This setup network closes once it is connected.',fail:'If the setup network stays open, the password is probably wrong.',again:'Try again',e1:'Please enter the Wi-Fi name.',e2:'The password needs at least 8 characters.',e3:'Türpanel is not responding. Check that your phone is still connected to its network.'}};
const $=i=>document.getElementById(i),LOCK='<svg width="16" height="16" viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>';
let L=(navigator.language||'de').toLowerCase().startsWith('de')?'de':'en',fixed=false,cur=null,err='',sent='',tries=0;
const t=k=>T[L][k];
function draw(){document.documentElement.lang=L;$('lang').textContent=t('lang');document.querySelectorAll('[data-t]').forEach(e=>e.textContent=t(e.dataset.t));
$('show').textContent=t($('psk').type=='password'?'show':'hide');$('name').textContent=cur?cur.ssid:t('other');
$('err').hidden=!err;$('err').textContent=err?t(err):'';$('msg').textContent=t('msg').replace('{}',()=>sent)}
function view(v){for(const s of['pick','form','done'])$(s).hidden=s!=v;err='';draw();scrollTo(0,0)}
function open_(n){cur=n;$('own').hidden=!!n;$('pw').hidden=!!n&&!n.lock;$('ssid').value=$('psk').value='';$('psk').type='password';view('form');if(!$('pw').hidden||!n)$(n?'psk':'ssid').focus()}
function load(){fetch('/networks.json').then(r=>r.json()).then(d=>{if(!fixed){fixed=true;if(d.lang>=0)L=d.lang?'en':'de';draw()}
const a=d.aps.sort((x,y)=>y.rssi-x.rssi);$('none').hidden=a.length>0;$('list').textContent='';
for(const n of a){const b=document.createElement('button'),s=document.createElement('span'),q=n.rssi>-60?4:n.rssi>-70?3:n.rssi>-80?2:1;b.className='net';s.textContent=n.ssid;b.append(s);
b.insertAdjacentHTML('beforeend',(n.lock?LOCK:'')+'<div class="bars">'+[1,2,3,4].map(i=>`<i class="${i<=q?'on':''}" style="height:${i*4}px"></i>`).join('')+'</div>');b.onclick=()=>open_(n);$('list').append(b)}
if(!a.length||++tries<4)setTimeout(load,a.length?6000:2500)}).catch(()=>{$('none').hidden=false;setTimeout(load,4000)})}
$('lang').onclick=()=>{fixed=true;L=L=='de'?'en':'de';draw()};$('other').onclick=()=>open_(null);$('back').onclick=$('again').onclick=()=>view('pick');
$('show').onclick=()=>{$('psk').type=$('psk').type=='password'?'text':'password';draw()};
$('f').onsubmit=e=>{e.preventDefault();const ssid=cur?cur.ssid:$('ssid').value,psk=$('pw').hidden?'':$('psk').value,len=s=>new TextEncoder().encode(s).length;
err=!ssid||len(ssid)>32?'e1':(!$('pw').hidden&&(cur||psk)&&len(psk)<8)||len(psk)>64?'e2':'';draw();if(err)return;$('go').disabled=true;
fetch('/wifisave',{method:'POST',headers:{'X-Tuerpanel':'1','Content-Type':'application/x-www-form-urlencoded'},body:'ssid='+encodeURIComponent(ssid)+'&psk='+encodeURIComponent(psk)})
.then(r=>{if(!r.ok)throw 0;sent=ssid;$('psk').value='';view('done')}).catch(()=>{err='e3';draw()}).finally(()=>$('go').disabled=false)};
draw();load();
</script></body></html>)PAGE";
}
