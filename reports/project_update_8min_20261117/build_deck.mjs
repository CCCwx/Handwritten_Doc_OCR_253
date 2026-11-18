/** Eight-slide course update with editable charts, tables and a block diagram. */
import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';

const here=path.dirname(fileURLToPath(import.meta.url));
const root=path.resolve(here,'../..');
const build=path.join(root,'.tmp/project-update-8min');
await fs.mkdir(path.join(build,'render'),{recursive:true});
const runtime=process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES || 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1116-1220-0_26.1116.1220.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules';
process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES=runtime;
const req=createRequire(path.join(runtime,'runtime.cjs'));
const {Presentation,PresentationFile}=await import(pathToFileURL(req.resolve('@oai/artifact-tool')).href);
const skill='C:/Users/cwx/.codex/plugins/cache/openai-primary-runtime/presentations/26.1116.12020/skills/presentations';
const {applyPresentationChartFont}=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const evidence=JSON.parse(await fs.readFile(path.join(here,'evidence.json'),'utf8'));
const talk=JSON.parse(await fs.readFile(path.join(here,'talk.json'),'utf8'));
const C={ink:'#14283d',muted:'#526474',light:'#dce4eb',raw:'#798694',fixed:'#367bb5',adapt:'#159b89',ml:'#d68135',purple:'#7d69a3'};
const colors={none:C.raw,rl_fixed:C.fixed,wiener_fixed:C.purple,adaptive_tiled:C.adapt,docres_tiled:C.ml,fixed:C.fixed,stroke_aware:C.adapt,docres:C.ml};
const deck=Presentation.create({slideSize:{width:1280,height:720}});
const slides=[],records=[];
const pct=x=>(100*x).toFixed(2)+'%';
const chartValue=x=>Number(x.toPrecision(12));
function text(s,str,x,y,w,h,size=27,bold=false,color=C.ink,align='left'){
 const shape=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 shape.text=str;shape.text.insets=0;
 shape.text.style={fontFamily:'Arial',fontSize:`${size*.75}pt`,bold,color,alignment:align,verticalAlignment:'top'};
 records[slides.indexOf(s)].text.push({text:str,x,y,w,h,size});return shape;
}
function slide(title,source){
 const s=deck.slides.add();s.background.fill='#ffffff';slides.push(s);
 const plan=talk[slides.length-1];records.push({title:plan.title,speaker:plan.speaker,seconds:plan.seconds,source,text:[],tables:[],charts:[]});
 if(title)text(s,title,64,38,1152,76,44,true);
 text(s,source,64,674,1096,26,15,false,C.muted);
 text(s,String(slides.length).padStart(2,'0'),1174,674,42,26,15,false,C.muted,'right');
 s.speakerNotes.text=`Speaker: ${plan.speaker}. Segment: ${plan.seconds} seconds.\n${plan.script}\n\nSources: ${source}`;
 return s;
}
async function image(s,name,x,y,w,h){s.images.add({blob:new Uint8Array(await fs.readFile(path.join(here,'assets',name))),contentType:'image/png',fit:'contain',position:{left:x,top:y,width:w,height:h},alt:name.replace('.png','').replaceAll('-',' ')});}
function table(s,values,x,y,w,h,widths,size=25){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:w,height:h,columnWidths:widths,values});
 t.cells.block({row:0,column:0,rowCount:values.length,columnCount:values[0].length}).assign({fill:'#ffffff',textStyle:{fontFamily:'Arial',fontSize:size,color:C.ink},margins:{left:12,right:12,top:6,bottom:6}});
 t.borders.assign({style:'solid',fill:C.light,width:.7});
 t.cells.block({row:0,column:0,rowCount:1,columnCount:values[0].length}).assign({fill:'#eaf0f5',textStyle:{bold:true}});
 records[slides.indexOf(s)].tables.push(values);return t;
}
function bars(s,ids,stats,labels,x,y,w,h,max,step){
 const order=[...ids].reverse();
 const chart=s.charts.add('bar',{position:{left:x,top:y,width:w,height:h},categories:order.map(k=>labels[k]),
  series:[{name:'CER',values:order.map(k=>chartValue(stats[k].cer)),fill:C.fixed,points:order.map((k,idx)=>({idx,fill:colors[k]}))}],
  barOptions:{direction:'bar',grouping:'clustered',gapWidth:64},hasLegend:false,
  xAxis:{textStyle:{typeface:'Arial',fontSize:23,fill:C.ink},line:{fill:C.light,width:.8}},
  yAxis:{min:0,max,majorUnit:step,numberFormatCode:'0%',textStyle:{typeface:'Arial',fontSize:20,fill:C.muted},majorGridlines:{fill:'#e9eef2',width:.6}},
  dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'0.00%',textStyle:{typeface:'Arial',fontSize:23,bold:true,fill:C.ink}},chartFill:'#ffffff'});
 applyPresentationChartFont(chart,{fontFamily:'Arial'});
 records[slides.indexOf(s)].charts.push({labels:order.map(k=>labels[k]),values:order.map(k=>stats[k].cer),key:'cer'});
}

