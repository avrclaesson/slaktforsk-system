// Bygger webb/karta-geo.json. Kör: node scripts/kartunderlag.js <mapp med uppackade npm-paket> webb/karta-geo.json
// Paket: world-atlas@2.0.2, topojson-client@3.1.0 (i <paket>-<version>/) och sane-topojson@4.0.0 (i sane/).
const fs=require('fs'),R=process.argv[2]+'/';
const tc=require(R+'topojson-client-3.1.0/package/dist/topojson-client.js');
const J=f=>JSON.parse(fs.readFileSync(R+f));
const c10=J('world-atlas-2.0.2/package/countries-10m.json'),l110=J('world-atlas-2.0.2/package/countries-110m.json'),s=J('sane/package/dist/world_50m.json');
console.error(Object.keys(s.objects));
const nord=new Set(['752','246','578','208','233']);
const r3=n=>Math.round(n*1000)/1000;
// Douglas-Peucker
function dp(p,e){if(p.length<3)return p;const k=new Uint8Array(p.length);k[0]=k[p.length-1]=1;const st=[[0,p.length-1]];
 while(st.length){const[a,b]=st.pop();let m=0,i=-1;const co=Math.cos(p[a][1]*Math.PI/180),ax=p[a][0]*co,ay=p[a][1],dx=p[b][0]*co-ax,dy=p[b][1]-ay,L=dx*dx+dy*dy;
 for(let j=a+1;j<b;j++){const x=p[j][0]*co-ax,y=p[j][1]-ay;let t=L?Math.max(0,Math.min(1,(x*dx+y*dy)/L)):0;const d=(x-t*dx)**2+(y-t*dy)**2;if(d>m){m=d;i=j}}
 if(m>e*e){k[i]=1;st.push([a,i],[i,b])}}return p.filter((_,i)=>k[i])}
const area=r=>{let a=0;for(let i=0;i<r.length-1;i++)a+=r[i][0]*r[i+1][1]-r[i+1][0]*r[i][1];return Math.abs(a/2)};
const inb=(p,b)=>p[0]>b[0]&&p[0]<b[2]&&p[1]>b[1]&&p[1]<b[3];
const box=[3,54,33,72];
// förenkla per topologisk båge så att gränser fortsatt passar ihop
const tol=(t,e)=>{const T=t.transform;const arcs=t.arcs.map(a=>{let x=0,y=0;const q=a.map(d=>{if(T){x+=d[0];y+=d[1];return[x*T.scale[0]+T.translate[0],y*T.scale[1]+T.translate[1]]}return d.slice()});return dp(q,e).map(z=>z.map(r3))});return{...t,transform:null,arcs}};
const polys=(g,amin,b)=>{const P=g.type==='Polygon'?[g.coordinates]:g.type==='MultiPolygon'?g.coordinates:[];return P.filter(p=>p[0].length>3&&area(p[0])>amin&&(!b||p[0].some(q=>inb(q,b)))).map(p=>p.filter((r,i)=>!i||area(r)>amin))};
const t10=tol(c10,.008),out={land:[],varld:[],granser:null,sjoar:[],alvar:[]};
t10.objects.countries.geometries.filter(g=>nord.has(g.id)).forEach(g=>{out.land.push(...polys(tc.feature(t10,g).geometry,.0015,box))});
const N={type:'GeometryCollection',geometries:t10.objects.countries.geometries.filter(g=>nord.has(g.id)||g.id==='643')};
out.granser=tc.mesh(t10,N,(a,b)=>a!==b).coordinates.filter(l=>l.some(q=>inb(q,box)));
// ringar över datumlinjen vecklas ut så att de inte ritas som streck tvärs över kartan
const veckla=r=>{let o=0;return r.map((q,i)=>{if(i){const d=q[0]-r[i-1][0];if(d>180)o-=360;else if(d<-180)o+=360}return[q[0]+o,q[1]]})};
const nara=new Set(['643','428','440','616','276','826','372','528','112','804']);
const t50=tol(J('world-atlas-2.0.2/package/countries-50m.json'),.04);
const lagg=(t,g,amin)=>polys(tc.feature(t,g).geometry,0).map(p=>p.map(veckla)).filter(p=>area(p[0])>amin).forEach(p=>out.varld.push(p.map(r=>dp(r,.03).map(z=>z.map(n=>Math.round(n*100)/100))).filter(r=>r.length>3)));
t50.objects.countries.geometries.filter(g=>nara.has(g.id)).forEach(g=>lagg(t50,g,.05));
const t1=tol(l110,.15);
t1.objects.countries.geometries.filter(g=>!nord.has(g.id)&&!nara.has(g.id)&&g.id!=='010').forEach(g=>lagg(t1,g,.5));
const F=n=>{const o=s.objects[n];return o?tc.feature(s,o).features:[]};
F('lakes').forEach(f=>{out.sjoar.push(...polys(f.geometry,.008,box).map(p=>p.map(r=>dp(r,.006).map(z=>z.map(r3)))))});
F('rivers').forEach(f=>{const g=f.geometry;(g.type==='LineString'?[g.coordinates]:g.coordinates||[]).filter(l=>l.some(q=>inb(q,box))).forEach(l=>out.alvar.push(dp(l,.006).map(z=>z.map(r3))))});
fs.writeFileSync(process.argv[3],JSON.stringify(out));
console.error(Object.entries(out).map(([k,v])=>k+' '+v.length+' '+JSON.stringify(v).length));
