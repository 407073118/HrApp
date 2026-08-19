/** 把后端 SQLite 返回的无偏移 UTC 时间转换为明确的 Date。 */
export function parseBackendDate(value: string): Date {
  let normalized = value.trim().replace(' ', 'T');
  normalized = normalized.replace(/\.(\d{3})\d+/, '.$1');
  if (!/(?:Z|[+-]\d{2}:?\d{2})$/i.test(normalized)) {
    normalized += 'Z';
  }
  return new Date(normalized);
}

export function formatBackendTime(value: string | null): string {
  if (!value) return '—';
  const parsed = parseBackendDate(value);
  if (Number.isNaN(parsed.getTime())) return '—';
  return new Intl.DateTimeFormat('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    month: '2-digit',
    day: '2-digit',
    hour12: false,
    timeZone: 'Asia/Shanghai',
  }).format(parsed);
}
