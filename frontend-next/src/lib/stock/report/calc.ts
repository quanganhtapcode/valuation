/**
 * Works out the formulas the report writes, so every Excel cell carries its
 * result (phone and mail previews do not recalculate) and the PDF can use the
 * same ratio definitions. Covers only the operators and functions used here.
 */

export type Value = number | string | boolean | null;
/** Returns the cells of a reference in row order; a single cell gives one value. */
export type Lookup = (sheet: string | null, from: string, to: string | null) => Value[];

class CalcError extends Error {}

const TOKEN = /\s*(?:(\d+(?:\.\d+)?(?:E[+-]?\d+)?)|"((?:[^"]|"")*)"|(?:('(?:[^']|'')+'|[A-Za-z_]\w*)!)?(\$?[A-Z]{1,3}\$?\d+)(?![\w(])(?::(\$?[A-Z]{1,3}\$?\d+))?|([A-Z]+)(?=\()|(<=|>=|<>|[-+*/^&=<>(),%]))/y;

type Token =
    | { kind: 'value'; value: Value }
    | { kind: 'ref'; sheet: string | null; from: string; to: string | null }
    | { kind: 'name' | 'op'; text: string };

function tokenize(source: string): Token[] {
    const tokens: Token[] = [];
    TOKEN.lastIndex = 0;
    const text = source.trimEnd();
    while (TOKEN.lastIndex < text.length) {
        const start = TOKEN.lastIndex;
        const m = TOKEN.exec(text);
        if (!m) throw new Error(`Cannot read formula at ${start}: ${source}`);
        if (m[1] !== undefined) tokens.push({ kind: 'value', value: Number(m[1]) });
        else if (m[2] !== undefined) tokens.push({ kind: 'value', value: m[2].replace(/""/g, '"') });
        else if (m[4] !== undefined) {
            const sheet = m[3]?.startsWith("'") ? m[3].slice(1, -1).replace(/''/g, "'") : m[3] ?? null;
            tokens.push({ kind: 'ref', sheet, from: m[4].replace(/\$/g, ''), to: m[5]?.replace(/\$/g, '') ?? null });
        } else if (m[6] !== undefined) tokens.push({ kind: 'name', text: m[6] });
        else tokens.push({ kind: 'op', text: m[7] });
    }
    return tokens;
}

function number(value: Value): number {
    if (value === null || value === '') return 0;
    const n = Number(value);
    if (!Number.isFinite(n)) throw new CalcError('#VALUE!');
    return n;
}

type Argument = () => Value[];

const numbers = (args: Argument[]) => args.flatMap(arg => arg()).filter((v): v is number => typeof v === 'number');
const single = (arg: Argument) => arg()[0] ?? null;

const FUNCTIONS: Record<string, (args: Argument[]) => Value> = {
    IF: ([test, yes, no]) => (single(test) ? single(yes) : no ? single(no) : false),
    IFERROR: ([value, fallback]) => {
        try { return single(value); } catch (error) {
            if (error instanceof CalcError) return single(fallback);
            throw error;
        }
    },
    AND: args => args.every(arg => Boolean(single(arg))),
    OR: args => args.some(arg => Boolean(single(arg))),
    ABS: ([x]) => Math.abs(number(single(x))),
    SQRT: ([x]) => Math.sqrt(number(single(x))),
    ROUND: ([x, digits]) => {
        const scale = 10 ** number(single(digits));
        return Math.round(number(single(x)) * scale + 1e-9) / scale;
    },
    SUM: args => numbers(args).reduce((a, b) => a + b, 0),
    MIN: args => Math.min(...numbers(args)),
    MAX: args => Math.max(...numbers(args)),
    MEDIAN: args => {
        const list = numbers(args).sort((a, b) => a - b);
        if (!list.length) throw new CalcError('#NUM!');
        const middle = list.length >> 1;
        return list.length % 2 ? list[middle] : (list[middle - 1] + list[middle]) / 2;
    },
    NPV: ([rate, ...flows]) => {
        const r = number(single(rate));
        return numbers(flows).reduce((sum, flow, i) => sum + flow / (1 + r) ** (i + 1), 0);
    },
    /** SUMPRODUCT of two or more ranges of the same size. */
    SUMPRODUCT: args => {
        const lists = args.map(arg => arg());
        return lists[0].reduce<number>((sum, _, i) => sum + lists.reduce((p, list) => p * (typeof list[i] === 'number' ? list[i] as number : 0), 1), 0);
    },
};

