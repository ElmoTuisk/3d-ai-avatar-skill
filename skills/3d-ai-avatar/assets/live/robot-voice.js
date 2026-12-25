// A tiny robot voice with exact letter times, for the practice agent and for lip tests. It needs no account and no recordings.
// It is meant to be measured, not enjoyed: vowels are three resonances over a buzz, M, B and P are truly silent or hummed, S and F are noise.
const F={A:[730,1200,2500],Ä:[660,1700,2400],E:[500,1900,2500],I:[300,2250,2950],O:[460,850,2450],Õ:[420,1300,2300],Ö:[420,1550,2250],U:[320,750,2250],Ü:[300,1750,2200]};
const V={a:'A',ä:'Ä',e:'E',i:'I',y:'I',o:'O',õ:'Õ',ö:'Ö',u:'U',ü:'Ü'},MS={vowel:115,stop:75,other:80,space:55,end:260};
export function robotVoice(text,rate=24000){
 const chars=[...text],starts=[],lengths=[];let t=0;
 for(const c of chars){const l=c.toLowerCase(),d=V[l]?MS.vowel:'pbtdkg'.includes(l)?MS.stop:/[.!?]/.test(l)?MS.end:/\s|,/.test(l)?MS.space:MS.other;starts.push(t);lengths.push(d);t+=d;}
 const n=Math.ceil((t+120)/1000*rate),out=new Float32Array(n);let seed=7,phase=0;const noise=()=>{seed=(seed*16807)%2147483647;return seed/1073741823.5-1;},y=[[0,0],[0,0],[0,0]];let fm=[500,1500,2500],amp=0,hiss=0;
 for(let i=0,k=0;i<n;i++){
  const ms=i/rate*1000;while(k<chars.length-1&&ms>=starts[k+1])k++;
  const c=chars[k].toLowerCase(),v=V[c],over=ms>=t;
  const to=over?0:v?1:'mnlrjwvzg'.includes(c)?.35:0,h=over?0:'sfzhxc'.includes(c)?.10:'tkpq'.includes(c)&&ms-starts[k]>MS.stop-14?.12:0,g=v?F[v]:'mb'.includes(c)?[250,900,2100]:fm;
  amp+=(to-amp)*.006;hiss+=(h-hiss)*.01;fm=fm.map((q,j)=>q+(g[j]-q)*.0025);
  phase+=(118-14*ms/Math.max(t,1)+3*Math.sin(ms/90))/rate;if(phase>=1)phase-=1;
  const src=(phase<.4?Math.sin(Math.PI*phase/.4)**2:0)-.2;let s=0;
  for(let j=0;j<3;j++){const r=Math.exp(-Math.PI*(70+40*j)/rate),z=2*r*Math.cos(2*Math.PI*fm[j]/rate)*y[j][0]-r*r*y[j][1]+src*(1-r)*2.2;y[j][1]=y[j][0];y[j][0]=z;s+=z*[1,.6,.25][j];}
  out[i]=Math.tanh(s*amp*1.6)*.55+noise()*hiss;
 }
 return {pcm:Int16Array.from(out,x=>Math.max(-32768,Math.min(32767,Math.round(x*32767)))),rate,chars,starts,lengths};
}