// 1. One title slide: project title, team name, team members.
{
 const s=slide('', 'ECE 253, UC San Diego. Project Update, November 17, 2026.');
 text(s,'Modular Restoration of\nSmartphone-Captured\nHandwritten Documents',64,98,1152,232,60,true);
 text(s,'For robust text recognition',64,362,1152,48,33,false,C.fixed);
 text(s,'Project Update: Deblurring and Shadow Removal',64,427,1152,45,29);
 text(s,'Team: Modular Restoration',64,516,1152,43,29,true);
 text(s,'Qianli Ma, Wuxi Chen, Charles Zhang',64,576,1152,40,29);
}
// 2. One objective slide, including overall performance metrics and a block diagram.
{
 const s=slide('Objective and Evaluation Metrics','Sources: Proposal(1).pdf and saved module protocols. Current comparisons evaluate one module at a time.');
 text(s,'Improve handwritten OCR by restoring blur and uneven illumination before a fixed recognizer.',64,139,1152,84,33);
 const labels=['Input\nphoto','Restoration\nmodule','Reviewed\nline crops','Fixed\nTrOCR','CER and\nWER'];
 const blocks=[];
 for(let i=0;i<labels.length;i++){
  const b=s.shapes.add({geometry:'rect',position:{left:64+i*238,top:257,width:200,height:102},fill:i===1?'#e7f2f0':'#f2f5f8',line:{fill:i===1?C.adapt:'#9bafbe',width:1.4}});
  b.text=labels[i];b.text.insets={left:8,right:8,top:17,bottom:10};
  b.text.style={fontFamily:'Arial',fontSize:'20pt',bold:true,color:C.ink,alignment:'center'};blocks.push(b);
  records[1].text.push({text:labels[i],x:64+i*238,y:257,w:200,h:102,size:26.6667});
  if(i<4)s.shapes.add({geometry:'rightArrow',position:{left:270+i*238,top:295,width:26,height:24},fill:'#839aaa',line:{fill:'none',width:0}});
 }
 text(s,'Primary: CER and WER',64,411,550,41,29,true,C.fixed);
 text(s,'Character / word edit errors divided\nby reference counts. Lower is better.',64,468,550,83,27);
 text(s,'Secondary: PSNR and SSIM',666,411,550,41,29,true,C.fixed);
 text(s,'Image quality on aligned synthetic pairs.\nUnregistered shadow photos have no\npixel-quality score.',666,468,550,113,27);
 text(s,'Compare original inputs, fixed classical methods, adapted methods and pretrained DocRes.',64,615,1152,40,25);
}
// 3. One artifact slide: blur, its system impact, and proposed methods.
{
 const s=slide('Artifact 1: Blur','Sources: own p03 crops and deblurring methods. RL: Richardson-Lucy. TV: total variation.');
 text(s,'Clear reference',64,149,472,38,28,true);
 await image(s,'dataset-clear.png',64,199,472,158);
 text(s,'Defocused capture',64,408,472,38,28,true);
 await image(s,'deblur-none.png',64,458,472,158);
 text(s,'Why recognition fails',596,149,620,41,31,true,C.fixed);
 text(s,'Fine strokes merge and gaps close.\nWrong blur kernels can cause ringing\nand amplify noise.',596,207,620,113,28);
 text(s,'Methods',596,350,620,41,31,true,C.fixed);
 text(s,'Conventional: Richardson-Lucy (RL)\nand Wiener deconvolution.',596,408,620,79,27);
 text(s,'Proposed: estimate the blur kernel, then\nuse RL, TV, stopping and local tiles.',596,498,620,84,27);
 text(s,'AI: pretrained DocRes deblurring.',596,600,620,37,27);
}
// 4. One artifact slide: shadow, its system impact, and proposed methods.
{
 const s=slide('Artifact 2: Shadow','Sources: own p08 deep-shadow crops and shadow_removal/api.py. Models run with fixed pretrained weights.');
 text(s,'Real shadow capture',64,149,472,38,28,true);
 await image(s,'shadow_gain-none.png',64,199,472,158);
 text(s,'Fixed-window normalization',64,408,472,38,28,true);
 await image(s,'shadow_gain-fixed.png',64,458,472,158);
 text(s,'Why recognition fails',596,149,620,41,31,true,C.fixed);
 text(s,'Uneven light reduces text contrast.\nHard shadow edges can look like ink.\nExcessive correction can harm OCR.',596,207,620,113,28);
 text(s,'Methods',596,350,620,41,31,true,C.fixed);
 text(s,'Conventional: close and smooth the\nbackground, then normalize the paper.',596,408,620,79,27);
 text(s,'Proposed: stroke-based window, text\nmask / interpolation, RGB correction.',596,498,620,84,27);
 text(s,'AI: pretrained DocRes deshadowing.',596,600,620,37,27);
}
// 5. One dataset slide, covering existing datasets and collected / future own data.
{
 const s=slide('Dataset','Sources: audited capture records. HCCD / IAM benchmark evaluation remains pending.');
 table(s,[['Collected data','Pages','Real photos','Synthetic'],
  ['Deblur pilot','p01-p03 (3)','21','18'],
  ['Camera shadow pilot','Same p01-p03','12','21'],
  ['Phone shadow extension','p06-p09 (4)','14 main','28']],64,151,1152,215,[372,272,260,248],25);
 text(s,'7 unique handwritten pages. Repeated captures are not independent pages.',64,394,1152,44,29,true);
 text(s,'Existing datasets planned: HCCD for photographed handwriting and IAM for clean handwritten lines. No benchmark results yet.',64,466,1152,78,27);
 text(s,'Next collection: more writers and independent pages, confirmed devices, pencil writing and mixed artifacts.',64,561,1152,76,27);
 text(s,'Split by page before generating variants. Our data develops parameters, without neural-network training.',64,638,1152,30,22,false,C.muted);
}
// 6. One preliminary-results slide for blur.
{
 const s=slide('Preliminary Results: Blur','Source: saved deblur real test metrics. One independent test page, 6 blurred photos, 2436 reference characters.');
 const stats=evidence.deblur.real;
 const labels={none:'Original',rl_fixed:'Fixed RL',wiener_fixed:'Wiener',adaptive_tiled:'Tiled adaptive RL',docres_tiled:'DocRes'};
 const ids=Object.keys(labels);
 text(s,'Character error rate, lower is better',64,145,760,40,28,true);
 bars(s,ids,stats,labels,58,197,764,355,.5,.1);
 table(s,[['Method','WER'],...ids.map(id=>[labels[id],pct(stats[id].wer)])],850,197,366,350,[245,121],24);
 text(s,'Tiled adaptive RL beats fixed RL by 4.93 percentage points in CER.',64,589,1152,40,28);
 text(s,'TV and stopping do not consistently help. One page cannot establish broad generalization.',64,635,1152,31,23,false,C.muted);
}
// 7. One preliminary-results slide for shadow, with the phone extension as primary evidence.
{
 const s=slide('Preliminary Results: Shadow','Sources: saved shadow metrics. Phone: 2 test pages / 6 photos. Camera: 1 page / 3 photos. Separate calibrations.');
 const stats=evidence.shadow.extension.real_shadow;
 const labels={none:'Original',fixed:'Fixed window',stroke_aware:'Stroke-aware',docres:'DocRes'};
 text(s,'Phone extension: overall CER',64,145,670,40,28,true);
 bars(s,Object.keys(labels),stats,labels,42,200,678,320,.035,.01);
 text(s,'Phone conditions: CER',756,145,460,40,28,true);
 const conditions=evidence.shadow.conditions;
 table(s,[['Condition','Original','Fixed'],
  ['Soft',pct(conditions.shadow_soft.none.cer),pct(conditions.shadow_soft.fixed.cer)],
  ['Ordinary hard',pct(conditions.shadow_hard.none.cer),pct(conditions.shadow_hard.fixed.cer)],
  ['Deep hard',pct(conditions.shadow_hard_dark.none.cer),pct(conditions.shadow_hard_dark.fixed.cer)]],756,207,460,254,[212,124,124],24);
 text(s,'Fixed normalization helps deep shadows but can harm ordinary hard shadows.\nThe full adaptation does not beat the fixed baseline overall.',64,553,1152,74,28);
 text(s,'Camera pilot CER: original 8.05%, fixed 1.15%, full 1.23%, DocRes 0.90%.',64,637,1152,29,22,false,C.muted);
}
// 8. One next-step slide, without appendices.
{
 const s=slide('Next Steps','Team preparation: attend the full session and confirm presentation order. Deadline supplied by course instructions.');
 text(s,'1. Broader validation',64,153,1152,47,34,true,C.fixed);
 text(s,'Evaluate HCCD / IAM and collect more independent handwritten pages.',64,214,1152,53,30);
 text(s,'2. Method and system completion',64,318,1152,47,34,true,C.fixed);
 text(s,'Revisit blur regularization and shadow-window transfer. Add geometry,\nthen compare module order and adaptive routing.',64,379,1152,93,30);
 text(s,'3. Rehearsal and submission',64,522,1152,47,34,true,C.fixed);
 text(s,'All members rehearse for 8:00 (target 7:45-8:15).\nUpload by midnight on November 20, 2026.',64,583,1152,81,29);
}

if(slides.length!==8 || talk.reduce((n,r)=>n+r.seconds,0)!==480)throw new Error('Incorrect slide count or timing');
await fs.writeFile(path.join(build,'slides.json'),JSON.stringify(records,null,2));
await (await PresentationFile.exportPptx(deck)).save(path.join(build,'candidate.pptx'));
for(let i=0;i<slides.length;i++){
 await fs.writeFile(path.join(build,'render',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await (await deck.export({slide:slides[i],format:'png',scale:2})).arrayBuffer()));
 await fs.writeFile(path.join(build,`layout-${i+1}.json`),new Uint8Array(await (await deck.export({slide:slides[i],format:'layout'})).arrayBuffer()));
}
console.log(JSON.stringify({slides:slides.length,planned_seconds:480,team_name:'Modular Restoration',speakers:[...new Set(talk.map(r=>r.speaker))]}));
