import {Avatar} from './avatar.js';
import {Voice} from './audio.js';
import {Conversation} from './conversation.js';
const $=i=>document.getElementById(i),LANGUAGE='en';       // 'phonetic' for languages that are written as they sound: Estonian, Finnish, Italian, Spanish …
const voice=new Voice(),talk=new Conversation(voice,LANGUAGE),face=new Avatar($('face'),voice);
let linked=null,thinking=false,answer=null;
const line=(s,me)=>{const l=document.createElement('li');l.textContent=s;if(me)l.className='me';$('chat').append(l);while($('chat').children.length>40)$('chat').firstChild.remove();$('chat').scrollTop=1e6;return l;},note=s=>$('note').textContent=s||'';
function look(){                                            // the state decides how the avatar behaves while it waits, hears, thinks and talks
 const s=voice.speaking?'talk':!talk.on?'idle':talk.talking?'you':thinking?'think':'listen';if(face.state==='talk'&&s!=='talk')face.life.finished();face.state=s;requestAnimationFrame(look);}
const buttons=()=>{$('call').textContent=talk.on?'End call':'Start talking';$('link').textContent=linked?.agent?'ElevenLabs connected':'Connect ElevenLabs';};
async function start(mic=true){
 note(linked?'Calling…':'Practice agent: a robot voice, so you can test without an account');let url=location.origin.replace('http','ws')+'/practice';
 if(linked?.agent){const r=await(await fetch('/connection',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({call:true})})).json();if(r.error)return note(r.error);url=r.url;}
 const p=talk.start(url,mic);buttons();await p;}
$('call').onclick=()=>{if(talk.on){talk.end();note('');buttons();}else start();};
$('write').onsubmit=async e=>{e.preventDefault();const s=$('words').value.trim();if(!s)return;$('words').value='';if(!talk.on){await start(false);await new Promise(r=>{talk.addEventListener('ready',r,{once:true});talk.addEventListener('end',r,{once:true});});}talk.write(s);};
const on=(n,f)=>talk.addEventListener(n,e=>f(e.detail));
on('ready',()=>{face.life.greet();note('');buttons();});on('listening',()=>note('Listening. Just speak'));on('nomic',()=>note('No microphone. You can still write'));on('queue',()=>note('The line is busy. You are next'));on('admitted',()=>note(''));
on('youdone',()=>thinking=!voice.speaking);on('said',m=>{if(m.s)line(m.s,true);thinking=true;});on('speaking',()=>thinking=false);on('answer',s=>{thinking=false;answer=line(s);});on('correction',c=>{if(answer&&c?.corrected_agent_response)answer.textContent=c.corrected_agent_response;});on('latency',s=>console.info('answer after',s.toFixed(2),'s'));on('end',s=>{thinking=false;note(s||'The call has ended');buttons();});
$('link').onclick=()=>{$('agent').value=linked?.agent||'';$('key').value='';$('wrong').textContent='';$('forget').hidden=!linked?.agent;$('connect').showModal();};
$('save').onclick=async e=>{e.preventDefault();$('wrong').textContent='';const r=await(await fetch('/connection',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({agent:$('agent').value,key:$('key').value})})).json();$('key').value='';if(r.error){$('wrong').textContent=r.error;return;}linked=r;$('connect').close();buttons();note('Connected. Press Start talking');};
$('forget').onclick=async()=>{await fetch('/connection',{method:'DELETE',headers:{'content-type':'application/json'}});linked=null;buttons();};
try{await face.load();face.run();look();$('wait').remove();document.querySelector('main').hidden=false;const r=await fetch('/connection');if(r.ok){const j=await r.json();if(j.agent)linked=j;}buttons();}catch(e){$('wait').textContent=e.message;console.error(e);}
Object.assign(window,{face,voice,talk});
