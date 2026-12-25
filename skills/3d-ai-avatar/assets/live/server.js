// Local server for a live avatar page.   deno run --allow-net=127.0.0.1,api.elevenlabs.io --allow-read=. server.js      then open http://localhost:8790
//
// Two jobs that a web page cannot do safely by itself:
// 1. It keeps the ElevenLabs API key. The key lives only in the memory of this program: never written to a file, never logged, never sent back to the page.
//    The page gets a signed call address instead, which is valid for 15 minutes. Closing the program forgets the key.
// 2. It plays a practice agent at /practice that speaks the same language as an ElevenLabs agent, so the whole page can be built and timed without an account.
//    ?think=700 adds the milliseconds that a real agent would need.
import {robotVoice} from './robot-voice.js';
const arg=(n,d)=>Deno.args.find(a=>a.startsWith('--'+n+'='))?.slice(n.length+3)??d,PORT=+arg('port',8790),HERE=new URL('.',import.meta.url);
const TYPES={html:'text/html; charset=utf-8',js:'text/javascript; charset=utf-8',css:'text/css; charset=utf-8',json:'application/json; charset=utf-8',wav:'audio/wav',mp4:'video/mp4',webp:'image/webp',jpg:'image/jpeg',png:'image/png',svg:'image/svg+xml',bin:'application/octet-stream',glb:'model/gltf-binary'};
const LOCAL=new RegExp(`^(localhost|127\\.0\\.0\\.1):${PORT}$`),ORIGIN=new RegExp(`^http://(localhost|127\\.0\\.0\\.1):${PORT}$`);
const API=/^http:\/\/127\.0\.0\.1:\d+$/.test(arg('api',''))?arg('api'):'https://api.elevenlabs.io';      // --api=http://127.0.0.1:1234 is only for tests on this computer
const json=(o,status=200)=>new Response(JSON.stringify(o),{status,headers:{'content-type':TYPES.json,'cache-control':'no-store'}});
const b64=u=>{let s='';for(let i=0;i<u.length;i+=8192)s+=String.fromCharCode(...u.subarray(i,i+8192));return btoa(s);};

function practice(ws,think){
 const LINES=['Hello. My lips should move with every sound.','Maybe a bumblebee may move by the moon.','You stopped speaking, and I answered.'];
 const send=o=>{if(ws.readyState===1)ws.send(JSON.stringify(o));};
 let id=0,turn=0,voiced=0,silent=0,noise=.004,speaking=0,timer=0;
 const interrupt=()=>{if(speaking){send({type:'interruption',interruption_event:{event_id:speaking}});speaking=0;}};
 const answer=()=>{
  const text=LINES[turn++%LINES.length],v=robotVoice(text),e=++id,step=Math.round(v.rate*.24);speaking=e;let i=0;
  send({type:'agent_response',agent_response_event:{agent_response:text}});
  const next=()=>{                                        // pieces of 0.24 s, sent faster than they are heard, each with its own letter times
   if(speaking!==e)return;if(i>=v.pcm.length){speaking=0;return;}
   const a=i/v.rate*1000,p=v.pcm.subarray(i,i+step),b=a+p.length/v.rate*1000,ix=[...v.chars.keys()].filter(q=>v.starts[q]>=a&&v.starts[q]<b);
   send({type:'audio',audio_event:{audio_base_64:b64(new Uint8Array(p.buffer,p.byteOffset,p.byteLength)),event_id:e,alignment:{chars:ix.map(q=>v.chars[q]),char_start_times_ms:ix.map(q=>Math.round(v.starts[q]-a)),char_durations_ms:ix.map(q=>Math.round(v.lengths[q]))}}});
   i+=step;setTimeout(next,40);};
  next();};
 const ask=ms=>{clearTimeout(timer);timer=setTimeout(answer,ms);};
 ws.onmessage=ev=>{
  const m=JSON.parse(ev.data);
  if(m.type==='conversation_initiation_client_data')return send({type:'conversation_initiation_metadata',conversation_initiation_metadata_event:{conversation_id:'practice',agent_output_audio_format:'pcm_24000',user_input_audio_format:'pcm_16000'}});
  if(m.type==='user_message'){interrupt();send({type:'user_transcript',user_transcription_event:{user_transcript:m.text}});return ask(think);}
  if(!m.user_audio_chunk)return;
  const q=new Int16Array(Uint8Array.from(atob(m.user_audio_chunk),c=>c.charCodeAt(0)).buffer);let s=0;for(const x of q)s+=(x/32768)**2;s=Math.sqrt(s/q.length);const ms=q.length/16;
  noise+=(Math.min(s,.03)-noise)*(s<noise?.06:.0025);
  if(s>Math.max(.014,noise*3.4)){voiced+=ms;silent=0;if(voiced>160){clearTimeout(timer);interrupt();}}
  else{silent+=ms;if(silent>=480){if(voiced>160)ask(think);voiced=0;}}      // half a second of silence hands the turn over
 };
 ws.onclose=()=>{speaking=0;clearTimeout(timer);};
}

