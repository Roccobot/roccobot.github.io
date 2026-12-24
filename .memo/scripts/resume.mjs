/* Builds the public résumé, one A4 page per language, from the texts below.
   Usage, from a scratch folder: node resume.mjs <index.html of the hub> <path of playwright-core> <headless shell binary>
   The two PDFs go to cv/ of the hub.
   The letters and the portrait are read from the page, so they always match it. */
import fs from 'node:fs'; import {createRequire} from 'node:module';
const [,,PAGE,PW,EXE]=process.argv,{chromium}=createRequire(import.meta.url)(PW);
const src=fs.readFileSync(PAGE,'utf8'),cut=(a,b)=>{const i=src.indexOf(a),j=src.indexOf(b,i);if(i<0||j<0)throw Error(a);return src.slice(i,j);};
const shapes=cut('/* ---------- shapes','/* ---------- the opening'),letters=cut('const R=x=>','function nameScene');
const face=cut('<svg class="face"','</svg>')+'</svg>';
const T={
it:{file:'Rocco-Casadei-CV-it.pdf',title:"Rocco 'Roccobot' Casadei, curriculum",
 lead:'Progetto app, fotografo posti lontani e so come arrivarci.',
 areas:["Prodotti digitali con l'AI",'Fotografia e video','Consulenza di viaggio'],
 h:{contact:'Contatti',edu:'Formazione',lang:'Lingue',awards:'Riconoscimenti',profile:'Profilo',exp:'Esperienza',travel:'Viaggi e fotografia',skills:'Competenze'},
 profile:"Sono un umanista che ama la logica e la tecnologia. Progetto app e siti con agenti AI, e sono lo human in the loop: definisco la visione, stabilisco gli obiettivi e guido ogni fase. Come un regista, non mi fermo finché estetica, funzionalità ed esperienza d'uso non corrispondono esattamente a ciò che ho immaginato. Sono aperto a proposte.",
 edu:[['Scienze e tecnologie informatiche','Laurea, Università di Bologna, sede di Cesena'],['Regia e sceneggiatura','Diploma, Accademia Nazionale del Cinema, Bologna'],['Project management','Attestato di competenza']],
 lang:[['Italiano','madrelingua'],['Inglese','C1'],['Spagnolo e francese','comprensione'],['Giapponese','hiragana e katakana']],
 awards:[['Maratona fotografica di Faenza',"2013, primo posto nel tema 'Divertimento'"],['Riccione Stream','2012, secondo posto fra i video brevi']],
 skills:[['Prodotto','interfacce, UX, direzione di agenti AI, automazioni, gestione di progetti'],['Testi','copywriting in italiano e inglese, localizzazione da oltre dieci anni in team open source'],['Immagine e suono','grafica, fotoritocco, montaggio, animazione, audio design; tutte le app creative di Adobe'],['Informatica',"sistemi desktop, mobile e infrastruttura"]],
 exp:[['2026-oggi',"Prodotti digitali con l'AI",'In proprio',"Dall'idea alla pubblicazione: interfaccia, testi, prove, rilasci. Dirigo gli agenti delle principali piattaforme sugli stessi progetti, da una bacheca unica.",
   [['AIV','guarda, ritocca e ordina le immagini su Android. In 28 lingue, su Google Play.'],['Aomidori','lettore di libri, fumetti e documenti per Mac e Android. Sul Mac App Store.'],['Difform','confronta file di testo e cartelle sul Mac.'],['Nami','sfoglia e riordina immagini e video sul Mac. Open source, nata da FlowVision.']]],
  ['2021-oggi','Account manager, UX e AI specialist','Azienda italiana',"Rapporti con i partner esteri: richieste, controllo dei lavori, prove sui risultati. Gestione di prodotti digitali, contenuti e automazioni con l'AI, riorganizzazione dell'assistenza clienti."],
  ['2007-2021','Copywriter, video editor e animation designer','Stessa azienda',"Testi per campagne, video dall'ideazione al montaggio, animazioni, campagne fotografiche, articoli e manuali."],
  ['2018','Regista e video editor','Comune della Riviera romagnola','Video per la promozione turistica, proiettati alle fiere di settore.'],
  ['2017-2019','Fotografo e travel blogger','In proprio','Collaborazioni con marchi di prodotti per la fotografia e i viaggi, vendita di foto stock.'],
  ['2014','Regista e operatore','Artigianato in pelle','Spot per prodotti fatti a mano in Italia.'],
  ['2011-2014','Graphic designer, copywriter e direttore creativo','Discografia',"Responsabilità creativa e organizzazione di eventi dal vivo per un'etichetta indipendente."]],
 travel:["74 tra Paesi e territori visitati, compresi Svalbard, Transnistria e Tristan da Cunha. Nel 2018 un viaggio attraverso due oceani: Santiago del Cile, Isola di Pasqua, Ushuaia, isole subantartiche, Città del Capo.","Organizzo itinerari e logistica anche per altre persone, con mini-guide scritte da me. Fotografo viaggi, ritratti, eventi e strada: gli album sono su roccobot.me."]},
en:{file:'Rocco-Casadei-CV-en.pdf',title:"Rocco 'Roccobot' Casadei, résumé",
 lead:'I design apps, photograph faraway places and know how to get there.',
 areas:['Digital products with AI','Photography and video','Travel consulting'],
 h:{contact:'Contact',edu:'Education',lang:'Languages',awards:'Awards',profile:'Profile',exp:'Experience',travel:'Travel and photography',skills:'Skills'},
 profile:"I'm a humanist who loves logic and technology. I design apps and websites with AI agents, and I'm the human in the loop: I define the vision, set the goals and guide every phase. Like a film director, I don't stop until look, functionality and user experience match exactly what I imagined. I'm open to offers.",
 edu:[['Computer Science and Technology','Degree, University of Bologna, Cesena campus'],['Film directing and screenwriting','Diploma, National Cinema Academy of Bologna'],['Project management','Certificate of competence']],
 lang:[['Italian','native'],['English','C1'],['Spanish and French','comprehension'],['Japanese','reads hiragana and katakana']],
 awards:[['Faenza Photo Marathon',"2013, first place in the 'Entertainment' theme"],['Riccione Stream','2012, second place among short videos']],
 skills:[['Product','interfaces, UX, directing AI agents, automation, project management'],['Copy','copywriting in Italian and English, over ten years of localization in open source teams'],['Image and sound','graphics, retouching, editing, animation, audio design; all the Adobe creative apps'],['Computing','desktop, mobile and infrastructure']],
 exp:[['2026-present','Digital products with AI','Independent',"From the idea to the release: interface, copy, testing, publishing. I direct agents from the main platforms on the same projects, from a single board.",
   [['AIV','views, retouches and organizes images on Android. In 28 languages, on Google Play.'],['Aomidori','a reader of books, comics and documents for Mac and Android. On the Mac App Store.'],['Difform','compares text files and folders on the Mac.'],['Nami','browses and organizes images and videos on the Mac. Open source, built on FlowVision.']]],
  ['2021-present','Account manager, UX and AI specialist','Italian company','Relations with partners abroad: requests, work reviews, testing of the results. Management of digital products, AI content and automation, reorganization of customer support.'],
  ['2007-2021','Copywriter, video editor and animation designer','Same company','Campaign copy, videos from concept to editing, animations, photo campaigns, articles and manuals.'],
  ['2018','Director and video editor','Seaside town on the Adriatic','Videos promoting local tourism, shown at trade fairs.'],
  ['2017-2019','Photographer and travel blogger','Independent','Collaborations with photo and travel product brands, stock photo sales.'],
  ['2014','Director and camera operator','Leather craftsmanship','Ads for products handmade in Italy.'],
  ['2011-2014','Graphic designer, copywriter and creative director','Music label','Creative lead and organization of live events for an independent label.']],
 travel:["74 countries and territories visited, including Svalbard, Transnistria and Tristan da Cunha. In 2018, one trip across two oceans: Santiago de Chile, Easter Island, Ushuaia, the sub-Antarctic islands, Cape Town.","For other people I plan itineraries and logistics, with mini-guides I write myself. I photograph travel, portraits, events and streets: the albums are on roccobot.me."]}};
