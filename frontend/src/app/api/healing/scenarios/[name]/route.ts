import { forwardToHealing } from "@/lib/backendProxy";

export async function POST(
  request: Request,
  { params }: { params: Promise<{ name: string }> },
) {
  const { name } = await params;
  return forwardToHealing(request, `/scenarios/${encodeURIComponent(name)}`);
}