/** Value of one formula, without the leading "=". Returns null when Excel would show an error. */
export function evaluate(formula: string, lookup: Lookup): Value {
    const tokens = tokenize(formula);
    let at = 0;
    const isOp = (...ops: string[]) => {
        const token = tokens[at];
        return token?.kind === 'op' && ops.includes(token.text);
    };
    const take = (op: string) => {
        if (!isOp(op)) throw new Error(`Expected ${op} in ${formula}`);
        at++;
    };

    // Each level returns a thunk, so IF and IFERROR only work out what they need.
    const binary = (next: () => Argument, ops: string[], apply: (op: string, a: Value, b: Value) => Value) => (): Argument => {
        let left = next();
        while (isOp(...ops)) {
            const op = (tokens[at++] as { text: string }).text;
            const a = left;
            const b = next();
            left = () => [apply(op, single(a), single(b))];
        }
        return left;
    };
    const primary = (): Argument => {
        const token = tokens[at++];
        if (!token) throw new Error(`Formula ends early: ${formula}`);
        if (token.kind === 'value') return () => [token.value];
        if (token.kind === 'ref') return () => lookup(token.sheet, token.from, token.to);
        if (token.kind === 'name') {
            const run = FUNCTIONS[token.text];
            if (!run) throw new Error(`Unsupported function ${token.text}`);
            take('(');
            const args: Argument[] = [];
            while (!isOp(')')) {
                args.push(compare());
                if (isOp(',')) at++;
            }
            take(')');
            return () => [run(args)];
        }
        if (token.text === '(') {
            const inner = compare();
            take(')');
            return inner;
        }
        throw new Error(`Unexpected ${token.text} in ${formula}`);
    };
    const percent = (): Argument => {
        let value = primary();
        while (isOp('%')) {
            at++;
            const inner = value;
            value = () => [number(single(inner)) / 100];
        }
        return value;
    };
    // Excel binds a leading minus tighter than ^.
    const unary = (): Argument => {
        if (!isOp('-', '+')) return percent();
        const sign = (tokens[at++] as { text: string }).text === '-' ? -1 : 1;
        const value = unary();
        return () => [sign * number(single(value))];
    };
    const power = binary(unary, ['^'], (_, a, b) => number(a) ** number(b));
    const product = binary(power, ['*', '/'], (op, a, b) => {
        if (op === '*') return number(a) * number(b);
        if (number(b) === 0) throw new CalcError('#DIV/0!');
        return number(a) / number(b);
    });
    const sum = binary(product, ['+', '-'], (op, a, b) => (op === '+' ? number(a) + number(b) : number(a) - number(b)));
    const join = binary(sum, ['&'], (_, a, b) => `${a ?? ''}${b ?? ''}`);
    const compare: () => Argument = binary(join, ['=', '<>', '<', '>', '<=', '>='], (op, a, b) => {
        const [x, y] = typeof a === 'string' && typeof b === 'string' ? [a, b] : [number(a), number(b)];
        return op === '=' ? x === y : op === '<>' ? x !== y : op === '<' ? x < y : op === '>' ? x > y : op === '<=' ? x <= y : x >= y;
    });

    const result = compare();
    if (at !== tokens.length) throw new Error(`Cannot read the end of ${formula}`);
    try {
        return single(result);
    } catch (error) {
        if (error instanceof CalcError) return null;
        throw error;
    }
}
