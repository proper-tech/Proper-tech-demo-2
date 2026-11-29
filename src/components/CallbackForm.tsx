'use client';

import { useActionState, useEffect, useState } from 'react';
import { requestCallback, type CallbackState } from '@/app/actions/callback';
import { fmt } from '@/i18n/config';
import { useI18n } from '@/i18n/I18nProvider';

const idle: CallbackState = { status: 'idle' };

/**
 * Name, phone and (optionally) the apartment, for the sales office to call back (actions/callback.ts).
 * An apartment's "Book a viewing" links here as /?apt=B502#contact, so the apartment is filled in already.
 * React empties an action form after every send, so after a failed one the fields take back what was typed
 * from the action's answer (their defaultValue, which the reset returns them to).
 */
export function CallbackForm() {
  const { t } = useI18n();
  const c = t.callback;
  const [state, action, pending] = useActionState(requestCallback, idle);
  // read once in the browser: the home page is prerendered, so it can't know the address's query itself
  const [fromLink, setFromLink] = useState('');
  useEffect(() => setFromLink(new URLSearchParams(location.search).get('apt') ?? ''), []);

  if (state.status === 'done') {
    return (
      <p className="callback-done" role="status">
        {fmt(c.done, { name: state.name, phone: state.phone })}
      </p>
    );
  }

  const error = state.status === 'error' ? state.field : null;
  const v = state.status === 'error' ? state.values : { name: '', phone: '', apt: fromLink, consent: false };
  const errorText = { name: c.errName, phone: c.errPhone, apt: c.errApt, consent: c.errConsent };

  return (
    // keyed on the answer so the fields are made again with its values (defaultValue is read only once)
    <form key={JSON.stringify(v)} className="callback-form" action={action} noValidate>
      <label>
        <span>{c.name}</span>
        <input name="name" autoComplete="name" required maxLength={80} defaultValue={v.name} aria-invalid={error === 'name'} />
      </label>
      <label>
        <span>{c.phone}</span>
        <input
          name="phone"
          type="tel"
          autoComplete="tel"
          inputMode="tel"
          required
          maxLength={30}
          defaultValue={v.phone}
          aria-invalid={error === 'phone'}
        />
      </label>
      <label>
        <span>{c.apt}</span>
        <input
          name="apt"
          maxLength={10}
          defaultValue={v.apt}
          placeholder={c.aptPlaceholder}
          autoCapitalize="characters"
          aria-invalid={error === 'apt'}
        />
      </label>
      <label className="callback-consent">
        <input type="checkbox" name="consent" defaultChecked={v.consent} aria-invalid={error === 'consent'} />
        <span>{c.consent}</span>
      </label>
      {/* one message at a time, for the first field that needs fixing, read out when it changes */}
      <p className="callback-error" aria-live="polite">
        {error && errorText[error]}
      </p>
      <button className="pill pill-primary" type="submit" disabled={pending}>
        {pending ? c.sending : c.submit}
        <span aria-hidden="true">→</span>
      </button>
    </form>
  );
}
