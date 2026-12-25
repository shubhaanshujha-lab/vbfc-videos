"""स्टिक-फ़िगर कहानी शैली (मुफ़्त, कोड से बनी): 'sketch' = सफ़ेद बोर्ड, 'chalk' = ब्लैकबोर्ड।

flat2d इंजन के पृष्ठ पर एक दूसरी <script> चढ़ाई जाती है जो window.render को बदल देती है;
आवाज़, कैप्शन का समय, ब्रांड, विषय-चित्र (D.art / MOT) वही रहते हैं।
"""

FONT_FACES = "".join(
    "@font-face{font-family:KL;font-weight:%s;%ssrc:url(__F__/kalam-%s-%s-normal.woff2)}" % (
        w, "unicode-range:U+0000-00FF;" if sub == "latin" else "", sub, w)
    for sub in ("devanagari", "latin") for w in (400, 700))

JS = r"""
document.fonts.load('700 40px KL','क').then(()=>document.fonts.load('700 40px KL','A')).then(function(){
const CH=B.sketch==='chalk';
const BG=CH?'#1F3A2E':'#FFFFFF', INK=CH?'#F4F1E6':'#1F1F24', HEAD=CH?'#FFD966':(B.title||'#3A2A8C'),
      RED=CH?'#FF8A80':'#D9363E', GRN=CH?'#A5E6A0':'#2E8B57', ACC=CH?'#FFD966':(B.accent||'#E9A03B');
document.body.style.background=BG;
const root=document.getElementById('v'); root.style.fontFamily='KL,MK,FreeSans,sans-serif';
const sc=D.sc, DEV=/[\u0900-\u097F]/.test((sc.headline||'')+(sc.narration||''));
const tx=(x,y,t,sz,col,w)=>`<text x="${x}" y="${y}" text-anchor="middle" font-size="${sz}" style="fill:${col||INK};font-weight:${w||700};font-family:KL,MK,sans-serif">${t}</text>`;
const block=(x,y,L,sz,col)=>L.map((l,i)=>tx(x,y+i*sz*1.32,l,sz,col)).join('');
// नाप लिखावट वाले फ़ॉन्ट से (वरना पंक्ति किनारे से बाहर जाती है)
const mc=document.createElement('canvas').getContext('2d');
const wrapK=(t,s,max)=>{mc.font='700 '+s+'px KL,MK';const L=[];let c='';for(const w of String(t).split(/\s+/)){const n=c?c+' '+w:w;if(mc.measureText(n).width>max&&c){L.push(c);c=w}else c=n}if(c)L.push(c);return L};
const fit=(t,sz,max,n,min)=>{let s=sz,L=wrapK(t,s,max);while(s>(min||30)&&(L.length>n||L.some(l=>mc.measureText(l).width>max))){s-=3;L=wrapK(t,s,max)}return [L,s]};
const P=d=>`<path d="${d}" fill="none" stroke="${INK}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>`;
const C=(x,y,r)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${BG}" stroke="${INK}" stroke-width="6"/>`;
// पात्र: who m/f, pose stand|point|cheer|think|phone|sad, face happy|wow|calm|sad
function man(x,y,s,who,pose,face){
 let a={stand:'M0 -150 L-46 -88 M0 -150 L46 -88',point:'M0 -150 L-44 -92 M0 -150 L44 -156 L92 -196',
   cheer:'M0 -150 L-50 -182 L-66 -232 M0 -150 L50 -182 L66 -232',think:'M0 -150 L-44 -92 M0 -150 L48 -118 L22 -182',
   phone:'M0 -150 L-44 -92 M0 -150 L52 -128 L38 -196',sad:'M0 -150 L-28 -78 M0 -150 L28 -78'}[pose];
 const body=who==='f'?'M0 -178 L0 -156 M0 -158 L-48 -64 L48 -64 Z M-18 -64 L-26 0 M18 -64 L26 0':'M0 -178 L0 -72 L-34 0 M0 -72 L34 0';
 const mouth={happy:'M-18 -204 Q0 -186 18 -204',calm:'M-14 -199 L14 -199',sad:'M-16 -192 Q0 -208 16 -192',wow:''}[face];
 let h=C(0,-216,38)+`<circle cx="-13" cy="-224" r="4.5" fill="${INK}"/><circle cx="13" cy="-224" r="4.5" fill="${INK}"/>`+(face==='wow'?C(0,-199,8):P(mouth));
 if(who==='f')h+=C(0,-266,14);
 if(pose==='phone')h+=`<rect x="30" y="-236" width="24" height="42" rx="6" fill="${BG}" stroke="${INK}" stroke-width="5"/>`;
 return `<g transform="translate(${x} ${y}) scale(${s})">${P(body)}${P(a)}${h}</g>`;
}
const bubble=(x,y,t,col)=>`<g>${C(x,y,46)}${P(`M${x-26} ${y+38} L${x-44} ${y+72} L${x-6} ${y+46}`)}${tx(x,y+18,t,54,col||INK)}</g>`;
const floor=y=>P(`M50 ${y} Q200 ${y-8} 360 ${y} T670 ${y-2}`);
const under=(y,w)=>`<path d="M${360-w/2} ${y} q${w/4} 12 ${w/2} 2 t${w/2} -2" fill="none" stroke="${ACC}" stroke-width="9" stroke-linecap="round"/>`;
const cross=(x,y,r)=>`<path d="M${x-r} ${y-r} L${x+r} ${y+r} M${x+r} ${y-r} L${x-r} ${y+r}" fill="none" stroke="${RED}" stroke-width="13" stroke-linecap="round"/>`;
const tick=(x,y,r)=>`<path d="M${x-r} ${y} L${x-r/4} ${y+r*.8} L${x+r*1.2} ${y-r}" fill="none" stroke="${GRN}" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>`;
// विषय का चित्र: रेखाचित्र जैसा
const art=(x,y,k)=>`<g class="art" transform="translate(${x} ${y}) scale(${k})">${D.art?D.art:(MOT[D.motif]||MOT.news)(0,0)}</g>`;

const els=[]; // [शुरू-सेकंड, अवधि, svg, उछाल?]
const add=(t,svg,d,bob)=>els.push([t,d||0.7,svg,bob]);
const who=D.i%2?'f':'m', hl=sc.headline||'', bl=(sc.bullets||[]).filter(Boolean).slice(0,3);
let outro=false;
if(sc.kind==='outro'){
 outro=true;
 add(0.0,floor(760),0.6); add(0.15,man(210,760,1.35,'m','cheer','happy'),1.0,true); add(0.35,man(510,760,1.35,'f','cheer','happy'),1.0,true);
 add(1.0,`<path d="M360 560 C300 520 300 450 340 450 C356 450 360 468 360 478 C360 468 364 450 380 450 C420 450 420 520 360 560Z" fill="none" stroke="${RED}" stroke-width="8"/>`,0.6,true);
 if(B.logo_url)add(1.2,`<circle cx="360" cy="190" r="100" fill="#fff"/><image href="${B.logo_url}" x="275" y="105" width="170" height="170"/>`,0.5);
 const [nl,ns]=fit(B.name,56,640,2,34);
 add(1.4,block(360,856,nl,ns,HEAD),0.6); add(1.8,under(880+(nl.length-1)*ns*1.32+22,420),0.5);
 if(B.line)add(2.0,tx(360,1036,B.line,38,INK),0.6);
 if(B.site)add(2.3,tx(360,1102,B.site,40,HEAD),0.6);
 if(B.follow)add(2.5,tx(360,1162,B.follow,32,INK,400),0.6);
} else if(sc.kind==='myth'){
 const [ml,ms]=fit(hl,46,600,3,30),[tl,ts]=fit(bl[0]||'',46,600,3,30);
 add(0,tx(360,200,DEV?'मिथक':'MYTH',64,RED),0.4); add(0.3,block(360,268,ml,ms),0.9);
 add(0.5,man(200,610,0.95,'m','think','calm'),0.9); add(1.3,cross(470,500,48),0.4);
 add(2.2,P('M70 640 Q360 628 650 640'),0.4);
 add(2.4,tx(360,712,DEV?'सच':'FACT',64,GRN),0.4); add(2.6,block(360,780,tl,ts),0.9);
 add(3.0,man(520,1060,0.8,'f','cheer','happy'),0.9,true); add(3.6,tick(220,990,44),0.4);
} else if(sc.kind==='title'){
 const [L,fs]=fit(hl,76,640,3,40);
 add(0,block(360,200,L,fs,HEAD),1.0); add(0.8,under(200+(L.length-1)*fs*1.32+26,460),0.5);
 add(0.3,floor(960),0.5); add(0.5,man(170,960,1.25,'m','point','wow'),1.0,true);
 add(1.0,art(490,650,D.art?0.95:1.15),1.2);
 add(1.8,bubble(190,520,'?',RED),0.5,true);
 if(bl[0]){const [bb,bs]=fit(bl[0],36,620,2,26);add(2.2,block(360,1020,bb,bs),0.8)}
} else {
 const stat=sc.kind==='stat', head=stat?((sc.stat&&sc.stat.value)||hl):hl;
 const [L,fs]=fit(head,stat?120:60,620,stat?1:3,36);
 if(sc.num){add(0,C(360,150,38)+tx(360,168,String(sc.num),50,HEAD),0.4)}
 const y0=sc.num?270:200;
 add(0.1,block(360,y0,L,fs,HEAD),0.9);
 let yb=y0+(L.length-1)*fs*1.32+24; add(0.7,under(yb,400),0.4);
 if(stat&&sc.stat&&sc.stat.label){const [ll,ls]=fit(sc.stat.label,40,620,2,28);add(1.0,block(360,yb+66,ll,ls),0.8);yb+=ll.length*ls*1.32+30}
 const poses=[['point','happy'],['think','calm'],['phone','happy'],['cheer','happy'],['stand','wow']][D.i%5];
 const left=D.i%2===0, ax=left?495:225, mx=left?150:570;
 const fy=bl.length?830:970;
 add(0.3,floor(fy),0.5);
 add(0.6,left?man(mx,fy,1.1,who,poses[0],poses[1]):`<g transform="translate(${2*mx} 0) scale(-1 1)">${man(mx,fy,1.1,who,poses[0],poses[1])}</g>`,1.0,true);
 add(1.0,art(ax,Math.max(yb+190,fy-220),D.art?0.82:1.0),1.2);
 bl.forEach((b,k)=>{const [bb,bs]=fit(b,36,540,1,26),y=900+k*60;add(1.9+k*0.9,tick(90,y-12,16)+tx(375,y,bb[0],bs),0.6)});
}
// ---- ढाँचा: एक बार DOM बनाओ, हर फ़्रेम में सिर्फ़ 'रेखा खिंचना' बदलो ----
const scene=document.getElementById('scene'), chrome=document.getElementById('chrome');
document.querySelectorAll('#v > rect').forEach((r,i)=>{if(i)r.style.display='none';else r.setAttribute('fill',BG)});
scene.innerHTML=els.map((e,i)=>`<g id="e${i}">${e[2]}</g>`).join('');
// विषय-चित्र के रंग हटाकर स्याही की रेखाएँ
scene.querySelectorAll('.art *').forEach(n=>{
 if(!(n instanceof SVGGeometryElement))return;
 const f=(n.getAttribute('fill')||'').toLowerCase(), solid=f===B.c2.toLowerCase()||f===(B.accent||'').toLowerCase();
 n.style.fill=f==='none'?'none':(solid?ACC:BG); n.setAttribute('fill-opacity',solid?'0.35':'1');
 n.style.stroke=INK; n.style.strokeWidth='5px'; n.style.strokeLinecap='round'; n.style.opacity='1';
});
scene.querySelectorAll('.art text').forEach(n=>n.style.fill=INK);
const parts=els.map((e,i)=>{const g=document.getElementById('e'+i);
 const strokes=[...g.querySelectorAll('path,circle,rect,ellipse,line,polyline,polygon')].map(n=>{let l=0;try{l=n.getTotalLength()}catch(_){}return [n,l]}).filter(s=>s[1]>0);
 return {g,strokes,texts:[...g.querySelectorAll('text,image')]}});
const logo=B.logo_url?`<image href="${B.logo_url}" x="24" y="30" width="60" height="60"/>`:'';
window.render=function(t){
 parts.forEach((p,i)=>{const [st,d,,bob]=els[i];const q=Math.max(0,Math.min(1,(t-st)/d));
  p.g.style.display=q>0?'':'none';
  p.strokes.forEach(([n,l])=>{if(q<1){n.style.strokeDasharray=l;n.style.strokeDashoffset=l*(1-ease(q));n.style.fillOpacity=q>0.8?'':'0'}else{n.style.strokeDasharray='';n.style.strokeDashoffset='';if(n.style.fillOpacity==='0')n.style.fillOpacity=''}});
  p.texts.forEach(n=>n.style.opacity=q);
  p.g.setAttribute('transform',bob&&q>=1?`translate(0 ${(Math.sin((t-st)*3)*4).toFixed(2)})`:'');
 });
 let s='';
 if(!outro){
  s+=`${logo}<text x="96" y="70" font-size="24" style="fill:${HEAD};font-weight:700">${B.name}</text>`;
  if(D.caps.length){let cur=D.caps[0];for(const c of D.caps){if(t>=c[0])cur=c}
   if(t>=D.caps[0][0])cur[1].slice(0,2).forEach((l,k)=>{s+=tx(360,1132+k*46,l,32,INK,400)})}
  s+=`<text x="360" y="1250" text-anchor="middle" font-size="20" style="fill:${INK};opacity:.6">${B.foot}</text>`;
 }
 s+=`<rect x="0" y="0" width="${720*Math.min(1,t/D.dur)}" height="10" fill="${ACC}"/>`;
 chrome.innerHTML=s;
};
window.__sketchReady=true;
window.render(window.__t||0);
});
window.render=function(t){window.__t=t};
"""


def inject(page: str, fonts_url: str) -> str:
    """flat2d के बने-बनाए HTML में स्केच शैली जोड़ना।"""
    css = "<style>" + FONT_FACES.replace("__F__", fonts_url) + "</style>"
    # पहला render() पुराना है; फ़ॉन्ट पहले से माँग लेते हैं ताकि नाप सही आए
    warm = "<div style=\"position:absolute;opacity:0;font-family:KL\">क A <b>ख B</b></div>"
    return page.replace("</body>", css + warm + "<script>" + JS + "</script></body>")
