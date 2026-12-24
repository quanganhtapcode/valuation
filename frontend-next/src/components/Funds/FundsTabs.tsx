'use client';

import PageTabs from '@/components/ui/PageTabs';
import { useI18n } from '@/contexts/LanguageContext';

export default function FundsTabs({ value, onChange }: { value: 'nav' | 'compare'; onChange: (value: 'nav' | 'compare') => void }) {
    const { messages: { fundTabs } } = useI18n();
    return <PageTabs name="fund" color="blue" ariaLabel={fundTabs.label} value={value} onChange={onChange}
        tabs={[{ id: 'nav', label: 'NAV' }, { id: 'compare', label: fundTabs.compare }]} />;
}
