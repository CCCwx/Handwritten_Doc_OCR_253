import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');
export async function materialize({planFile='/private/tmp/ece253-v9-materialization-plan.json',destination='/private/tmp/ece253-v9-final-study',proofFile='/private/tmp/ece253-v9-final-materialization-proof.json',concurrency=4,onProgress=()=>{}}={}) {
 const raw=await fs.readFile(planFile),plan=JSON.parse(raw),planHash=digest(raw),target=path.resolve(destination),journal=proofFile+'.jsonl';
 if(plan.status!=='planned_not_materialized'||plan.files.length!==3091)throw Error('Unexpected original inventory');
 await fs.mkdir(target,{recursive:true});
 const safe=rel=>{const p=path.resolve(target,rel);if(!p.startsWith(target+path.sep)||path.isAbsolute(rel)||rel.split('/').includes('..'))throw Error('Unsafe relative path');return p;};
 const prior=new Map();
 try {for(const line of (await fs.readFile(journal,'utf8')).trim().split('\n'))if(line){const r=JSON.parse(line);if(r.materialization_plan_sha256!==planHash)throw Error('Journal from another plan');prior.set(r.path,r);}}
 catch(e){if(e.code!=='ENOENT')throw e;}
 const completed=new Map(),started=new Date().toISOString();let position=0,writeQueue=Promise.resolve();
 const proof=()=>({status:completed.size===plan.files.length?'completed':'in_progress',source_study:plan.source_study,destination_study:target,materialization_plan_sha256:planHash,started_utc:started,updated_utc:new Date().toISOString(),file_count:plan.files.length,completed_files:completed.size,source_kind_counts:plan.source_kind_counts,exact_RGB_shape_aliases:plan.exact_RGB_shape_aliases,encoded_identity_for_RGB_aliases_not_claimed:true,no_algorithms_or_OCR_called:true,files:plan.files.filter(e=>completed.has(e.relative_path)).map(e=>completed.get(e.relative_path))});
 const save=async()=>{const temp=proofFile+'.tmp';await fs.writeFile(temp,JSON.stringify(proof(),null,2)+'\n');await fs.rename(temp,proofFile);};
 const record=async value=>{completed.set(value.path,value);writeQueue=writeQueue.then(async()=>{await fs.appendFile(journal,JSON.stringify(value)+'\n');if(completed.size%32===0||completed.size===plan.files.length){await save();onProgress({completed:completed.size,total:plan.files.length});}});await writeQueue;};
 await save();
 async function worker(){while(position<plan.files.length){const entry=plan.files[position++],dest=safe(entry.relative_path);let bytes,actual=entry.selected_source,reused=false;
  const old=prior.get(entry.relative_path);
  if(old){try {bytes=await fs.readFile(dest);if(digest(bytes)===old.sha256&&(!entry.expected_sha256||old.sha256===entry.expected_sha256)){completed.set(old.path,old);reused=true;}}catch(e){if(e.code!=='ENOENT')throw e;}}
  if(reused)continue;
  if(!entry.expected_sha256&&actual!==entry.declared_study_source)throw Error('Unproved original-byte source');
  bytes=await fs.readFile(actual);let h=digest(bytes);
  if(entry.expected_sha256&&h!==entry.expected_sha256){if(entry.identity_level==='exact_RGB_shape_alias')throw Error('RGB alias changed: '+entry.relative_path);actual=entry.declared_study_source;bytes=await fs.readFile(actual);h=digest(bytes);if(h!==entry.expected_sha256)throw Error('Encoded identity mismatch: '+entry.relative_path);}
  await fs.mkdir(path.dirname(dest),{recursive:true});await fs.writeFile(dest,bytes);
  if(digest(await fs.readFile(dest))!==h)throw Error('Destination copy mismatch: '+entry.relative_path);
  await record({path:entry.relative_path,actual_source:actual,bytes:bytes.length,sha256:h,identity_level:entry.identity_level,expected_rgb_key:entry.expected_rgb_key,reviewed_original_encoded_sha256:entry.reviewed_original_encoded_sha256,encoded_equal_to_reviewed_original:entry.reviewed_original_encoded_sha256?h===entry.reviewed_original_encoded_sha256:null,materialization_plan_sha256:planHash});
 }}
 await Promise.all(Array.from({length:concurrency},worker));await writeQueue;if(completed.size!==plan.files.length)throw Error('Incomplete materialization');await save();return proof();
}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href){const result=await materialize({onProgress:x=>console.log(JSON.stringify(x))});console.log(JSON.stringify({status:result.status,files:result.completed_files,proof:'/private/tmp/ece253-v9-final-materialization-proof.json'}));}
