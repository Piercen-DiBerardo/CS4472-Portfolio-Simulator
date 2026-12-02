import { NextRequest, NextResponse } from "next/server";
import { discover } from "@/lib/discovery.mjs";
export const dynamic = "force-dynamic";
export async function GET(request: NextRequest) {
  const registries = (process.env.REGISTRY_URLS ?? "http://127.0.0.1:8100,http://127.0.0.1:8101").split(",").filter(Boolean);
  try {
    return NextResponse.json(await discover(request.nextUrl.searchParams.get("q") ?? "", registries), {headers: {"Cache-Control": "no-store"}});
  } catch (error) {
    return NextResponse.json({error: error instanceof Error ? error.message : "Discovery unavailable."}, {status: 503});
  }
}
