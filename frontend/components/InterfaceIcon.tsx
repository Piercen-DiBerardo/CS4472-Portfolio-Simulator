/** Small optical family for the existing navigation, tiles, and action cues. */
export type IconName = "portfolio" | "performance" | "risk" | "correlation" | "diversification" | "overview" | "arrow-right" | "arrow-up-right" | "search" | "mark" | "close" | "plus" | "info" | "download";

export default function InterfaceIcon({name, className = ""}: {name: IconName; className?: string}) {
  const paths: Record<IconName, React.ReactNode> = {
    portfolio: <><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M10 4v16M10 12h10"/></>,
    performance: <><path d="M4 19V5M4 19h16M7 15l4-4 3 2 6-8"/><path d="M16 5h4v4"/></>,
    risk: <><path d="M3 13h4l3-7 4 13 3-8h4"/></>,
    correlation: <><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 10h16M4 15h16M10 4v16M15 4v16"/><path d="m7 7 10 10" opacity=".45"/></>,
    diversification: <><path d="M11 3a9 9 0 1 0 10 10h-10Z"/><path d="M15 3.6a9 9 0 0 1 5.4 5.4H15Z"/></>,
    overview: <><rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/></>,
    "arrow-right": <path d="M4 12h15m-5-5 5 5-5 5"/>,
    "arrow-up-right": <path d="M6 18 18 6M6 6h12v12"/>,
    search: <><circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/></>,
    close: <path d="m7 7 10 10M17 7 7 17"/>,
    plus: <path d="M12 5v14M5 12h14"/>,
    info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></>,
    download: <><path d="M12 3v12m-5-5 5 5 5-5M5 16v5h14v-5"/></>,
    mark: <><path d="M3 3h18v18H3Z"/><path d="M6.5 3v18M10 3v18M13.5 3v18M17 3v18"/></>,
  };
  return <svg className={`interface-icon ${className}`} width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.45" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{paths[name]}</svg>;
}
