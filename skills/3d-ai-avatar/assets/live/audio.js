// The voice: plays what the avatar says without gaps, keeps the timed sounds for the mouth, and knows how loud the voice is at any moment.
export class Voice{
 constructor(){this.cues=[];this.text=[];this.env=[];this.until=0;this.src=new Set();this.version=0;}
 get ctx(){if(!this._c){this._c=new AudioContext({latencyHint:'interactive'});this.out=this._c.createGain();this.out.connect(this._c.destination);}return this._c;}
 /** The moment that is being heard right now: the speakers are later than the clock of the browser, and the lips must follow the speakers. */
 now(){const c=this._c;return c?c.currentTime-(c.outputLatency||c.baseLatency||0):0;}
 get lag(){const c=this._c;return c?(c.outputLatency||c.baseLatency||0):0;}
 get speaking(){return !!this._c&&this.until>0&&this.now()<this.until;}
 /** Float32 samples, queued without a gap. Returns the time at which they start. */
 add(pcm,rate,at){
  const c=this.ctx,b=c.createBuffer(1,pcm.length,rate);b.copyToChannel(pcm,0);
  const s=c.createBufferSource();s.buffer=b;s.connect(this.out);
  const t=Math.max(this.until>c.currentTime?this.until:0,at||0,c.currentTime+.004);
  s.start(t);this.src.add(s);s.onended=()=>this.src.delete(s);this.until=t+b.duration;
  const h=Math.round(rate*.02);for(let i=0;i<pcm.length;i+=h){let q=0;const n=Math.min(h,pcm.length-i);for(let j=0;j<n;j++)q+=pcm[i+j]**2;this.env.push([t+(i+n/2)/rate,Math.sqrt(q/n)]);}
  return t;
 }
 loud(t){                                                  // 0 … 1.15 around time t
  const E=this.env;let v=0,w=1e-6;for(let i=E.length-1;i>=0;i--){const d=t-E[i][0];if(d>.16)break;if(d<-.16)continue;const k=Math.exp(-d*d/.0064);v+=k*E[i][1];w+=k;}
  return w>.01?Math.min(1.15,v/w/.16):0;
 }
 tidy(t){if(this.cues.length>60&&this.cues[20][1]<t-1){this.cues.splice(0,20);this.version++;}if(this.env.length>400&&this.env[200][0]<t-1)this.env.splice(0,200);}
 stop(ms=60){                                              // at once, but without a click
  const c=this._c;if(!c)return;const t=c.currentTime,g=this.out;
  g.gain.cancelScheduledValues(t);g.gain.setValueAtTime(g.gain.value,t);g.gain.linearRampToValueAtTime(0,t+ms/1000);
  const old=[...this.src];this.src.clear();this.out=c.createGain();this.out.connect(c.destination);setTimeout(()=>{for(const s of old)try{s.stop();}catch{/* had ended */}g.disconnect();},ms+20);
  const n=this.now();this.cues=this.cues.filter(q=>q[0]<n+.03).map(q=>[q[0],Math.min(q[1],n+.05),q[2]]);this.text=this.text.filter(q=>q[0]<n+.05);this.env=this.env.filter(q=>q[0]<n+.05);this.until=0;this.version++;
 }
 duck(on){if(this._c)this.out.gain.setTargetAtTime(on?.25:1,this._c.currentTime,.03);}
}
