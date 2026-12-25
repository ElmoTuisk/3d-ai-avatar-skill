// Draws the avatar. Skin, eyes, teeth, hair and clothes are pictures rendered with Cycles; they lie on a moving shape, so light and skin stay as they were rendered.
import {Behaviour} from './behaviour.js';
import {sliders,arkit,lookAngles} from './channels.js';
const VIEW=`uniform float F;uniform vec4 view;uniform vec2 breath;vec4 lens(vec3 p){p.y+=breath.x;return vec4((F*p.x-view.x*p.z)*view.z,(F*p.y-view.y*p.z)*view.w,(p.z-breath.y)*p.z*.003,p.z);}`;      // p: right, up, distance in mm. view: middle of the window in picture points, scale
const PROGRAMS={
skin:[`in vec3 p;in vec4 u0,u1,u2,u3,u4,w0,w1,w2;in float f;uniform float L[10],U[10];centroid out vec4 a0,a1,a2,a3,a4,b0,b1;centroid out vec4 b2;${VIEW}
void main(){gl_Position=lens(p);a0=u0;a1=u1;a2=u2;a3=u3;a4=u4;float s=0.,W[10],v[10]=float[10](w0.x,w0.y,w0.z,w0.w,w1.x,w1.y,w1.z,w1.w,w2.x,w2.y);
for(int i=0;i<10;i++){W[i]=v[i]*(mix(L[i],U[i],w2.z)+2e-3);s+=W[i];}if(s<1e-6){W[0]=1.;s=1.;}s=1./s;b0=vec4(W[0],W[1],W[2],W[3])*s;b1=vec4(W[4],W[5],W[6],W[7])*s;b2=vec4(vec2(W[8],W[9])*s,w2.w,f);}`,
`centroid in vec4 a0,a1,a2,a3,a4,b0,b1,b2;uniform highp sampler2DArray n;uniform float lod;out vec4 o;
#define P(k,w,uv) if(w>.003){c+=w*textureLod(n,vec3(uv,float(k)),lod).rgb;s+=w;}
void main(){vec3 c=vec3(0);float s=0.;P(0,b0.x,a0.xy)P(1,b0.y,a0.zw)P(2,b0.z,a1.xy)P(3,b0.w,a1.zw)P(4,b1.x,a2.xy)P(5,b1.y,a2.zw)P(6,b1.z,a3.xy)P(7,b1.w,a3.zw)P(8,b2.x,a4.xy)P(9,b2.y,a4.zw)c=mix(c/max(s,1e-4),vec3(.05,.018,.018),b2.z);if(b2.w<.004)discard;o=vec4(c*b2.w,b2.w);}`],
eyes:[`in vec3 p;in vec2 u0,s0;centroid out vec2 a,b;${VIEW}
void main(){gl_Position=lens(p);a=u0;b=s0;}`,`centroid in vec2 a,b;uniform sampler2D n,shade;uniform float lod;out vec4 o;void main(){o=vec4(textureLod(n,a,lod).rgb*textureLod(shade,b,lod).rgb*1.7,1);}`],      // the ball turns, the shadow of the lids stays
mouth:[`in vec3 p;in vec4 u0,u1,u2,w0,w1,c0;uniform float S[6];centroid out vec4 a0,a1,a2,b0;centroid out vec3 b1,pv;${VIEW}
void main(){gl_Position=lens(p);a0=u0;a1=u1;a2=u2;pv=c0.rgb;float W[6],v[6]=float[6](w0.x,w0.y,w0.z,w0.w,w1.x,w1.y),s=0.;for(int i=0;i<6;i++){W[i]=v[i]*(S[i]+4e-3);s+=W[i];}b1.z=clamp(s*8.,0.,1.);s=1./max(s,1e-6);b0=vec4(W[0],W[1],W[2],W[3])*s;b1.xy=vec2(W[4],W[5])*s;}`,
`centroid in vec4 a0,a1,a2,b0;centroid in vec3 b1,pv;uniform highp sampler2DArray n;uniform float lod;out vec4 o;
void main(){vec3 c=b0.x*textureLod(n,vec3(a0.xy,0),lod).rgb+b0.y*textureLod(n,vec3(a0.zw,1),lod).rgb+b0.z*textureLod(n,vec3(a1.xy,2),lod).rgb+b0.w*textureLod(n,vec3(a1.zw,3),lod).rgb+b1.x*textureLod(n,vec3(a2.xy,4),lod).rgb+b1.y*textureLod(n,vec3(a2.zw,5),lod).rgb;o=vec4(mix(pv,c,b1.z),1);}`],
hair:[`in vec3 p;in vec2 u0;out vec2 a;${VIEW}
void main(){gl_Position=lens(p);a=u0;}`,`in vec2 a;uniform sampler2D n;uniform float lod;out vec4 o;void main(){vec4 c=textureLod(n,a,lod);if(c.a<.004)discard;o=vec4(c.rgb*c.a,c.a);}`],
card:[`uniform vec4 area,view;uniform vec2 lift;out vec2 a;      // area: left, bottom, right, top in picture points
void main(){vec2 q=vec2(gl_VertexID&1,gl_VertexID>>1);a=vec2(q.x,1.-q.y);vec2 p=mix(area.xy,area.zw,q)+lift;gl_Position=vec4((p-view.xy)*view.zw,0,1);}`,`in vec2 a;uniform sampler2D n;uniform float lod;out vec4 o;void main(){vec4 c=textureLod(n,a,lod);o=vec4(c.rgb*c.a,c.a);}`],
lashes:[`in vec3 p,p1;in float r,r1;uniform vec2 px;out float a,t;${VIEW}
void main(){vec4 A=lens(p),B=lens(p1);vec2 x=A.xy/A.w*px,y=B.xy/B.w*px,d=y-x;float l=length(d);vec2 n=l>1e-4?vec2(-d.y,d.x)/l:vec2(0);bool e=(gl_VertexID&1)==1;float s=(gl_VertexID>>1)==1?1.:-1.;vec4 q=e?B:A;float w=(e?max(r1,0.):r)*F*view.w*px.y/q.w,ww=max(w,.55);a=min(1.,w/ww);t=s;q.xy+=n*s*(ww+.5)/px*q.w;q.z-=.0045*q.w;gl_Position=r<0.?vec4(2,2,2,1):q;}`,
`in float a,t;uniform vec3 colour;out vec4 o;void main(){float k=a*smoothstep(1.,.35,abs(t));o=vec4(colour*k,k);}`]};
const near=(x,L)=>{let s=0;const o=L.map(q=>{let d=0;for(let i=0;i<x.length;i++)d+=(x[i]-q[i])**2;d=1/(d+.02)**1.6;s+=d;return d;});return o.map(v=>v/s);};
const LOW=c=>[c.jaw/.13,c.pucker/.28,c.stretch/.24,(c.smile+c.corners)/.17,(c.bite+.22*c.seal)/.14,c.lower_lip/.12],HIGH=c=>[c.blink/.30,c.brows/.12,c.cheeks/.14];      // what decides which pictures the lower and the upper half of the face use
export class Avatar{
 constructor(canvas,voice){this.c=canvas;this.h=voice;this.state='idle';this.scale=1;this.times=[];this.life=new Behaviour(voice);this.lashColour=null;
  const gl=this.gl=canvas.getContext('webgl2',{antialias:false,alpha:false,depth:false,powerPreference:'high-performance'});if(!gl)throw Error('This browser has no WebGL 2');
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();this.stopped=true;});canvas.addEventListener('webglcontextrestored',()=>location.reload());}
 async load(at='avatar/'){
  const gl=this.gl,get=async f=>{const r=await fetch(at+f);if(!r.ok)throw Error('Missing file '+at+f);return r;},m=this.m=await(await get('avatar.json')).json(),bin=await(await get('avatar.bin')).arrayBuffer(),TY={float32:Float32Array,uint32:Uint32Array,uint16:Uint16Array,int16:Int16Array,uint8:Uint8Array},A=this.A={};
  this.lashColour??=m.lash_colour;
  for(const k in m.blocks){const [o,n,t]=m.blocks[k];A[k]=new TY[t](bin,o,n);}
  const P=this.P={};for(const n in PROGRAMS){const p=gl.createProgram(),sh=(t,s)=>{const x=gl.createShader(t);gl.shaderSource(x,'#version 300 es\nprecision highp float;precision highp int;\n'+s);gl.compileShader(x);if(!gl.getShaderParameter(x,gl.COMPILE_STATUS))throw Error(n+': '+gl.getShaderInfoLog(x));gl.attachShader(p,x);};
   sh(gl.VERTEX_SHADER,PROGRAMS[n][0]);sh(gl.FRAGMENT_SHADER,PROGRAMS[n][1]);gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(n+': '+gl.getProgramInfoLog(p));P[n]={p,u:new Proxy({},{get:(o,k)=>k in o?o[k]:o[k]=gl.getUniformLocation(p,k)})};}
  const load=async n=>createImageBitmap(await(await get(n+'.webp')).blob(),{premultiplyAlpha:'none',colorSpaceConversion:'none'}),set=t=>{for(const [k,v] of [[gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(t,k,v);};
  const stack=async L=>{const I=await Promise.all(L.map(load)),t=gl.createTexture(),T=gl.TEXTURE_2D_ARRAY,{width:w,height:h}=I[0];gl.bindTexture(T,t);gl.texStorage3D(T,1+Math.floor(Math.log2(Math.max(w,h))),gl.RGBA8,w,h,I.length);I.forEach((x,i)=>{gl.texSubImage3D(T,0,0,0,i,w,h,1,gl.RGBA,gl.UNSIGNED_BYTE,x);x.close();});gl.generateMipmap(T);set(T);return {t,T,w,h};};
  const single=async n=>{const x=await load(n),t=gl.createTexture(),T=gl.TEXTURE_2D,o={t,T,w:x.width,h:x.height};gl.bindTexture(T,t);gl.texImage2D(T,0,gl.RGBA8,gl.RGBA,gl.UNSIGNED_BYTE,x);gl.generateMipmap(T);set(T);x.close();return o;};
  const X=this.X={};await Promise.all([stack(m.states.map(s=>'skin_'+s)).then(x=>X.skin=x),m.inside.length&&stack(m.inside.map(s=>'mouth_'+s)).then(x=>X.mouth=x),...['eyes','eyes_shade','background','body','front','hair'].map(n=>m.size[n]&&single(n).then(x=>X[n]=x))]);
  this.low=m.states.map(s=>LOW(m.core[s]));this.high=m.states.map(s=>HIGH(m.core[s]));
  const buf=(d,dyn,t=gl.ARRAY_BUFFER)=>{const b=gl.createBuffer();gl.bindBuffer(t,b);gl.bufferData(t,d,dyn?gl.DYNAMIC_DRAW:gl.STATIC_DRAW);return b;},at_=(p,k,b,n,t,norm,st=0,of=0,div)=>{const l=gl.getAttribLocation(P[p].p,k);if(l<0)return;gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,n,t,!!norm,st,of);if(div)gl.vertexAttribDivisor(l,1);};
  const vao=(f,T)=>{const v=gl.createVertexArray();gl.bindVertexArray(v);f();if(T)buf(T,0,gl.ELEMENT_ARRAY_BUFFER);gl.bindVertexArray(null);return v;},FL=gl.FLOAT,US=gl.UNSIGNED_SHORT,UB=gl.UNSIGNED_BYTE;
  // every layer: resting points, points of this moment, sliders
  const layer=this.layer={};for(const n of ['skin','eyes','mouth','hair','lashes']){const V=A[n+'V'];if(!V)continue;const out=new Float32Array(V.length);layer[n]={V,out,b:buf(out,1),count:A[n+'T']?.length,moves:Object.entries(m.moves[n]).map(([k,[i,s,bend]])=>[k,s/32767,A[n+i+'i'],A[n+i+'a'],bend?A[n+i+'b']:null])};}
  const L=layer,suv=buf(A.skinUV),sw=buf(A.skinW),sf=buf(A.skinF),NS=m.states.length;if(NS!==10||m.inside.length&&m.inside.length!==6)throw Error('The renderer expects 10 faces and 6 mouths, see live_states.py');
  L.skin.vao=vao(()=>{at_('skin','p',L.skin.b,3,FL);for(let i=0;i<5;i++)at_('skin','u'+i,suv,4,US,1,40,i*8);for(let i=0;i<3;i++)at_('skin','w'+i,sw,4,UB,1,12,i*4);at_('skin','f',sf,1,UB,1);},A.skinT);
  const euv=buf(A.eyesUV),E=L.eyes;E.at=new Float32Array(E.V.length/3*2);E.atB=buf(E.at,1);E.moves.sort((a,b)=>/^head/i.test(a[0])-/^head/i.test(b[0]));E.vao=vao(()=>{at_('eyes','p',E.b,3,FL);at_('eyes','u0',euv,2,US,1);at_('eyes','s0',E.atB,2,FL);},A.eyesT);
  if(L.mouth){const u=buf(A.mouthUV),w=buf(A.mouthW),c=buf(A.mouthC);L.mouth.vao=vao(()=>{at_('mouth','p',L.mouth.b,3,FL);for(let i=0;i<3;i++)at_('mouth','u'+i,u,4,US,1,24,i*8);for(let i=0;i<2;i++)at_('mouth','w'+i,w,4,UB,1,8,i*4);at_('mouth','c0',c,4,UB,1);},A.mouthT);}
  if(L.hair){const u=buf(A.hairUV);L.hair.vao=vao(()=>{at_('hair','p',L.hair.b,3,FL);at_('hair','u0',u,2,US,1);},A.hairT);}
  if(L.lashes){const r=buf(A.lashesR);L.lashes.vao=vao(()=>{at_('lashes','p',L.lashes.b,3,FL,0,12,0,1);at_('lashes','p1',L.lashes.b,3,FL,0,12,12,1);at_('lashes','r',r,1,FL,0,4,0,1);at_('lashes','r1',r,1,FL,0,4,4,1);});}
  this.empty=gl.createVertexArray();const e=gl.getError();if(e)throw Error('WebGL error '+e+' while loading');return this;
 }
 resize(){
  const gl=this.gl,c=this.c,d=Math.min(devicePixelRatio||1,2)*this.scale,box=c.getBoundingClientRect(),cap=Math.min(1,2160/Math.max(1,box.height*d)),w=Math.max(2,Math.round(box.width*d*cap)),h=Math.max(2,Math.round(box.height*d*cap));if(this.w===w&&this.hh===h)return;
  this.w=c.width=w;this.hh=c.height=h;for(const f of this.old||[])f();const f=gl.createFramebuffer(),a=gl.createRenderbuffer(),z=gl.createRenderbuffer(),n=Math.min(4,gl.getParameter(gl.MAX_SAMPLES));gl.bindFramebuffer(gl.FRAMEBUFFER,f);
  for(const [r,k,at] of [[a,gl.RGBA8,gl.COLOR_ATTACHMENT0],[z,gl.DEPTH_COMPONENT24,gl.DEPTH_ATTACHMENT]]){gl.bindRenderbuffer(gl.RENDERBUFFER,r);gl.renderbufferStorageMultisample(gl.RENDERBUFFER,n,k,w,h);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,at,gl.RENDERBUFFER,r);}
  const t=gl.createTexture(),g=gl.createFramebuffer();gl.bindTexture(gl.TEXTURE_2D,t);gl.texStorage2D(gl.TEXTURE_2D,1,gl.RGBA8,w,h);gl.bindFramebuffer(gl.FRAMEBUFFER,g);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);
  this.fb=f;this.flat=g;this.old=[()=>gl.deleteTexture(t),()=>gl.deleteFramebuffer(g),()=>gl.deleteFramebuffer(f),()=>gl.deleteRenderbuffer(a),()=>gl.deleteRenderbuffer(z)];
 }
 /** Which part of the picture fills the window: [middle x, middle y, points across the height]. Override it to place the avatar differently. */
 framing(aspect){const [x0,y0,x1,y1]=this.m.frame,h=y1-y0,wide=Math.min(h,(x1-x0)/aspect);return [(x0+x1)/2,y1-wide/2,wide];}
 /** One set of movements (names as in behaviour.js) -> the shape of this moment. */
 shape(c){
  const m=this.m,[ax,ay]=lookAngles(m.to,c.yaw,c.nod_down,c.roll),K=this.K=m.kind==='sliders'?sliders(c,ax+c.gaze_x,ay+c.gaze_y,m.k_jaw):arkit(c,ax+c.gaze_x,ay+c.gaze_y,m.k_jaw,m.gaps);
  for(const n in this.layer){const l=this.layer[n],o=l.out;o.set(l.V);let still=!!l.at;for(const [k,s,I,D,B] of l.moves){if(still&&/^head/i.test(k)){this.under(l);still=false;}const v=K[k];if(!v||Math.abs(v)<1e-5)continue;const f=v*s,g=v*v*s;
   if(B)for(let a=0,b=0;a<I.length;a++,b+=3){const j=I[a]*3;o[j]+=f*D[b]+g*B[b];o[j+1]+=f*D[b+1]+g*B[b+1];o[j+2]+=f*D[b+2]+g*B[b+2];}else for(let a=0,b=0;a<I.length;a++,b+=3){const j=I[a]*3;o[j]+=f*D[b];o[j+1]+=f*D[b+1];o[j+2]+=f*D[b+2];}}if(still)this.under(l);}
  this.lowW=near(LOW(c),this.low);this.highW=near(HIGH(c),this.high);this.lift=1.3*(c.breath||0);
 }
 /** Where every point of the turned eye lies under the lids, before the head moves. */
 under(l){const [x0,y0,x1,y1]=this.m.crops.eyes,F=this.m.F,o=l.out;for(let i=0,j=0;i<l.at.length;i+=2,j+=3){l.at[i]=(F*o[j]/o[j+2]-x0)/(x1-x0);l.at[i+1]=(y1-F*o[j+1]/o[j+2])/(y1-y0);}}
 draw(){
  const gl=this.gl,{P,X,m,layer:L}=this,asp=this.w/this.hh,[cx,cy,tall]=this.framing(asp),view=[cx,cy,2/tall/asp,2/tall],lift=this.lift*m.F/m.distance,lod=(x,c)=>Math.max(0,Math.log2(x.h/(c[3]-c[1])*tall/this.hh)-.45);
  const use=n=>{const {p,u}=P[n];gl.useProgram(p);gl.uniform4f(u.view,...view);if(n!=='card'){gl.uniform1f(u.F,m.F);gl.uniform2f(u.breath,this.lift,m.distance-250);}return u;},tex=x=>{gl.activeTexture(gl.TEXTURE0);gl.bindTexture(x.T,x.t);};
  for(const n in L){gl.bindBuffer(gl.ARRAY_BUFFER,L[n].b);gl.bufferSubData(gl.ARRAY_BUFFER,0,L[n].out);}gl.bindBuffer(gl.ARRAY_BUFFER,L.eyes.atB);gl.bufferSubData(gl.ARRAY_BUFFER,0,L.eyes.at);
  gl.bindFramebuffer(gl.FRAMEBUFFER,this.fb);gl.viewport(0,0,this.w,this.hh);gl.clearDepth(1);gl.depthMask(true);gl.clearColor(0,0,0,1);gl.clear(gl.DEPTH_BUFFER_BIT|gl.COLOR_BUFFER_BIT);gl.disable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  const card=(n,area,y)=>{if(!X[n])return;const u=use('card');gl.bindVertexArray(this.empty);tex(X[n]);gl.uniform4f(u.area,...area);gl.uniform2f(u.lift,0,y);gl.uniform1f(u.lod,lod(X[n],area));gl.drawArrays(gl.TRIANGLE_STRIP,0,4);};
  const b=X.background,s=Math.max(tall/b.h,tall*asp/b.w)*1.002/2;card('background',[cx-b.w*s,cy-b.h*s,cx+b.w*s,cy+b.h*s],0);card('body',m.crops.body,lift);
  gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);
  let u=use('eyes');gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,X.eyes_shade.t);gl.uniform1i(u.shade,1);tex(X.eyes);gl.uniform1f(u.lod,lod(X.eyes,m.crops.eyes));gl.bindVertexArray(L.eyes.vao);gl.drawElements(gl.TRIANGLES,L.eyes.count,gl.UNSIGNED_INT,0);
  if(L.mouth){u=use('mouth');tex(X.mouth);const S=m.inside.map(n=>this.lowW[m.states.indexOf(n)]);gl.uniform1fv(u.S,S);gl.uniform1f(u.lod,lod(X.mouth,m.crops.mouth));gl.bindVertexArray(L.mouth.vao);gl.drawElements(gl.TRIANGLES,L.mouth.count,gl.UNSIGNED_INT,0);}
  u=use('skin');tex(X.skin);gl.uniform1fv(u.L,this.lowW);gl.uniform1fv(u.U,this.highW);gl.uniform1f(u.lod,lod(X.skin,m.crops.skin));gl.bindVertexArray(L.skin.vao);gl.drawElements(gl.TRIANGLES,L.skin.count,gl.UNSIGNED_INT,0);
  gl.depthMask(false);
  if(L.lashes){u=use('lashes');gl.bindVertexArray(L.lashes.vao);gl.uniform2f(u.px,this.w/2,this.hh/2);gl.uniform3f(u.colour,...this.lashColour);gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,m.lashes-1);}
  gl.disable(gl.DEPTH_TEST);card('front',m.crops.front,lift);
  if(L.hair&&X.hair){u=use('hair');tex(X.hair);gl.uniform1f(u.lod,lod(X.hair,m.crops.hair));gl.bindVertexArray(L.hair.vao);gl.drawElements(gl.TRIANGLES,L.hair.count,gl.UNSIGNED_INT,0);}
  gl.depthMask(true);gl.bindVertexArray(null);for(const [a,b] of [[this.fb,this.flat],[this.flat,null]]){gl.bindFramebuffer(gl.READ_FRAMEBUFFER,a);gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,b);gl.blitFramebuffer(0,0,this.w,this.hh,0,0,this.w,this.hh,gl.COLOR_BUFFER_BIT,gl.NEAREST);}      // two steps: smooth edges first, then to the screen
 }
 /** A still pose for checks: values of behaviour.js, the rest is zero. */
 pose(c){this.still=c;this.resize();this.shape(c);this.draw();}
 run(){
  let last=performance.now();const step=t=>{if(this.stopped)return;requestAnimationFrame(step);let dt=(t-last)/1000;if(dt<.004)return;last=t;this.times.push(dt);if(this.times.length>90)this.times.shift();if(this.still)return;dt=Math.min(dt,.1);
   this.resize();this.h.tidy(this.h.now());this.shape(this.life.step(dt,this.state));this.draw();
   if(this.times.length===90&&!document.hidden&&t>(this.wait||0)){const m=[...this.times].sort((x,y)=>x-y)[60];this.wait=t+1500;if(m>1/40&&this.scale>.5){this.scale*=.85;this.times.length=0;}}};      // a slow computer gets fewer pixels instead of a jerky face
  requestAnimationFrame(step);
 }
 get fps(){return this.times.length?this.times.length/this.times.reduce((a,b)=>a+b,0):0;}
}
