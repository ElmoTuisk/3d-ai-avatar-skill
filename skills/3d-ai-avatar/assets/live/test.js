// Does the page speak by the same rules as the video?   deno run --allow-read test.js reference.json        reference.json comes from   python scripts/perform_core.py test
import {letters,track,mouth} from './mouth.js';
import {robotVoice} from './robot-voice.js';
import {sliders,arkit,lookAngles} from './channels.js';
import {share} from './conversation.js';
let bad=0;const say=(ok,s)=>{if(!ok)bad++;console.log((ok?'ok    ':'FAIL  ')+s);};
const file=Deno.args[0];
if(file){const r=JSON.parse(Deno.readTextFileSync(file)),v=[];letters(r.chars,r.start_ms,r.length_ms,r.at,v,null,r.language);
 say(v.length===r.sounds.length&&v.every((q,i)=>q[2]===r.sounds[i][2]&&Math.abs(q[0]-r.sounds[i][0])<.002&&Math.abs(q[1]-r.sounds[i][1])<.002),`${v.length} sounds, the same as in Python`);
 const Q=track(v);let worst=['',0],ws=0,wa=0;r.t.forEach((t,i)=>{const g=mouth(v,Q,t,r.loud[i]);for(const k in r.mouth){const d=Math.abs(g[k]-r.mouth[k][i]);if(d>worst[1])worst=[k,d];}
  const c={};for(const k in r.curves)c[k]=r.curves[k][i];const [ax,ay]=lookAngles(r.to,c.yaw,c.nod_down,c.roll),s=sliders(c,ax,ay,1.26),a=arkit(c,ax,ay,.8,r.gaps);for(const k in r.sliders)ws=Math.max(ws,Math.abs(s[k]-r.sliders[k][i]));for(const k in r.arkit)wa=Math.max(wa,Math.abs(a[k]-r.arkit[k][i]));});
 say(worst[1]<.03,`mouth: largest difference ${worst[1].toFixed(3)} (${worst[0]})`);say(ws<1e-6&&wa<1e-6,`sliders and ARKit shapes: largest difference ${Math.max(ws,wa).toExponential(1)}`);}
const b=robotVoice('Maybe a bumblebee may move by the moon.'),q=[];letters(b.chars,b.starts,b.lengths,0,q,null,'en');const Q=track(q),M=q.filter(x=>x[2]==='M');
say(M.every(([s,e])=>{let m=0;for(let t=s-.02;t<e+.02;t+=.004)m=Math.max(m,mouth(q,Q,t,.6).seal);return m>.98;}),`${M.length} times M, B, P: the lips meet every time`);
const [S,D]=share([0,0,80,80,80,240],[0,80,0,0,80,80]);say(S.every((x,i)=>!i||x>=S[i-1])&&D.every(x=>x>0),'letters in one 80 ms step share it');
Deno.exit(bad?1:0);
