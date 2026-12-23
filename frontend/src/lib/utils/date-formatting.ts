// Date detection and formatting for chart x-axis labels.
// Detects ISO date strings and formats them based on granularity.

type Granularity = 'year' | 'month' | 'day' | 'datetime';

interface DateDetectionResult {
  isDate: boolean;
  granularity: Granularity;
}

const ISO_RE = /^\d{4}-\d{2}-\d{2}(T|\s)/;
const YEAR_RE = /^\d{4}$/;

/** Sample up to 5 labels and determine if they are dates + their granularity. */
export function detectDateGranularity(labels: string[]): DateDetectionResult {
  const sample = labels.slice(0, 5);
  if (sample.length === 0) return { isDate: false, granularity: 'day' };

  let parsedCount = 0;
  let allFirstOfMonth = true;
  let allMidnight = true;
  let allYearOnly = true;

  for (const raw of sample) {
    const str = String(raw ?? '').trim();

    if (YEAR_RE.test(str)) {
      parsedCount++;
      continue;
    }

    allYearOnly = false;

    if (!ISO_RE.test(str) && isNaN(Date.parse(str))) continue;

    const d = new Date(str);
    if (isNaN(d.getTime())) continue;

    parsedCount++;
    if (d.getDate() !== 1) allFirstOfMonth = false;
    if (d.getHours() !== 0 || d.getMinutes() !== 0 || d.getSeconds() !== 0) allMidnight = false;
  }

  if (parsedCount / sample.length < 0.8) return { isDate: false, granularity: 'day' };

  if (allYearOnly) return { isDate: true, granularity: 'year' };
  if (allFirstOfMonth && allMidnight) return { isDate: true, granularity: 'month' };
  if (allMidnight) return { isDate: true, granularity: 'day' };
  return { isDate: true, granularity: 'datetime' };
}

/** Format an ISO date string according to the detected granularity. */
export function formatDateLabel(iso: string, granularity: Granularity): string {
  const str = String(iso ?? '').trim();

  if (granularity === 'year' && YEAR_RE.test(str)) return str;

  const d = new Date(str);
  if (isNaN(d.getTime())) return str;

  switch (granularity) {
    case 'year':
      return String(d.getFullYear());
    case 'month':
      return new Intl.DateTimeFormat('en-US', { month: 'short', year: 'numeric' }).format(d);
    case 'day':
      return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' }).format(d);
    case 'datetime':
      return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', hour: 'numeric' }).format(d);
    default:
      return str;
  }
}

/** Format a full date for tooltip display. */
export function formatFullDate(iso: string): string {
  const d = new Date(String(iso ?? '').trim());
  if (isNaN(d.getTime())) return String(iso ?? '');
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  }).format(d);
}
