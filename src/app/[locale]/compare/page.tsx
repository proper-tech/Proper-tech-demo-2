import type { Metadata } from 'next';
import { CompareExperience } from '@/components/CompareExperience';
import { getDict } from '@/i18n/config';
import { pageMeta } from '@/lib/meta';

type Params = Promise<{ locale: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { locale } = await params;
  const t = getDict(locale);
  return pageMeta(locale, '/compare', t.compare.title, t.compare.description);
}

// Two apartments side by side; which two travels in the address (?a=B801&b=C1204), read on the client.
export default function ComparePage() {
  return (
    <main className="compare-page">
      <CompareExperience />
    </main>
  );
}
