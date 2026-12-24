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
