import test from "node:test";
import assert from "node:assert/strict";
import {discover} from "../lib/discovery.mjs";
import {createServer} from "node:http";
const body = {services: [{service_id:"s1", name:"Builder", description:"Build", url:"https://service.example", urls:["https://service.example"]}]};
test("automatically redirects reads after primary failure", async () => {
  const calls = [];
  const result = await discover("Builder", ["https://primary.example", "https://backup.example"], async url => {
    calls.push(url.hostname);
    if (url.hostname === "primary.example") throw new Error("offline");
    return new Response(JSON.stringify(body));
  });
  assert.equal(result.registry, "backup");
  assert.deepEqual(calls, ["primary.example", "backup.example"]);
});
test("rejects unsafe service URLs and tries backup", async () => {
  const result = await discover("", ["https://p.example", "https://b.example"], async url =>
    new Response(JSON.stringify(url.hostname === "p.example" ? {services:[{...body.services[0], urls:["javascript:alert(1)"]}]} : body)));
  assert.equal(result.registry, "backup");
});
test("reports complete registry outage", async () => {
  await assert.rejects(discover("", ["https://p.example"], async () => new Response("bad", {status:503})), /Both/);
});

async function listen(server, port = 0) {
  await new Promise((resolve,reject) => {server.once("error",reject);server.listen(port,"127.0.0.1",resolve);});
  return `http://127.0.0.1:${server.address().port}`;
}
async function close(server) {
  server.closeAllConnections();
  if (server.listening) await new Promise(resolve => server.close(resolve));
}
test("real HTTP registry outage and primary recovery", async () => {
  const respond=(_req,res) => {res.writeHead(200,{"Content-Type":"application/json"});res.end(JSON.stringify(body));};
  const primary=createServer(respond), backup=createServer(respond);
  const p=await listen(primary), b=await listen(backup);
  const port=primary.address().port;
  try {
    await close(primary);
    assert.equal((await discover("",[p,b])).registry,"backup");
    await listen(primary,port);
    assert.equal((await discover("",[p,b])).registry,"primary");
  } finally {await close(primary);await close(backup);}
});
test("unresponsive primary times out and backup answers", async () => {
  const primary=createServer(() => {});
  const backup=createServer((_req,res) => res.end(JSON.stringify(body)));
  const p=await listen(primary), b=await listen(backup);
  try {assert.equal((await discover("",[p,b],fetch,80)).registry,"backup");}
  finally {await close(primary);await close(backup);}
});
