// Where the avatar looks. Living eyes never rest on one point: they jump between the viewer's two eyes and mouth, tremble inside every stop,
// and now and then leave the viewer for a moment and come back, often with a blink. Degrees past the lens: x to the character's left, y up.
const {min,max,hypot,random,sin}=Math,u=(a,b)=>a+random()*(b-a),ease=x=>{x=min(1,max(0,x));return x*x*x*(10+x*(6*x-15));};
//          seconds between looks away, their length, how far to the side, share of looks at the viewer's mouth
const WAYS={idle:[4.5,9,.6,1.4,4,8,.12],listen:[7,13,.4,.8,3,5,.24],you:[8,15,.35,.7,3,5,.30],think:[.2,.45,.7,1.5,5,8,.05],talk:[3,6.5,.4,.9,3.5,6.5,.10]};
export class Gaze{
 constructor(){this.a=[0,0];this.b=[0,0];this.v=[0,0];this.t0=-9;this.k=.03;this.next=.4;this.leave=3;this.away=false;this.state='idle';this.eye=1;this.side=1;this.head=[0,0];}
 jump(t,x,y,hold){this.a=[...this.v];this.b=[x,y];this.t0=t;const d=hypot(x-this.a[0],y-this.a[1]);this.k=.021+.0022*d;this.next=t+hold;return d;}      // a jump lasts 21 ms + 2.2 ms per degree, as in people
 step(t,state,calm,blink){                                 // calm: smiling or greeting, so the eyes stay with the viewer
  const W=WAYS[state]||WAYS.idle;
  if(state!==this.state){this.state=state;this.leave=t+u(W[0],W[1]);if(this.away&&state!=='think'||state==='you'||state==='talk')this.next=min(this.next,t+.06);}
  if(t>this.next){let d;
   if(!this.away&&!calm&&t>this.leave){this.away=true;if(random()<.6)this.side=-this.side;d=this.jump(t,this.side*u(W[4],W[5]),state==='think'?(random()<.6?u(1.5,3.2):u(-3.5,-2)):u(-3,1.6),u(W[2],W[3]));this.leave=t+u(W[0],W[1])+(state==='think'?1:0);}
   else{this.away=false;if(random()<W[6])d=this.jump(t,u(-.5,.5),u(-2.9,-2.1),u(.35,.75));else{if(random()<.78)this.eye=-this.eye;d=this.jump(t,this.eye*u(1.35,2),u(.1,.9),u(.35,.75)+(random()<.3?u(.3,.9):0));}}
   if(d>4&&random()<.55)blink();}
  const w=ease((t-this.t0)/this.k);for(const i of [0,1])this.v[i]=this.a[i]+(this.b[i]-this.a[i])*w;
  const f=.32*(hypot(...this.b)>3.2?1:.35);this.head=[this.b[0]*f,this.b[1]*f*.65];      // the head follows a little, late and softly
  return [this.v[0]+.10*sin(t*4.1)+.07*sin(t*9.7+1),this.v[1]+.08*sin(t*3.3+2)+.05*sin(t*8.3)];
 }
}
