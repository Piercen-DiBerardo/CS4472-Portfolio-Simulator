/** Read only from server-configured registries. Never proxy a user-provided URL. */
export async function discover(query, registries, fetcher = fetch, timeoutMs = 1200) {
  for (let index = 0; index < registries.length; index++) {
    const base = registries[index];
    try {
      const url = new URL("/api/services", base);
      url.searchParams.set("q", query.slice(0, 200));
      const response = await fetcher(url, {cache: "no-store", signal: AbortSignal.timeout(timeoutMs)});
      if (!response.ok) continue;
      const body = await response.json();
      if (!Array.isArray(body.services)) continue;
      const valid = body.services.every(service => {
        if (!/^s[1-5]$/.test(service.service_id) || typeof service.name !== "string" || typeof service.description !== "string") return false;
        const urls = service.urls ?? [service.url];
        return Array.isArray(urls) && urls.length > 0 && urls.every(value => {
          try {const u = new URL(value); return ["http:", "https:"].includes(u.protocol) && !u.username && !u.password;} catch {return false;}
        });
      });
      if (!valid) continue;
      return {services: body.services, registry: index === 0 ? "primary" : "backup", lease_ttl_seconds: body.lease_ttl_seconds};
    } catch { /* Timeout, malformed payload, or connection failure: try backup. */ }
  }
  throw new Error("Both service registries are unavailable. Please try again shortly.");
}
