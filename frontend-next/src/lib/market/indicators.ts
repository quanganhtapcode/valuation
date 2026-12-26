export interface Point<T> { time: T; value: number }

/** Simple moving average; the first `period - 1` points have no value and are left out. */
export function sma<T>(points: readonly Point<T>[], period: number): Point<T>[] {
    const result: Point<T>[] = [];
    let sum = 0;
    points.forEach((point, index) => {
        sum += point.value;
        if (index >= period) sum -= points[index - period].value;
        if (index >= period - 1) result.push({ time: point.time, value: sum / period });
    });
    return result;
}

/** Exponential moving average, seeded with the simple average of the first window. */
export function ema<T>(points: readonly Point<T>[], period: number): Point<T>[] {
    const result = sma(points.slice(0, period), period);
    for (const point of points.slice(period)) {
        const previous = result[result.length - 1].value;
        result.push({ time: point.time, value: previous + (point.value - previous) * 2 / (period + 1) });
    }
    return result;
}

/** Simple average with bands `width` population standard deviations away. */
export function bollinger<T>(points: readonly Point<T>[], period = 20, width = 2) {
    const middle = sma(points, period);
    const spread = middle.map((mean, index) => {
        const variance = points.slice(index, index + period).reduce((sum, point) => sum + (point.value - mean.value) ** 2, 0) / period;
        return Math.sqrt(variance) * width;
    });
    const band = (sign: number) => middle.map((mean, index) => ({ time: mean.time, value: mean.value + sign * spread[index] }));
    return { upper: band(1), middle, lower: band(-1) };
}

/** Relative strength index with Wilder smoothing. */
export function rsi<T>(points: readonly Point<T>[], period = 14): Point<T>[] {
    const result: Point<T>[] = [];
    let gain = 0;
    let loss = 0;
    for (let index = 1; index < points.length; index++) {
        const change = points[index].value - points[index - 1].value;
        const keep = index <= period ? 1 : (period - 1) / period;
        gain = gain * keep + Math.max(change, 0) / period;
        loss = loss * keep + Math.max(-change, 0) / period;
        if (index < period) continue;
        // A flat price has neither gains nor losses: neutral, not overbought.
        result.push({ time: points[index].time, value: gain + loss === 0 ? 50 : 100 * gain / (gain + loss) });
    }
    return result;
}

export function macd<T>(points: readonly Point<T>[], fast = 12, slow = 26, smoothing = 9) {
    const slowLine = ema(points, slow);
    const line = ema(points, fast).slice(slow - fast).map((point, index) => ({ time: point.time, value: point.value - slowLine[index].value }));
    const signal = ema(line, smoothing);
    const histogram = signal.map((point, index) => ({ time: point.time, value: line[index + smoothing - 1].value - point.value }));
    return { line, signal, histogram };
}

export interface PriceBar { time: string; high: number; low: number; close: number }

/** Ascending sessions, grouped by Monday. The last week may still be in progress. */
export function priceBars(history: readonly PriceBar[], weekly: boolean): PriceBar[] {
    const bars: PriceBar[] = [];
    let lastWeek: number | undefined;
    for (const { time, high, low, close } of history) {
        const day = Date.parse(time);
        if (![day, high, low, close].every(Number.isFinite) || low <= 0 || low > close || high < close) continue;
        const week = Math.floor((day / 86400000 + 3) / 7);
        const last = bars.at(-1);
        if (weekly && last && lastWeek === week) {
            last.high = Math.max(last.high, high);
            last.low = Math.min(last.low, low);
            last.close = close;
            last.time = time;
        } else {
            bars.push({ time, high, low, close });
        }
        lastWeek = week;
    }
    return bars;
}

export type Study = 'MA' | 'RSI' | 'MACD' | 'ATR' | 'Stoch' | 'ROC';
export type StudyPoint = Point<string> & { signal?: number };

export function studySeries(bars: readonly PriceBar[], study: Study): StudyPoint[] {
    const closes = bars.map(({ time, close }) => ({ time, value: close }));
    if (study === 'MA') {
        const slow = new Map(sma(closes, 50).map(point => [point.time, point.value]));
        return sma(closes, 20).map(point => ({ ...point, signal: slow.get(point.time) }));
    }
    if (study === 'RSI') return rsi(closes);
    if (study === 'MACD') {
        const { line, signal } = macd(closes);
        const byTime = new Map(signal.map(point => [point.time, point.value]));
        return line.map(point => ({ ...point, signal: byTime.get(point.time) }));
    }
    if (study === 'ROC') {
        return bars.slice(12).map(({ time, close }, i) => ({ time, value: 100 * (close / bars[i].close - 1) }));
    }
    const period = 14;
    if (study === 'Stoch') {
        return bars.slice(period - 1).map(({ time, close }, i) => {
            const window = bars.slice(i, i + period);
            const high = Math.max(...window.map(bar => bar.high));
            const low = Math.min(...window.map(bar => bar.low));
            return { time, value: high === low ? 50 : 100 * (close - low) / (high - low) };
        });
    }
    // Wilder ATR starts with the mean true range and accounts for overnight gaps.
    let atr = 0;
    const result: StudyPoint[] = [];
    bars.forEach(({ time, high, low, close }, i) => {
        const previous = bars[i - 1]?.close ?? close;
        const range = Math.max(high, previous) - Math.min(low, previous);
        atr = i < period ? atr + range / period : atr + (range - atr) / period;
        if (i >= period - 1) result.push({ time, value: atr });
    });
    return result;
}
