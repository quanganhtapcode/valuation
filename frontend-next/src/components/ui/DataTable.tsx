import type { ComponentPropsWithoutRef, ReactNode } from 'react';
import { RiArrowDownLine, RiArrowUpDownLine, RiArrowUpLine } from '@remixicon/react';
import styles from './DataTable.module.css';

type TableProps = ComponentPropsWithoutRef<'table'> & {
    variant?: 'standard' | 'compact' | 'financial' | 'fit';
};

export function DataTable({ variant = 'standard', className = '', ...props }: TableProps) {
    return <table {...props} data-variant={variant} className={`${styles.table} ${className}`} />;
}

export function TableTitle({ as: Heading = 'h3', className = '', ...props }:
    ComponentPropsWithoutRef<'h3'> & { as?: 'h2' | 'h3' | 'h4' }) {
    return <Heading {...props} className={`${styles.title} ${className}`} />;
}

type SortableHeaderProps = {
    children: ReactNode;
    align?: 'left' | 'right';
    direction?: 'asc' | 'desc';
    onSort: () => void;
};

export function SortableHeader({ children, align = 'right', direction, onSort }: SortableHeaderProps) {
    const Icon = direction === 'asc' ? RiArrowUpLine : direction === 'desc' ? RiArrowDownLine : RiArrowUpDownLine;
    return (
        <th scope="col" className={align === 'right' ? 'text-right' : 'text-left'}
            aria-sort={direction === 'asc' ? 'ascending' : direction === 'desc' ? 'descending' : undefined}>
            <button type="button" onClick={onSort}
                className="inline-flex min-h-8 align-middle items-center gap-1 rounded [text-align:inherit] hover:text-blue-600 focus-visible:outline-2 focus-visible:outline-blue-500 dark:hover:text-blue-400">
                {children}
                <Icon aria-hidden="true" className={`size-4 shrink-0 ${direction ? 'text-blue-600 dark:text-blue-400' : 'text-slate-400'}`} />
            </button>
        </th>
    );
}
