// Timed sounds -> movements of the mouth. The same rules and numbers as scripts/perform_core.py, worked out for one moment instead of a whole recording.
import {GOALS,LETTERS as L,ENGLISH,VOWELS} from './goals.js';
export const LETTERS=L;
const KEYS=Object.keys(GOALS),clamp=(v,a=0,b=1)=>v<a?a:v>b?b:v,sm=x=>{x=clamp(x);return x*x*(3-2*x);};
/** Letters with times in ms -> adds [start, end, sound] in seconds to cues. Spelling is read letter by letter, or with the English rules. */
export function letters(chars,start,dur,t0,cues,text,language){
 const put=(s,e,p)=>{if(!(e>s))return;e=s+Math.min(e-s,VOWELS.includes(p)?.30:.14);const v=cues[cues.length-1];if(v&&v[2]===p&&s-v[1]<.05)v[1]=Math.max(v[1],e);else cues.push([s,e,p]);};
 for(let i=0;i<chars.length;){
  let n=1,snd;const s=t0+start[i]/1000;
  if(language==='en'){
   const rest=chars.slice(i,i+4).join('').toLowerCase();for(const k of [4,3,2,1])if(rest.length>=k&&ENGLISH[rest.slice(0,k)]!==undefined){n=k;snd=ENGLISH[rest.slice(0,k)];break;}
   const before=chars.slice(Math.max(0,i-2),i).join('');if(chars[i].toLowerCase()==='e'&&i+1<chars.length&&!/\p{L}/u.test(chars[i+1])&&/^\p{L}{2}$/u.test(before))snd='';}      // silent e
  snd??=L[chars[i].toLowerCase()]||'';
  for(let k=0;k<n;k++)text?.push([t0+start[i+k]/1000,chars[i+k]]);
  const e=Math.max(t0+(start[i+n-1]+dur[i+n-1])/1000,s);for(let q=0;q<snd.length;q++)put(s+(e-s)*q/snd.length,s+(e-s)*(q+1)/snd.length,snd[q]);
  i+=n;
 }
}
/** Rest and short pauses are filled in between the sounds. */
export function track(cues){
 const Q=[];if(!cues.length)return Q;Q.push([-1e9,cues[0][0]-.13,'_']);
 cues.forEach((a,i)=>{const b=cues[i+1],g=b?b[0]-a[1]:99;Q.push(a);if(g>.10)Q.push([a[1]+.05,b?Math.max(a[1]+.06,b[0]-.09):1e9,g<.7?'~':'_']);});
 return Q;
}
const TAPS=[-1.6,-.8,0,.8,1.6],TW=TAPS.map(x=>Math.exp(-.5*x*x)),TS=TW.reduce((a,b)=>a+b);
function value(Q,k,t){
 const [goals,r0,r1]=GOALS[k];let num=0,den=1e-6;
 for(const [s,e,p] of Q){if(s-t>.45||t-e>.45)continue;const g=goals[p]||(p==='~'&&goals._)||[0,.10],d=Math.max((s-t)/r0,(t-e)/r1,0),w=g[1]*Math.exp(-d*Math.sqrt(d));num+=w*g[0];den+=w;}
 return num/den;
}
const soft=(Q,k,t)=>{const h=GOALS[k][3]/1000;let v=0;for(let i=0;i<5;i++)v+=TW[i]*value(Q,k,t+TAPS[i]*h);return v/TS;};
function sealed(cues,t){                                   // M, B, P: lips meet as the voice is cut off, press for a moment and let go
 let v=0;for(let k=0;k<cues.length;k++){const [s,e,p]=cues[k];if(p!=='M'||s-t>.3||t-e>.3)continue;const first=k===0||s-cues[k-1][1]>.10;v=Math.max(v,sm(Math.min((t-s+(first?.17:.047))/(first?.060:.066),(e+.018-t)/.036)));}
 return v;
}
/** Everything the mouth does at time t. loud: loudness 0 … 1.15 around t. */
export function mouth(cues,Q,t,loud){
 const g={seal:0};for(const k of KEYS)g[k]=Q.length?soft(Q,k,k==='jaw'?t+.008:k==='pucker'||k==='funnel'?t+.012:t):0;
 if(g.jaw>.09)g.jaw=.09+(g.jaw-.09)*clamp(.86+.17*loud,.86,1.04);      // louder = a little more open, never much
 if(Q.length)g.seal=sealed(cues,t);
 return g;
}
