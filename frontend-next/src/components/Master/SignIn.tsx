'use client';

import { type FormEvent, useState } from 'react';
import { ask, errorText } from './api';
import type { Copy } from './copy';
import { alert, card, input, label, primary } from './styles';

export default function SignIn({ copy, note, onDone }: { copy: Copy; note: string; onDone: (csrf: string) => void }) {
    const [password, setPassword] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(note);

    async function submit(event: FormEvent) {
        event.preventDefault();
        setBusy(true);
        setError('');
        try {
            onDone((await ask<{ csrf: string }>('login', '', { password })).csrf);
        } catch (problem) {
            setError(errorText(problem, copy));
            setPassword('');
            setBusy(false);
        }
    }

    return <form onSubmit={submit} className={`${card} max-w-md space-y-4`}>
        {/* Password managers want a user name to save the password under. */}
        <input type="text" name="username" autoComplete="username" value="master" readOnly hidden />
        <label className={label}>{copy.password}
            <input type="password" name="password" autoComplete="current-password" required autoFocus className={input}
                value={password} onChange={event => setPassword(event.target.value)} />
        </label>
        {error && <p role="alert" className={alert}>{error}</p>}
        <button type="submit" className={primary} disabled={busy || !password}>{busy ? copy.signingIn : copy.signIn}</button>
    </form>;
}