const LINK={AIV:'https://roccobot.github.io/AIV/',Aomidori:'https://roccobot.github.io/Aomidori/',Difform:'https://roccobot.github.io/Difform/',Nami:'https://roccobot.github.io/Nami/'};
const CONT=[['roccobot@duck.com','mailto:roccobot@duck.com'],['roccobot.me','https://www.roccobot.me/'],['t.me/roccobot','https://t.me/roccobot'],['instagram.com/roccobot','https://instagram.com/roccobot'],['github.com/Roccobot','https://github.com/Roccobot']];
const KEEP=['Sono aperto a proposte.',"I'm open to offers.",'Mac App Store','Google Play','open source','Open source','sub-Antarctic','Isola di Pasqua','Easter Island','Città del Capo','Cape Town','nata da FlowVision'];
const t=s=>KEEP.reduce((x,k)=>x.replaceAll(k,k.replaceAll(' ','\u00a0').replaceAll('-','\u2011')),s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/(^|[\s(])([\p{L}']{1,2}) (?=\S)/gu,'$1$2\u00a0').replace(/(^|[\s(\u00a0])([\p{L}']{1,2}) (?=\S)/gu,'$1$2\u00a0').replace(/(\d) (?=\p{L})/gu,'$1\u00a0');
const dl=l=>l.map(([a,b])=>`<p><b>${t(a)}</b><br>${t(b)}</p>`).join('');
const html=(k,d)=>`<!doctype html><html lang="${k}"><head><meta charset="utf-8"><title>${d.title}</title><meta name="author" content="Rocco Casadei">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..900&display=block"><style>
@page{size:210mm 297mm;margin:0}*{box-sizing:border-box;margin:0;padding:0}
body{width:210mm;height:297mm;font:400 8.5pt/1.4 Archivo;color:#151b1a;background:#fcfbf8;display:flex;flex-direction:column;-webkit-print-color-adjust:exact}
a{color:inherit;text-decoration:none}
/* the full name leads, as large as the line allows; the nickname signs it below, in its own letters */
header{background:#43b59e;color:#0b2420;padding:11mm 14mm 10mm;display:flex;align-items:center;gap:8mm}
.face{width:41mm;height:41mm;flex:none}
h1{font-size:50pt;font-weight:800;font-stretch:104%;letter-spacing:-.045em;line-height:.9;white-space:nowrap;margin-left:-.04em}
header svg#w{display:block;width:58mm;margin:4.2mm 0 5mm}
header p{font-size:13pt;line-height:1.2;font-weight:600;letter-spacing:-.015em;text-wrap:balance}
header ul{list-style:none;display:flex;gap:6mm;margin-top:1.8mm;font-weight:600;font-size:9pt}
main{flex:1;display:grid;grid-template-columns:54mm 1fr;gap:8mm;padding:7mm 14mm 8mm}
main p,main li{text-wrap:pretty}
h2{font-size:11.5pt;font-weight:700;letter-spacing:-.015em;line-height:1.1;color:#00727b;margin-bottom:1.6mm}
section+section{margin-top:4.4mm}aside p+p{margin-top:1mm}aside b{font-weight:650}
.x{display:grid;grid-template-columns:20.5mm 1fr;margin-top:2.5mm}.x:first-of-type{margin-top:0}.x>span{color:#c23a26;font-weight:650;font-variant-numeric:tabular-nums}
.x h3{font-size:9.4pt;font-weight:700;line-height:1.35;letter-spacing:-.005em}.x h3 i{font-style:normal;font-weight:400;color:#5b6360}
.x ul{list-style:none;margin-top:.8mm}.x li a{font-weight:700;color:#00727b}
#v p+p{margin-top:1.2mm}
</style></head><body><header>${face}<div><h1>Rocco Casadei</h1><svg id="w" role="img" aria-label="Roccobot"></svg><p>${t(d.lead)}</p><ul>${d.areas.map(x=>`<li>${t(x)}</li>`).join('')}</ul></div></header>
<main><aside><section><h2>${d.h.contact}</h2>${CONT.map(([a,u])=>`<div><a href="${u}">${a}</a></div>`).join('')}</section>
<section><h2>${d.h.edu}</h2>${dl(d.edu)}</section><section><h2>${d.h.lang}</h2>${d.lang.map(([a,b])=>`<div><b>${t(a)}</b>: ${t(b)}</div>`).join('')}</section>
<section><h2>${d.h.skills}</h2>${dl(d.skills)}</section><section><h2>${d.h.awards}</h2>${dl(d.awards)}</section></aside>
<div><section><h2>${d.h.profile}</h2><p>${t(d.profile)}</p></section><section><h2>${d.h.exp}</h2>${d.exp.map(([y,r,w,p,l])=>`<div class="x"><span>${y}</span><div><h3>${t(r)}<i> · ${t(w)}</i></h3><p>${t(p)}</p>${l?`<ul>${l.map(([n,s])=>`<li><a href="${LINK[n]}">${n}</a>: ${t(s)}</li>`).join('')}</ul>`:''}</div></div>`).join('')}</section>
<section id="v"><h2>${d.h.travel}</h2>${d.travel.map(x=>`<p>${t(x)}</p>`).join('')}</section></div></main>
<script>${shapes}
${letters}
const col={ink:'#0b2420',a:'#fcfbf8',b:'#ff5f4a',c:'#00727b'},s=document.getElementById('w'),set={...R(0),O1:O(226,'b'),C1:C(530),C2:C(816),O2:O(1106,'a'),...B(1416),O3:O(1642,'c'),...T(1940)};
set.C1.s+=0;s.setAttribute('viewBox','0 -142 2170 284');
for(const n in set){const S=set[n],p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('transform','translate('+S.x+' '+S.y+')');if(S.R!=null){p.setAttribute('d',arcPath(S));p.setAttribute('fill','none');p.setAttribute('stroke',col[S.f]);p.setAttribute('stroke-width',S.sw);}else{p.setAttribute('d',quadPath(S));p.setAttribute('fill',col[S.f]);}s.append(p);}
</script></body></html>`;
const b=await chromium.launch({executablePath:EXE});
for(const k of ['it','en']){const p=await b.newPage({viewport:{width:794,height:1123}});p.on('pageerror',e=>console.log('ERR',e.message));fs.writeFileSync(k+'.html',html(k,T[k]));
 await p.goto('file://'+process.cwd()+'/'+k+'.html',{waitUntil:'networkidle'});await p.evaluate(()=>document.fonts.ready);
 console.log(k,await p.evaluate(()=>{const m=document.querySelector('main').getBoundingClientRect();const bot=[...document.querySelectorAll('aside,main>div')].map(e=>Math.round(e.lastElementChild.getBoundingClientRect().bottom));
  /* last lines made of one short word */
  const lone=[];document.querySelectorAll('main p,main li,main h3,header p,main div>a').forEach(e=>{const r=document.createRange(),w=document.createTreeWalker(e,4),L=new Map();let n;while(n=w.nextNode())for(let i=0;i<n.length;i++){r.setStart(n,i);r.setEnd(n,i+1);const q=r.getClientRects()[0];if(!q||!q.width)continue;const y=Math.round(q.bottom/4);L.set(y,(L.get(y)||'')+n.data[i]);}const v=[...L.values()];if(v.length>1&&v.at(-1).trim().length<10)lone.push(v.at(-1));v.slice(0,-1).forEach(x=>{const z=x.trim().split(/\s/).at(-1);if(z.length<3)lone.push('fine riga: '+x.slice(-20));});});
  return JSON.stringify({page:innerHeight,main:Math.round(m.bottom),bot,font:document.fonts.check('700 12px Archivo'),lone});}));
 await p.pdf({path:T[k].file,preferCSSPageSize:true,printBackground:true,tagged:true});}
await b.close();
