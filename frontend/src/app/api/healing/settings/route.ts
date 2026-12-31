import { forwardToHealing } from "@/lib/backendProxy";

export function PUT(request: Request) {
  return forwardToHealing(request, "/settings");
}
