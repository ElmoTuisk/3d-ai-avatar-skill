// Movements -> sliders of the character. The same formulas as sliders(), arkit() and close_lips() in scripts/perform_core.py.
const {sin,cos,atan2,hypot,PI,max,min}=Math,R=PI/180,c1=(v,a=0,b=1)=>v<a?a:v>b?b:v,sm=x=>{x=c1(x);return x*x*(3-2*x);},tan=(d,f)=>Math.tan(d*R)/Math.tan(f*R);
/** Degrees the eyes must turn inside the head to meet the lens, whatever the head does. */
export function lookAngles(to,yaw,nod,roll){
 const a=nod*R,b=roll*R,c=yaw*R,ca=cos(a),sa=sin(a),cb=cos(b),sb=sin(b),cc=cos(c),sc=sin(c),[u,v,w]=to;
 const x=cc*cb*u+sc*cb*v-sb*w,y=(cc*sb*sa-sc*ca)*u+(sc*sb*sa+cc*ca)*v+cb*sa*w,z=(cc*sb*ca+sc*sa)*u+(sc*sb*ca-cc*sa)*v+cb*ca*w;
 return [atan2(x,-y)/R,atan2(z,hypot(x,y))/R];
}
export function sliders(c,ax,ay,kj){
 const s=c.seal,jaw=c1(c.jaw-.3*c.together),o={jaw_open:jaw*kj*(1-s)*(1-c1(1.6*c.bite,0,.75)),purse:.8*c.pucker*(1-.55*s),lips_funnel:.35*c.funnel*(1-s),lips_stretch:c.stretch,smile:.5*c.corners+c.smile,lips_part:.8*(c.lower_lip+c.upper_lip)*(1-s),
  lip_up:.4*c.bite,lips_press:.35*s+c.lip_play,tongue_up:c.tongue_tip,blink:c.blink,squint:.35*c.cheeks,brow_lift:c.brows,gaze_x:tan(ax,32),gaze_y:tan(ay,24)*(ay<0?1-.9*c.blink:1),head_turn:c.yaw/55,head_nod:-c.nod_down/28,head_tilt:c.roll/24};
 for(const k in o)o[k]=c1(o[k],/^(gaze|head)/.test(k)?-1:0,1);return o;
}
export function arkit(c,ax,ay,kj,gaps){
 const s=c.seal,jaw=c1(c.jaw-.3*c.together),wide=sm((jaw-.13)/.16)*(1-c1(c.pucker/.3)),o={jawopen:jaw*kj,mouthpucker:c.pucker,mouthfunnel:c.funnel,mouthclose:c.together*(1-s),mouthrollupper:.12*wide+.18*s,mouthrolllower:.08*wide+.22*s+c.bite,mouthshruglower:.12*s,browinnerup:c.brows};
 for(const [n,g] of [['left',1],['right',-1]])Object.assign(o,{['mouthstretch'+n]:c.stretch,['mouthsmile'+n]:(c.corners+c.smile)*(g>0?1.05:.95),['mouthlowerdown'+n]:c.lower_lip,['mouthupperup'+n]:c.upper_lip,['mouthpress'+n]:c.lip_play,['cheeksquint'+n]:c.cheeks,['eyesquint'+n]:.5*c.cheeks,
  ['eyeblink'+n]:c.blink,['browouterup'+n]:c.brows,['eyelookout'+n]:g*ax/30,['eyelookin'+n]:-g*ax/30,['eyelookup'+n]:ay/25,['eyelookdown'+n]:c1(-ay/25)*(1-.9*c.blink)});
 for(const k in o)o[k]=c1(o[k]);
 if(gaps?.mouthclose){let apart=-1e9;const m=gaps.mouthclose;for(let i=0;i<m.length;i++){let v=0;for(const k in o)if(k!=='mouthclose'&&gaps[k])v+=o[k]*gaps[k][i];apart=max(apart,v);}
  const need=c1((apart+.45)/max(-m.reduce((a,b)=>a+b)/m.length,.1),0,2);o.mouthclose=o.mouthclose*(1-s)+s*need;}      // M, B, P: take away exactly what the other shapes leave open
 o.head_yaw=c.yaw;o.head_nod=c.nod_down;o.head_roll=c.roll;return o;
}
