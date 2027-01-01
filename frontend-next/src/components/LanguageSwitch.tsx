"use client"
import { useLanguage } from "@/contexts/LanguageContext"
import { RadioGroup, RadioGroupItem } from "@/components/ThemeSwitch"
import { usePathname, useRouter } from "next/navigation"
import { localizedPath } from "@/lib/i18n/localePath"
import type { Lang } from "@/lib/i18n/translations"
import { startStockNavigation } from "@/lib/stock/navigation"

function ViIcon() { return <span className="text-[11px] font-bold leading-none">VI</span> }
function EnIcon() { return <span className="text-[11px] font-bold leading-none">EN</span> }
function CnIcon() { return <span className="text-[11px] font-bold leading-none">CN</span> }

export default function LanguageSwitch() {
    const { lang, setLanguage } = useLanguage()
    const pathname = usePathname()
    const router = useRouter()

    const changeLanguage = (value: string) => {
        const next = value as Lang
        setLanguage(next)
        const href = `${localizedPath(pathname, next)}${window.location.search}${window.location.hash}`
        startStockNavigation(href)
        router.replace(href)
    }

    return (
        <RadioGroup
            value={lang}
            onValueChange={changeLanguage}
            className="flex gap-1"
        >
            <RadioGroupItem icon={ViIcon} value="vi" id="lang-vi" aria-label="Switch to Vietnamese" />
            <RadioGroupItem icon={EnIcon} value="en" id="lang-en" aria-label="Switch to English" />
            <RadioGroupItem icon={CnIcon} value="cn" id="lang-cn" aria-label="切换到中文" />
        </RadioGroup>
    )
}
