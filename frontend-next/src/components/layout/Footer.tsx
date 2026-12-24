"use client"
import { RiArrowRightUpLine } from "@remixicon/react"
import Link from "next/link"
import { useLanguage } from "@/contexts/LanguageContext"
import { profileLinks } from "@/lib/profile"
import { translations } from "@/lib/i18n/translations"
import { localizedPath } from "@/lib/i18n/localePath"
import { startStockNavigation } from "@/lib/stock/navigation"

export default function Footer() {
    const { lang } = useLanguage()
    const t = translations[lang].footer

    const navigation = {
        product: [
            { name: t.marketOverview, href: localizedPath('/', lang), external: false },
            { name: t.stockAnalysis, href: localizedPath('/stock/VCB', lang), external: false },
            { name: t.stockList, href: localizedPath('/stocks', lang), external: false },
        ],
        resources: [
            { name: t.disclaimer, href: localizedPath('/disclaimer', lang), external: false },
            { name: t.downloadData, href: localizedPath('/downloads', lang), external: false },
            { name: "GitHub", href: "https://github.com/quanganhtapcode", external: true },
        ],
        company: [
            { name: t.about, href: localizedPath('/about', lang), external: false },
            { name: t.contact, href: localizedPath('/contact', lang), external: false },
            { name: 'quanganh.org', href: profileLinks.site, external: true },
        ],
        legal: [
            { name: t.privacy, href: localizedPath('/privacy', lang), external: false },
            { name: t.terms, href: localizedPath('/terms', lang), external: false },
        ],
    }

    return (
        <footer id="footer">
            <div className="mx-auto max-w-[1600px] px-4 md:px-6 pb-8 pt-12 sm:pt-16">
                <div className="grid grid-cols-2 gap-10 sm:grid-cols-4 sm:gap-8">
                            <div>
                                <h3 className="text-sm font-semibold leading-6 text-gray-900 dark:text-gray-50">
                                    {t.product}
                                </h3>
                                <ul
                                    role="list"
                                    className="mt-6 space-y-4"
                                    aria-label="Quick links Product"
                                >
                                    {navigation.product.map((item) => (
                                        <li key={item.name} className="w-fit">
                                            <Link
                                                className="flex rounded-md text-sm text-gray-500 transition hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-50"
                                                href={item.href}
                                                onNavigate={() => startStockNavigation(item.href)}
                                                prefetch={false}
                                                target={item.external ? "_blank" : undefined}
                                                rel={item.external ? "noopener noreferrer" : undefined}
                                            >
                                                <span>{item.name}</span>
                                                {item.external && (
                                                    <div className="ml-1 aspect-square size-3 rounded-full bg-gray-100 p-px dark:bg-gray-500/20">
                                                        <RiArrowRightUpLine
                                                            aria-hidden="true"
                                                            className="size-full shrink-0 text-gray-900 dark:text-gray-300"
                                                        />
                                                    </div>
                                                )}
                                            </Link>
                                        </li>
                                    ))}
                                </ul>
                    </div>
                    <div>
                                <h3 className="text-sm font-semibold leading-6 text-gray-900 dark:text-gray-50">
                                    {t.resources}
                                </h3>
                                <ul
                                    role="list"
                                    className="mt-6 space-y-4"
                                    aria-label="Quick links Resources"
                                >
                                    {navigation.resources.map((item) => (
                                        <li key={item.name} className="w-fit">
                                            <Link
                                                className="flex rounded-md text-sm text-gray-500 transition hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-50"
                                                href={item.href}
                                                onNavigate={() => startStockNavigation(item.href)}
                                                prefetch={false}
                                                target={item.external ? "_blank" : undefined}
                                                rel={item.external ? "noopener noreferrer" : undefined}
                                            >
                                                <span>{item.name}</span>
                                                {item.external && (
                                                    <div className="ml-0.5 aspect-square size-3 rounded-full bg-gray-100 p-px dark:bg-gray-500/20">
                                                        <RiArrowRightUpLine
                                                            aria-hidden="true"
                                                            className="size-full shrink-0 text-gray-900 dark:text-gray-300"
                                                        />
                                                    </div>
                                                )}
                                            </Link>
                                        </li>
                                    ))}
                                </ul>
                    </div>
                    <div>
                                <h3 className="text-sm font-semibold leading-6 text-gray-900 dark:text-gray-50">
                                    {t.company}
                                </h3>
                                <ul
                                    role="list"
                                    className="mt-6 space-y-4"
                                    aria-label="Quick links Company"
                                >
                                    {navigation.company.map((item) => (
                                        <li key={item.name} className="w-fit">
                                            <Link
                                                className="flex rounded-md text-sm text-gray-500 transition hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-50"
                                                href={item.href}
                                                onNavigate={() => startStockNavigation(item.href)}
                                                prefetch={false}
                                                target={item.external ? "_blank" : undefined}
                                                rel={item.external ? "noopener noreferrer" : undefined}
                                            >
                                                <span>{item.name}</span>
                                                {item.external && (
                                                    <div className="ml-1 aspect-square size-3 rounded-full bg-gray-100 p-px dark:bg-gray-500/20">
                                                        <RiArrowRightUpLine
                                                            aria-hidden="true"
                                                            className="size-full shrink-0 text-gray-900 dark:text-gray-300"
                                                        />
                                                    </div>
                                                )}
                                            </Link>
                                        </li>
                                    ))}
                                </ul>
                    </div>
                    <div>
                                <h3 className="text-sm font-semibold leading-6 text-gray-900 dark:text-gray-50">
                                    {t.legal}
                                </h3>
                                <ul
                                    role="list"
                                    className="mt-6 space-y-4"
                                    aria-label="Quick links Legal"
                                >
                                    {navigation.legal.map((item) => (
                                        <li key={item.name} className="w-fit">
                                            <Link
                                                className="flex rounded-md text-sm text-gray-500 transition hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-50"
                                                href={item.href}
                                                onNavigate={() => startStockNavigation(item.href)}
                                                prefetch={false}
                                                target={item.external ? "_blank" : undefined}
                                                rel={item.external ? "noopener noreferrer" : undefined}
                                            >
                                                <span>{item.name}</span>
                                                {item.external && (
                                                    <div className="ml-1 aspect-square size-3 rounded-full bg-gray-100 p-px dark:bg-gray-500/20">
                                                        <RiArrowRightUpLine
                                                            aria-hidden="true"
                                                            className="size-full shrink-0 text-gray-900 dark:text-gray-300"
                                                        />
                                                    </div>
                                                )}
                                            </Link>
                                        </li>
                                    ))}
                                </ul>
                    </div>
                </div>
                <div className="mt-12 flex flex-col items-center justify-between gap-4 border-t border-gray-200 pt-8 sm:mt-16 sm:flex-row dark:border-gray-800">
                    <p className="text-sm leading-5 text-gray-500 dark:text-gray-400">
                        &copy; {new Date().getFullYear()} Quang Anh. {t.allRightsReserved}
                    </p>
                    <div className="rounded-full border border-gray-200 py-1 pl-1 pr-2 dark:border-gray-800">
                        <div className="flex items-center gap-1.5">
                            <div className="relative size-4 shrink-0">
                                <div className="absolute inset-[1px] rounded-full bg-emerald-500/20 dark:bg-emerald-600/20" />
                                <div className="absolute inset-1 rounded-full bg-emerald-600 dark:bg-emerald-500" />
                            </div>
                            <span className="text-xs text-gray-700 dark:text-gray-50">
                                {t.systemsOperational}
                            </span>
                        </div>
                    </div>
                </div>
            </div>
        </footer>
    )
}
