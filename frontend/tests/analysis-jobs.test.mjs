import test from "node:test";
import assert from "node:assert/strict";
import {durableAnalysis,pendingAnalysis} from "../lib/analysis-jobs.mjs";

const id="a".repeat(32), response={service_id:"s2",result:{final_value:101},dataset:{sha256:"test"}};
const json=(value,status=200)=>new Response(JSON.stringify(value),{status});
function memory(){const values=new Map();return {getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};}

test("submit, poll and clear a completed private receipt",async()=>{
  const storage=memory(),calls=[],statuses=[];
  const states=[json({job_id:id,status:"queued"},202),json({status:"running"}),json({status:"completed",response})];
  const result=await durableAnalysis("s2",{portfolio:{}},["https://s2.example"],{storage,pollMs:0,
    onStatus:message=>statuses.push(message),fetcher:async(url,options)=>{calls.push({url,options});return states.shift();}});
  assert.deepEqual(result,response);
  assert.equal(calls[0].options.method,"POST");assert.equal(calls[1].options.method,"GET");
  assert.match(calls[0].options.headers["X-Job-Token"],/^[a-f0-9]{64}$/);
  assert.ok(statuses.some(s=>s.includes("queued"))&&statuses.some(s=>s.includes("Calculating")));
  assert.equal(pendingAnalysis("s2",storage),null);
});

test("lost POST reply survives an aborted page and resubmits with the same identity",async()=>{
  const storage=memory(),controller=new AbortController();let firstHeaders;
  await assert.rejects(durableAnalysis("s2",{portfolio:{capital:100}},["https://s2.example"],{storage,signal:controller.signal,
    fetcher:async(_url,options)=>{firstHeaders=options.headers;controller.abort();throw new Error("reply lost");}}),{name:"AbortError"});
  const saved=pendingAnalysis("s2",storage);assert.ok(saved&&!saved.job_id);
  let count=0;
  const result=await durableAnalysis("s2",undefined,["https://s2.example"],{storage,pollMs:0,fetcher:async(_url,options)=>{
    assert.equal(options.headers["Idempotency-Key"],firstHeaders["Idempotency-Key"]);
    assert.equal(options.headers["X-Job-Token"],firstHeaders["X-Job-Token"]);
    return ++count===1?json({job_id:id,status:"queued"},202):json({status:"completed",response});
  }});
  assert.deepEqual(result,response);
});

test("saved receipt resumes polling without submitting duplicate work",async()=>{
  const storage=memory(),controller=new AbortController();let count=0;
  await assert.rejects(durableAnalysis("s2",{},["https://s2.example"],{storage,pollMs:0,signal:controller.signal,fetcher:async()=>{
    if(++count===1)return json({job_id:id,status:"queued"},202);
    controller.abort();throw new Error("page reload");
  }}),{name:"AbortError"});
  assert.equal(pendingAnalysis("s2",storage).job_id,id);
  const result=await durableAnalysis("s2",undefined,["https://s2.example"],{storage,fetcher:async(url,options)=>{
    assert.equal(options.method,"GET");assert.ok(url.endsWith(id));return json({status:"completed",response});
  }});
  assert.deepEqual(result,response);
});

test("a failed replica does not discard a receipt available at another replica",async()=>{
  const storage=memory();let backupCount=0;
  const result=await durableAnalysis("s2",{},["https://first.example","https://second.example"],{storage,pollMs:0,fetcher:async url=>{
    if(url.startsWith("https://first"))return json({error:{message:"offline"}},503);
    return ++backupCount===1?json({job_id:id,status:"queued"},202):json({status:"completed",response});
  }});
  assert.deepEqual(result,response);
});

test("validation errors retain their original fields and release the pending receipt",async()=>{
  const storage=memory();let count=0;
  await assert.rejects(durableAnalysis("s2",{},["https://s2.example"],{storage,pollMs:0,fetcher:async()=>++count===1?
    json({job_id:id,status:"queued"},202):json({status:"failed",response_status:422,response:{error:{message:"Fix allocations",fields:[{field:"weights",message:"Total must be 100%"}]}}})}),error=>{
    assert.equal(error.message,"Fix allocations");assert.equal(error.fields[0].field,"weights");return true;
  });
  assert.equal(pendingAnalysis("s2",storage),null);
});

test("session storage failure prevents submission of unrecoverable work",async()=>{
  let called=false;
  await assert.rejects(durableAnalysis("s2",{},["https://s2.example"],{storage:{setItem(){throw new Error("blocked");}},fetcher:async()=>{called=true;}}),/blocked/);
  assert.equal(called,false);
});
