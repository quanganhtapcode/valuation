import { useEffect, useEffectEvent, type RefObject } from 'react';

/** Calls `leave` on a tap outside the element. iOS keeps a field focused on such a tap, so blur alone misses it. */
export function useOutsideTap(ref: RefObject<HTMLElement | null>, active: boolean, leave: () => void) {
    const onLeave = useEffectEvent(leave);
    useEffect(() => {
        if (!active) return;
        // pointerup does not fire for a scroll, which should leave the list open.
        const tap = (event: PointerEvent) => { if (!ref.current?.contains(event.target as Node)) onLeave(); };
        document.addEventListener('pointerup', tap);
        return () => document.removeEventListener('pointerup', tap);
    }, [ref, active]);
}
