// A call with an ElevenLabs agent over WebSocket. Events: ready, listening, nomic, queue, admitted, you, youdone, said, answer, correction, speaking, latency, interrupted, end
// Every answer is measured: from the last sound you made to the first sound that leaves the speakers.
import {letters} from './mouth.js';
const b64=b=>{let s='';for(const x of new Uint8Array(b))s+=String.fromCharCode(x);return btoa(s);};
/** Letters that fell into the same 80 ms step share it, otherwise most of them have no length and closings of the lips get lost. */
export function share(s,d){
 const S=[...s],D=[...d];
 for(let i=0;i<s.length;){let j=i;while(j+1<s.length&&s[j+1]===s[i])j++;const n=j-i+1,k=d[j];
  if(n>1&&k>0)for(let q=0;q<n;q++){S[i+q]=s[i]+k*q/n;D[i+q]=k/n;}else if(!k)for(let q=0;q<n;q++){S[i+q]=s[i]-40*(n-q);D[i+q]=40;}
  i=j+1;}
 return [S,D];
}
export class Conversation extends EventTarget{
 constructor(voice,language='phonetic'){super();this.h=voice;this.language=language;this.on=false;this.times=[];this.reset();}
 reset(){this.yours=0;this.noise=.004;this.talking=false;this.waiting=0;this.barrier=-1;this.buffer=[];this.rate=0;this.ducked=false;this.queued=false;this.later=[];this.last=null;this.reply=null;this.soundClock=this.letterClock=0;}
 say(n,d){this.dispatchEvent(new CustomEvent(n,{detail:d}));}
 async start(url,mic=true){
  this.end();this.reset();const k=this.k={},c=this.h.ctx;await c.resume();
  const ws=this.ws=new WebSocket(url);this.on=true;        // the line opens while the microphone question is still on screen
  ws.onmessage=e=>{if(this.k===k)this.message(JSON.parse(e.data));};
  ws.onopen=()=>ws.send(JSON.stringify({type:'conversation_initiation_client_data'}));
  ws.onclose=e=>{if(this.k===k){const was=this.rate;this.end();this.say('end',/limit|quota|credit/i.test(e.reason)?'ElevenLabs allows no more calls right now. Check the agent\'s call limit and your credits.':was?'':'The agent did not answer. Check its ID and whether it is public.');}};
  k.timer=setTimeout(()=>{if(this.k===k&&!this.rate){this.end();this.say('end','The agent did not answer within 12 seconds.');}},12000);
  if(!mic)return;let m;
  try{m=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1},video:false});}catch{if(this.k===k)this.say('nomic');return;}
  if(this.k!==k){m.getTracks().forEach(t=>t.stop());return;}
  k.m=m;await c.audioWorklet.addModule(new URL('./mic-worklet.js',import.meta.url));if(this.k!==k)return;
  const s=c.createMediaStreamSource(m),n=k.n=new AudioWorkletNode(c,'mic',{numberOfOutputs:0});s.connect(n);n.port.onmessage=e=>{if(this.k===k)this.hear(...e.data);};this.say('listening');
 }
 hear(buf,v){                                              // 20 ms of your voice
  if(this.queued){this.buffer.length=0;return;}
  const t=performance.now(),open=this.ws.readyState===1&&this.rate,p=JSON.stringify({user_audio_chunk:b64(buf)});
  if(open){for(const q of this.buffer)this.ws.send(q);this.buffer.length=0;this.ws.send(p);}else if(this.buffer.length<100)this.buffer.push(p);
  this.level=v;this.noise+=(Math.min(v,.03)-this.noise)*(v<this.noise?.06:.0025);const voiced=v>Math.max(.012,this.noise*3.2);
  if(voiced){this.run=(this.run||0)+1;if(this.run>=3){if(!this.talking){this.talking=true;this.say('you');}this.yours=t;this.waiting=0;}}else this.run=0;
  if(this.talking&&!voiced&&t-this.yours>260){this.talking=false;if(!this.h.speaking)this.waiting=this.yours;this.say('youdone');}
  const over=this.talking&&this.h.speaking;if(over!==this.ducked){this.ducked=over;this.h.duck(over);}      // the avatar lowers its voice the moment you begin
 }
 write(s){
  if(!this.on||this.ws.readyState!==1)return false;
  if(this.queued){this.later.push(s);this.say('said',{s,typed:true});return true;}
  if(this.h.speaking)this.h.stop();this.last={s,t:performance.now()};this.ws.send(JSON.stringify({type:'user_message',text:s}));this.waiting=performance.now();this.say('said',{s,typed:true});return true;
 }
 message(m){
  const h=this.h;
  switch(m.type){
   case 'ping':this.ws.send(JSON.stringify({type:'pong',event_id:m.ping_event.event_id}));break;
   case 'conversation_initiation_metadata':{
    const d=m.conversation_initiation_metadata_event,r=/^pcm_(\d+)$/.exec(d.agent_output_audio_format||'');
    if(!r||(d.user_input_audio_format||'pcm_16000')!=='pcm_16000'){this.end();this.say('end','Set the agent\'s input to PCM 16 kHz and its output to PCM.');return;}
    this.rate=+r[1];clearTimeout(this.k.timer);this.say('ready');break;}
   case 'queue_status':{                                   // an agent takes a limited number of calls; the others wait and get music, which this page does not play
    const s=m.queue_status_event?.status;
    if(s==='waiting'){this.queued=true;if(this.last&&performance.now()-this.last.t<3000)this.later.push(this.last.s);this.last=null;this.waiting=0;this.talking=false;this.say('queue');}
    else if(s==='admitted'){this.queued=false;this.say('admitted');for(const x of this.later.splice(0)){this.ws.send(JSON.stringify({type:'user_message',text:x}));this.waiting=performance.now();}}
    else if(s==='timed_out'){this.end();this.say('end','The line stayed busy. Try again in a moment.');}
    break;}
   case 'user_transcript':{const s=m.user_transcription_event?.user_transcript||'',bare=q=>q.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,'');if(this.last&&bare(this.last.s)===bare(s)&&performance.now()-this.last.t<8000){this.last=null;break;}this.say('said',{s,typed:false});break;}      // the agent repeats what you typed: already shown
   case 'agent_response':this.say('answer',m.agent_response_event?.agent_response||'');break;
   case 'agent_response_correction':this.say('correction',m.agent_response_correction_event);break;      // what was really said before you cut in
   case 'interruption':this.barrier=m.interruption_event.event_id;h.stop();this.ducked=false;this.say('interrupted');break;
   case 'audio':this.sound(m.audio_event);break;
  }
 }
 sound(a){
  const h=this.h;if(!this.rate||this.queued||a.event_id<=this.barrier)return;
  const u=Uint8Array.from(atob(a.audio_base_64),c=>c.charCodeAt(0)),f=Float32Array.from(new Int16Array(u.buffer,0,u.length>>1),x=>x/32768);
  const first=!h.speaking&&(!h.until||h.until<h.ctx.currentTime),at=h.add(f,this.rate,first?h.ctx.currentTime+.045:0);      // 45 ms head start: lips move before the first sound
  if(a.event_id!==this.reply){this.reply=a.event_id;this.soundClock=this.letterClock=0;}      // a new answer: both clocks start again
  const begun=this.soundClock;this.soundClock+=f.length/this.rate;
  if(first){h.text.length=0;h.first=at;
   if(this.waiting){const s=(performance.now()+(at-h.ctx.currentTime+h.lag)*1000-this.waiting)/1000;this.waiting=0;this.times.push(s);this.say('latency',s);}
   this.say('speaking');}
  const l=a.alignment||a.normalized_alignment,s=l?.char_start_times_ms;
  if(l?.chars?.length&&s?.length===l.chars.length){
   const d=l.char_durations_ms||s.map((x,i,A)=>(A[i+1]??x+80)-x);
   // The v4 voices time letters in steps of 80 ms and cut them into other pieces than the sound. Their letters run on a clock of their own from the start of the
   // answer; tied to the piece of sound they arrive with, the lips are up to 0.2 s late. With other voices the times begin at the piece they came with.
   const own=s.every(x=>x%40===0)&&d.every(x=>x%40===0);if(!own)this.letterClock=begun;
   letters(l.chars,...(own?share(s,d):[s,d]),at-begun+this.letterClock,h.cues,h.text,this.language);this.letterClock+=(s.at(-1)+d.at(-1))/1000;
  }
  h.version++;
 }
 end(){const k=this.k;this.k=null;this.on=false;this.queued=false;this.later=[];this.waiting=0;this.talking=false;this.level=0;if(!k)return;clearTimeout(k.timer);k.n?.disconnect();k.m?.getTracks().forEach(t=>t.stop());if(this.ws?.readyState<2)this.ws.close();this.h.stop();}
}
