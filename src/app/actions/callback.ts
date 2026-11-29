'use server';

import { units } from '@/data/building';

/** What the form shows after a send: nothing yet, the field that needs fixing, or the thank-you. */
export type CallbackState =
  | { status: 'idle' }
  // the values as typed, to put back: React empties an action form after every send
  | { status: 'error'; field: 'name' | 'phone' | 'apt' | 'consent'; values: { name: string; phone: string; apt: string; consent: boolean } }
  | { status: 'done'; name: string; phone: string };

/**
 * A request to be called back by the sales office (CallbackForm on the home page). The checks run here as
 * well as in the browser, since anyone can post to an action. The errors are codes, not words: the form
 * puts them in the visitor's language.
 */
export async function requestCallback(_prev: CallbackState, form: FormData): Promise<CallbackState> {
  const name = String(form.get('name') ?? '').trim();
  // a phone as people type it ("9911 2233", "+976-99112233"): only its digits and a leading plus count
  const phone = String(form.get('phone') ?? '').trim();
  const digits = phone.replace(/[\s().-]/g, '');
  const apt = String(form.get('apt') ?? '').trim().toUpperCase();

  const consent = form.get('consent') === 'on';
  const fail = (field: 'name' | 'phone' | 'apt' | 'consent'): CallbackState => ({
    status: 'error',
    field,
    values: { name: name.slice(0, 80), phone: phone.slice(0, 30), apt: apt.slice(0, 10), consent },
  });

  if (!name || name.length > 80) return fail('name');
  // 8 digits is a Mongolian number; up to 15 covers foreign ones with their country code
  if (!/^\+?\d{8,15}$/.test(digits)) return fail('phone');
  if (apt && !units.some((u) => u.id === apt)) return fail('apt');
  if (!consent) return fail('consent');

  // ponytail: the request is only logged; nobody is told. Send it somewhere sales will see it (a Supabase
  // table, a Telegram message) before the site goes live, or every lead is lost.
  console.log('[callback]', { name, phone: digits, apt: apt || null, at: new Date().toISOString() });

  return { status: 'done', name, phone };
}
