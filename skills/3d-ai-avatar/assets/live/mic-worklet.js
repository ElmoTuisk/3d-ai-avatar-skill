// Runs in the audio thread: 16 kHz pieces of 20 ms with their loudness, so that nothing waits in the browser.
class Mic extends AudioWorkletProcessor{
 constructor(){super();this.b=new Int16Array(320);this.n=0;this.f=0;this.s=0;this.k=0;this.q=0;}
 process(input){
  const x=input[0][0];if(!x)return true;const r=sampleRate/16000;
  for(let i=0;i<x.length;i++){
   this.s+=x[i];this.k++;this.f++;
   if(this.f>=r){this.f-=r;const v=this.s/this.k;this.s=0;this.k=0;this.q+=v*v;this.b[this.n++]=Math.max(-32768,Math.min(32767,Math.round(v*32767)));
    if(this.n===320){const o=this.b.slice();this.port.postMessage([o.buffer,Math.sqrt(this.q/320)],[o.buffer]);this.n=0;this.q=0;}}
  }
  return true;
 }
}
registerProcessor('mic',Mic);
