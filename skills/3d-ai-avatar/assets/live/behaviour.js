// What a living person does without thinking: breathes, blinks, sways, looks at you, nods on stressed words, answers with a smile.
// The result has the same names as perform() in scripts/perform_core.py: angles in degrees, everything else 0 … 1.
import {track,mouth} from './mouth.js';
import {Gaze} from './gaze.js';
const {sin,cos,PI,max,min,exp,random}=Math,clamp=(v,a=0,b=1)=>v<a?a:v>b?b:v,sm=x=>{x=clamp(x);return x*x*(3-2*x);};
class Soft{constructor(s){this.v=this.x=0;this.s=s;}step(goal,dt){const k=1-exp(-dt/(this.s*.5));this.x+=(goal-this.x)*k;this.v+=(this.x-this.v)*k;return this.v;}}      // soft start and soft end
export class Behaviour{
 constructor(voice){
  this.h=voice;this.t=random()*40;this.gaze=new Gaze();this.p={greet:new Soft(.45),joy:new Soft(.9),listen:new Soft(.4),think:new Soft(.3),talk:new Soft(.25),loud:new Soft(.12),slow:new Soft(.22),hx:new Soft(.34),hy:new Soft(.34)};
  this.state='idle';this.next=1.4;this.b=null;this.nods=[];this.nodAt=0;this.smileUntil=0;this.greetUntil=0;this.version=-1;this.Q=[];}
 nod(size,wait=0){this.nods.push([this.t+wait,size]);}
 blink(k=1,c=.085,h=.03,o=.18){if(!this.b)this.b=[this.t,k,c,h,o];}
 greet(s=2.4){this.greetUntil=this.t+s;}
 finished(){this.smileUntil=this.t+2.3;}                    // the avatar has said its last word: a mild smile. Above 0.45 a smile soon looks inhuman
 step(dt,state){                                            // state: idle, listen (its turn to hear), you (you are speaking), think, talk
  const t=this.t+=dt,h=this.h,p=this.p,now=h.now(),talks=h.speaking,wave=(f,q)=>sin(2*PI*f*t+q);
  if(state!==this.state){if(state==='you'){this.blink(.97);this.smileUntil=0;}if(state==='think'&&random()<.6)this.nod(1.3,.05);if(state==='talk'&&this.state==='think')this.blink(1,.07,.02,.16);this.state=state;}
  const loud=p.loud.step(talks?h.loud(now):0,dt),beat=clamp((loud-p.slow.step(loud,dt))*2.6),talk=p.talk.step(talks?1:0,dt),listen=p.listen.step(state==='you'||state==='listen'?1:0,dt),think=p.think.step(state==='think'?1:0,dt),greet=p.greet.step(t<this.greetUntil?1:0,dt),joy=p.joy.step(t>this.smileUntil-1.3&&t<this.smileUntil?1:0,dt);
  if(this.version!==h.version||h.cues.length!==this.n){this.version=h.version;this.n=h.cues.length;this.Q=track(h.cues);}
  const c=mouth(h.cues,this.Q,now,loud),smile=clamp(.12+.24*greet+.20*joy+.05*listen+.03*think,0,.42);
  c.smile=smile*(1-.95*clamp(c.pucker/.45));c.cheeks=.72*smile;c.brows=.10*beat+.10*smile+.08*listen+.05*think+.06*greet;c.lip_play=(1-talk)*.05*max(0,wave(.19,.7)+.5*wave(.37,2.1));c.talk=talk;
  const [gx,gy]=this.gaze.step(t,state,greet>.3||joy>.3,()=>this.blink(.95)),hx=p.hx.step(this.gaze.head[0],dt),hy=p.hy.step(this.gaze.head[1],dt);c.gaze_x=gx;c.gaze_y=gy;
  if(t>this.next){this.next=t+(talks?1.7:2.2)+random()*2.9;this.blink(1,.075+random()*.025,.02+random()*.03,.15+random()*.07);}
  c.blink=0;if(this.b){const [b,k,a,g,o]=this.b,u=t-b;c.blink=k*sm(min(u/a,(a+g+o-u)/o));if(u>a+g+o)this.b=null;}
  if(t>this.nodAt&&(talks&&beat>.28||state==='you')){const y=state==='you';this.nodAt=t+(y?2.4+random()*2.6:.75+random()*.9);this.nod(1+random()*.8,.03);}      // on stressed words, and now and then while you speak
  let n=0;this.nods=this.nods.filter(([a,k])=>{const u=t-a-.2;n+=k*exp(-.5*(u/.13)**2)-.4*k*exp(-.5*((u-.32)/.16)**2);return u<1.2;});
  c.yaw=.8*wave(.11,.4)+.45*wave(.23,2)+.25*wave(.41,1)+hx;c.nod_down=.5*wave(.13,1.1)+.3*wave(.29,.2)-hy-1.2*greet+n+.5*talk*wave(.9,.3)*loud+.5*listen;c.roll=.6*wave(.09,2.2)+.3*wave(.21,.5)+1.2*smile-think+.5*listen;
  c.breath=.5-.5*cos(2*PI*t/3.9);return c;
 }
}
