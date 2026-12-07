export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch('/api' + path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const detail = payload.detail;
    const message = Array.isArray(detail)
      ? detail.map(item => [item.loc?.slice(1).join(' ')?.replaceAll('_', ' '), item.msg].filter(Boolean).join(' — ')).join('. ')
      : detail;
    throw new Error(message || 'The local API returned HTTP ' + response.status);
  }
  return response.json() as Promise<T>;
}
