/** Recover a read-only analysis after lost replies, service restarts, or page reloads. */
const storageKey = service => `portfolio-lab.pending.${service}`;

export function pendingAnalysis(service, storage = sessionStorage) {
  const raw = storage.getItem(storageKey(service));
  if (!raw) return null;
  try {
    const value = JSON.parse(raw);
    if (value.service !== service || !/^[a-f0-9]{64}$/.test(value.token) || !/^[a-f0-9-]{36}$/.test(value.key) ||
        (value.job_id && !/^[a-f0-9]{32}$/.test(value.job_id)) || !value.body || typeof value.body !== "object") throw new Error();
    return value;
  } catch {
    storage.removeItem(storageKey(service));
    return null;
  }
}

function responseError(body, status) {
  const error = new Error(body?.error?.message ?? "The analysis request could not be completed.");
  error.fields = body?.error?.fields ?? [];
  error.status = status;
  return error;
}

function abortError() { return new DOMException("Analysis monitoring paused.", "AbortError"); }

async function pause(ms, signal) {
  if (signal?.aborted) throw abortError();
  await new Promise((resolve,reject) => {
    const cancel = () => {clearTimeout(timer); reject(abortError());};
    const timer = setTimeout(() => {signal?.removeEventListener("abort",cancel);resolve();},ms);
    signal?.addEventListener("abort",cancel,{once:true});
  });
}

/** @param {{storage?: Storage, fetcher?: typeof fetch, signal?: AbortSignal, onStatus?: (message: string) => void, timeoutMs?: number, pollMs?: number}} options */
export async function durableAnalysis(service, body, urls, options = {}) {
  const {storage = sessionStorage, fetcher = fetch, signal, onStatus = () => {}, timeoutMs = 120000, pollMs = 150} = options;
  let pending;
  if (body !== undefined) {
    const bytes = crypto.getRandomValues(new Uint8Array(32));
    pending = {service, key:crypto.randomUUID(), token:Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join(""),body};
    // Persist credentials before submission so a lost POST reply is recoverable.
    storage.setItem(storageKey(service),JSON.stringify(pending));
  } else {
    pending = pendingAnalysis(service,storage);
    if (!pending) return null;
  }
  const save = () => storage.setItem(storageKey(service),JSON.stringify(pending));
  const clear = () => {
    if (pendingAnalysis(service,storage)?.key === pending.key) storage.removeItem(storageKey(service));
  };
  const deadline = Date.now()+timeoutMs;
  const endpoints = [...new Set(urls.map(url=>url.replace(/\/$/,"")))];
  while (Date.now()<deadline) {
    if (signal?.aborted) throw abortError();
    let transient = true;
    for (const endpoint of endpoints) {
      const controller = new AbortController();
      const cancel = () => controller.abort();
      signal?.addEventListener("abort",cancel,{once:true});
      const timer = setTimeout(cancel,Math.min(5000,Math.max(1,deadline-Date.now())));
      try {
        const path = pending.job_id ? `/api/jobs/${pending.job_id}` : "/api/jobs";
        const headers = {"Content-Type":"application/json","X-Job-Token":pending.token,"Idempotency-Key":pending.key};
        const response = await fetcher(endpoint+path,{method:pending.job_id?"GET":"POST",headers,
          body:pending.job_id?undefined:JSON.stringify(pending.body),cache:"no-store",signal:controller.signal});
        const value = await response.json();
        if (!response.ok) {
          if ([502,503,504].includes(response.status)) continue;
          if (response.status===404 && pending.job_id && endpoints.length>1) continue;
          const error = responseError(value,response.status); clear(); throw error;
        }
        transient = false;
        if (!pending.job_id) {
          if (!/^[a-f0-9]{32}$/.test(value.job_id)) throw new Error("Invalid analysis receipt.");
          pending.job_id = value.job_id; save();
        } else if (value.status==="completed") {
          if (!value.response || value.response.service_id!==service) throw new Error("Invalid analysis result.");
          clear(); return value.response;
        } else if (value.status==="failed") {
          const error=responseError(value.response,value.response_status);clear();throw error;
        }
        onStatus(value.status==="running"?"Calculating your analysis…":"Your analysis is queued…");
        break;
      } catch (error) {
        if (signal?.aborted) throw abortError();
        if (error.status) throw error;
        // Network loss or malformed replies do not discard the private receipt.
      } finally {
        clearTimeout(timer);signal?.removeEventListener("abort",cancel);
      }
    }
    if (transient) onStatus("Waiting for the service to recover. Your analysis is saved.");
    await pause(transient?1000:pollMs,signal);
  }
  throw new Error("Your analysis is saved, but the service has not recovered yet. Return to this view or refresh to resume checking it.");
}
