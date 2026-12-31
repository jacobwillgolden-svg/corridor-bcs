/** Such as "iPhone, Safari 26.1". For the page after a call: the call itself doesn't wait for it. */
export function deviceOf(agent: string): string {
  const [, kind, version] = /\((iPhone|iPad)[^)]*? OS (\d+_\d+)/.exec(agent) ?? [];
  const safari = /Version\/([\d.]+)/.exec(agent)?.[1];
  if (kind && Number.parseInt(safari ?? "0") >= 26) return `${kind}, Safari ${safari}`; // From there on it always says iOS 18.
  if (kind) return `${kind}, iOS ${version.replace("_", ".")}, Safari ${safari ?? "?"}`;
  const [, android] = /Android (\d+)/.exec(agent) ?? [];
  return android ? `Android ${android}` : /Mac OS X/.test(agent) ? "Mac" : /Windows/.test(agent) ? "Windows" : "a computer";
}