let link=null;                                             // {agent, key}
async function callAddress({agent,key}){
 if(!key)return {url:'wss://api.elevenlabs.io/v1/convai/conversation?agent_id='+encodeURIComponent(agent)};      // a public agent needs no key
 let r;try{r=await fetch(API+'/v1/convai/conversation/get-signed-url?agent_id='+encodeURIComponent(agent),{headers:{'xi-api-key':key},signal:AbortSignal.timeout(10000)});}catch{return {error:'No connection to ElevenLabs. Check the internet and try again.'};}
 if(!r.ok){await r.body?.cancel();
  if(r.status===401||r.status===403)return {error:'ElevenLabs refused the API key. Is it right, and may it use agents?',field:'key'};
  if([400,404,422].includes(r.status))return {error:'There is no agent with this ID on your ElevenLabs account.',field:'agent'};
  return {error:'ElevenLabs answered with error '+r.status+'. Try again in a moment.'};}
 const u=(await r.json()).signed_url;
 try{const x=new URL(u);if(x.protocol==='wss:'&&/(^|\.)elevenlabs\.io$/.test(x.hostname))return {url:u};}catch{/* below */}
 return {error:'ElevenLabs sent an unknown call address.'};
}
async function connection(q){                              // only this page may use it
 if(q.method==='GET')return json({agent:link?.agent||'',key:!!link?.key});
 if(!ORIGIN.test(q.headers.get('origin')||'')||!(q.headers.get('content-type')||'').startsWith('application/json'))return json({error:'Forbidden.'},403);
 if(q.method==='DELETE'){link=null;return json({});}
 if(q.method!=='POST')return json({error:'Forbidden.'},405);
 let m;try{m=JSON.parse((await q.text()).slice(0,2000));}catch{return json({error:'Bad request.'},400);}
 if(m.call){if(!link)return json({error:'Connect ElevenLabs first.'},409);const v=await callAddress(link);return json(v,v.url?200:502);}
 const agent=String(m.agent||'').trim(),key=String(m.key||'').trim();
 if(!/^(agent_)?[A-Za-z0-9_-]{16,120}$/.test(agent))return json({error:'An agent ID usually begins with "agent_". You find it on the agent\'s page in ElevenLabs.',field:'agent'},400);
 if(key&&!/^[\x21-\x7e]{16,200}$/.test(key))return json({error:'The API key contains a space or an unknown character. Copy it again.',field:'key'},400);
 const v=await callAddress({agent,key});if(v.error)return json(v,502);
 link={agent,key};return json({agent,key:!!key});
}

Deno.serve({port:PORT,hostname:'127.0.0.1',onListen:()=>console.log('http://localhost:'+PORT)},async q=>{
 const u=new URL(q.url);
 if(!LOCAL.test(q.headers.get('host')||''))return new Response('',{status:421});      // other names that point at this computer are refused
 if(u.pathname==='/connection')return connection(q);
 if(u.pathname==='/practice'&&q.headers.get('upgrade')==='websocket'){
  const o=q.headers.get('origin');if(o&&!ORIGIN.test(o))return new Response('',{status:403});
  const {socket,response}=Deno.upgradeWebSocket(q);practice(socket,Math.min(5000,Math.max(0,+u.searchParams.get('think')||0)));return response;}
 let p;try{p=decodeURIComponent(u.pathname);}catch{return new Response('',{status:400});}
 if(p.endsWith('/'))p+='index.html';if(p.includes('..')||p.includes('\\')||p==='/server.js')return new Response('',{status:400});
 try{return new Response(await Deno.readFile(new URL('.'+p,HERE)),{headers:{'content-type':TYPES[p.split('.').pop()]||'application/octet-stream','cache-control':'no-cache'}});}catch{return new Response('Not found',{status:404});}
});
