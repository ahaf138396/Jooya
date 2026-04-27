export function isHealthyHealthz(status: string | null | undefined): boolean {
  return status === "ok";
}

export function isReadyReadyz(status: string | null | undefined): boolean {
  return status === "ready";
}
