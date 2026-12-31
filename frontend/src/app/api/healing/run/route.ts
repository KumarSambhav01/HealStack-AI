import { forwardToHealing } from "@/lib/backendProxy";

export function POST(request: Request) {
  return forwardToHealing(request, "/run");
}
