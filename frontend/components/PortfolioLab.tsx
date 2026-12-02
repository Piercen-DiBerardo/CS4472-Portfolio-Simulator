"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import InterfaceIcon, { type IconName } from "./InterfaceIcon";
import SystemAvailability from "./SystemAvailability";
import { durableAnalysis, pendingAnalysis } from "@/lib/analysis-jobs.mjs";

type Service = {service_id: string; name: string; description: string; url: string; urls: string[]; instance_count: number};
type Stock = {symbol: string; first_date: string; last_date: string; valid_price_count: number};
type Dataset = {source: string; year: number; currency: string; synthetic: boolean; sha256: string};
type Holding = {symbol: string; weight: string};
type FieldError = {field: string; message: string};
type Portfolio = {schema_version: number; weight_unit: "fraction"; currency: string; capital: number; holdings: {symbol: string; weight: number; initial_amount: number}[]};
type Analysis = {
  portfolio?: Portfolio; first_date?: string; last_date?: string; price_date_count?: number; return_count?: number;
  currency?: string; basis?: string; final_value?: number; gain_loss?: number; cumulative_return?: number;
  values?: {date: string; value: number}[]; daily_volatility?: number; annualized_volatility?: number;
  drawdowns?: {date: string; value: number}[]; maximum_drawdown?: number; peak_date?: string; trough_date?: string;
  symbols?: string[]; matrix?: (number | null)[][]; undefined?: {symbols: string[]; reason: string}[];
  holding_count?: number; largest_weight?: number; largest_symbols?: string[]; concentration_index?: number;
  effective_holdings?: number; equal_weight_baseline?: number; concentration_difference?: number;
  holdings?: {symbol: string; weight: number}[];
};
type Envelope = {service_id: string; result: Analysis; dataset: Dataset};

const descriptions: Record<string, {label: string; short: string; icon: IconName}> = {
  s1: {label: "Build a portfolio", short: "Stocks and allocation weights", icon: "portfolio"},
  s2: {label: "Performance", short: "Historical value and returns", icon: "performance"},
  s3: {label: "Risk analysis", short: "Volatility and drawdowns", icon: "risk"},
  s4: {label: "Stock correlation", short: "Relationships between returns", icon: "correlation"},
  s5: {label: "Diversification", short: "Concentration across holdings", icon: "diversification"},
};
const percent = (value: number | undefined) => value === undefined ? "—" : `${(value * 100).toFixed(2)}%`;
const decimal = (value: number | undefined) => value === undefined ? "—" : value.toFixed(3);
const fieldLabel = (field: string) => {
  if (field.includes("capital")) return "Initial investment";
  if (field === "start") return "Start date";
  if (field === "end") return "End date";
  if (field.includes("weight") || field === "portfolio.holdings") return "Allocation";
  if (field.includes("symbol")) return "Stocks";
  return "Portfolio";
};
const dateLabel = (date: string) => new Intl.DateTimeFormat("en", {month:"short",day:"numeric",year:"numeric",timeZone:"UTC"}).format(new Date(`${date}T00:00:00Z`));
const money = (value: number | undefined, currency = "USD") => value === undefined ? "—" : new Intl.NumberFormat("en", {style: "currency", currency}).format(value);

async function requestJSON(url: string, options: RequestInit = {}) {
  const response = await fetch(url, {...options, cache: "no-store", signal: options.signal ?? AbortSignal.timeout(10000)});
  const body = await response.json();
  if (!response.ok) {
    const error = new Error(typeof body.error === "string" ? body.error : body.error?.message ?? "The request failed.") as Error & {fields?: FieldError[]};
    error.fields = body.error?.fields;
    throw error;
  }
  return body;
}

function Stat({label, value, detail, emphasis = false}: {label: string; value: string; detail?: string; emphasis?: boolean}) {
  return <div className="stat" data-emphasis={emphasis || undefined}><span>{label}</span><strong>{value}</strong>{detail && <small>{detail}</small>}</div>;
}

function LineChart({series, label, format}: {series: {date: string; value: number}[]; label: string; format: (v: number) => string}) {
  const width = 800, height = 240, pad = 12;
  const min = Math.min(...series.map(p => p.value)), max = Math.max(...series.map(p => p.value));
  const range = max - min || Math.max(Math.abs(max) * .02, 1);
  const points = series.map((p, i) => `${pad + i / Math.max(1, series.length - 1) * (width - 2 * pad)},${height - pad - (p.value - min) / range * (height - 2 * pad)}`).join(" ");
  return <div className="chart"><div className="chart-label"><span>{label}</span><span>{format(min)} – {format(max)}</span></div>
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${label}, from ${series[0].date} to ${series.at(-1)?.date}. Minimum ${format(min)}, maximum ${format(max)}.`}>
      {[.25,.5,.75].map(y => <line key={y} x1="0" x2={width} y1={height * y} y2={height * y} stroke="#e5e9e2" strokeDasharray="4 5" />)}
      <polygon points={`${pad},${height} ${points} ${width-pad},${height}`} fill="#e4eee2" />
      <polyline points={points} fill="none" stroke="#315d44" strokeWidth="3" strokeLinejoin="round" />
    </svg><div className="chart-dates"><span>{series[0].date}</span><span>{series.at(-1)?.date}</span></div>
    <details><summary>View chart data</summary><div className="table-scroll"><table><thead><tr><th>Date</th><th>{label}</th></tr></thead><tbody>{series.map(p => <tr key={p.date}><td>{p.date}</td><td>{format(p.value)}</td></tr>)}</tbody></table></div></details>
  </div>;
}

function Results({envelope, usePortfolio}: {envelope: Envelope; usePortfolio: (p: Portfolio) => void}) {
  const r = envelope.result, currency = envelope.dataset.currency;
  const exportResult = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(envelope, null, 2)], {type: "application/json"}));
    const a = document.createElement("a"); a.href = url; a.download = `${envelope.service_id}-analysis.json`; a.click(); URL.revokeObjectURL(url);
  };
  return <section className="results" aria-labelledby="results-title"><div className="section-title"><div><h2 id="results-title" tabIndex={-1}>{r.portfolio ? "Your portfolio is ready" : r.values ? "Portfolio performance" : r.drawdowns ? "Portfolio risk" : r.matrix ? "How your stocks move together" : "Your allocation, in balance"}</h2></div><button className="text-button" onClick={exportResult}>Download JSON <InterfaceIcon name="download" /></button></div>
    {r.first_date && <p className="muted">Actual period: {r.first_date} to {r.last_date} · {r.price_date_count} common price dates · {r.return_count} returns</p>}
    {r.portfolio && <><div className="stats"><Stat label="Initial investment" value={money(r.portfolio.capital, currency)} emphasis /><Stat label="Holdings" value={String(r.portfolio.holdings.length)} /><Stat label="Total allocation" value="100.00%" detail="Validated and normalized" /></div>
      <table><thead><tr><th>Stock</th><th>Normalized allocation</th><th>Initial amount</th></tr></thead><tbody>{r.portfolio.holdings.map(h => <tr key={h.symbol}><td>{h.symbol}</td><td>{percent(h.weight)}</td><td>{money(h.initial_amount, currency)}</td></tr>)}</tbody></table>
      <button className="primary" onClick={() => usePortfolio(r.portfolio!)}>Use this portfolio in performance <InterfaceIcon name="arrow-right" /></button></>}
    {r.values && <><div className="stats"><Stat label="Final portfolio value" value={money(r.final_value, currency)} emphasis /><Stat label="Gain / loss" value={money(r.gain_loss, currency)} /><Stat label="Cumulative return" value={percent(r.cumulative_return)} /></div><LineChart series={r.values} label="Portfolio value" format={v => money(v, currency)} /></>}
    {r.drawdowns && <><div className="stats"><Stat label="Daily volatility" value={percent(r.daily_volatility)} /><Stat label="Annualized volatility" value={percent(r.annualized_volatility)} detail="252 trading days per year" /><Stat label="Maximum drawdown" emphasis value={percent(r.maximum_drawdown)} detail={`${r.peak_date} → ${r.trough_date}`} /></div><LineChart series={r.drawdowns} label="Drawdown from previous peak" format={v => percent(v)} /></>}
    {r.matrix && r.symbols && <><div className="table-scroll"><table className="matrix"><thead><tr><th>Stock</th>{r.symbols.map(s => <th key={s}>{s}</th>)}</tr></thead><tbody>{r.matrix.map((row,i) => <tr key={r.symbols![i]}><th>{r.symbols![i]}</th>{row.map((v,j) => <td key={j} style={{background: v === null ? "#f0f0ec" : v >= 0 ? `rgba(83,126,87,${.08 + Math.abs(v)*.35})` : `rgba(209,135,98,${.08 + Math.abs(v)*.35})`}}>{v === null ? "Undefined" : v.toFixed(4)}</td>)}</tr>)}</tbody></table></div><p className="muted">−1: opposite movement · 0: little linear relationship · +1: movement together</p>{Boolean(r.undefined?.length) && <p className="notice">Undefined pairs have zero variance in stock returns. A constant-return stock also has an undefined diagonal.</p>}</>}
    {r.concentration_index !== undefined && <><div className="stats"><Stat label="Concentration index" value={decimal(r.concentration_index)} /><Stat label="Effective holdings" value={decimal(r.effective_holdings)} emphasis /><Stat label="Largest allocation" value={percent(r.largest_weight)} detail={r.largest_symbols?.join(", ")} /></div>
      <div className="allocation-chart">{r.holdings?.map((h,i) => <div key={h.symbol}><span className={`dot color-${i%5}`} /><b>{h.symbol}</b><div className="bar-track"><div className={`bar color-${i%5}`} style={{width:`${h.weight * 100}%`}} /></div><span>{percent(h.weight)}</span></div>)}</div>
      <p className="muted">{r.holding_count} holdings · Equal-weight baseline {decimal(r.equal_weight_baseline)} · Difference {decimal(r.concentration_difference)}</p><p className="notice">These measures describe initial allocation concentration. They do not measure correlations or total portfolio risk.</p></>}
    <footer className="result-footer">{r.basis ?? "Validated initial allocations"} · Dataset {envelope.dataset.sha256.slice(0,12)}</footer>
  </section>;
}

export default function PortfolioLab({initialService}: {initialService?: string}) {
  const [services,setServices] = useState<Service[]>([]), [registry,setRegistry] = useState("connecting");
  const [discoveryError,setDiscoveryError] = useState("");
  const [checkedAt,setCheckedAt] = useState<number | null>(null), [lastSuccess,setLastSuccess] = useState<number | null>(null);
  const [leaseTTL,setLeaseTTL] = useState<number | null>(null), [refreshing,setRefreshing] = useState(false);
  const discoveryInProgress = useRef(false);
  const [overview,setOverview] = useState(!initialService);
  const [active,setActive] = useState(initialService ?? "s1"), [query,setQuery] = useState("");
  const [searchResults,setSearchResults] = useState<Service[] | null>(null);
  const [catalog,setCatalog] = useState<Stock[]>([]), [dataset,setDataset] = useState<Dataset | null>(null);
  const [holdings,setHoldings] = useState<Holding[]>([]), [capital,setCapital] = useState("10000");
  const [start,setStart] = useState(""), [end,setEnd] = useState("");
  const [busy,setBusy] = useState(false), [loading,setLoading] = useState(true);
  const [error,setError] = useState(""), [fields,setFields] = useState<FieldError[]>([]), [result,setResult] = useState<Envelope | null>(null);
  const [endpoint,setEndpoint] = useState("");
  const [jobMessage,setJobMessage] = useState("");
  const jobMonitor = useRef<AbortController | null>(null);
  const selected = services.find(s => s.service_id === active);
  const refresh = useCallback(async () => {
    if (discoveryInProgress.current) return;
    discoveryInProgress.current = true; setRefreshing(true);
    try {
      const value = await requestJSON("/api/discovery");
      setServices(value.services); setRegistry(value.registry); setDiscoveryError("");
      setLastSuccess(Date.now()); setLeaseTTL(value.lease_ttl_seconds ?? null);
    } catch (e) {setDiscoveryError((e as Error).message); setRegistry("unavailable"); setServices([]);}
    finally {setCheckedAt(Date.now()); setRefreshing(false); discoveryInProgress.current = false;}
  }, []);
  useEffect(() => {void refresh(); const id = setInterval(refresh, 5000); return () => clearInterval(id);},[refresh]);
  useEffect(() => {
    let cancelled = false;
    if (!query) {setSearchResults(null); return;}
    const timer = setTimeout(async () => {
      try {
        const response = await requestJSON(`/api/discovery?q=${encodeURIComponent(query)}`);
        if (!cancelled) setSearchResults(response.services);
      } catch {if (!cancelled) setSearchResults(null);}
    },250);
    return () => {cancelled = true; clearTimeout(timer);};
  },[query,services]);
  const selectedURLs = selected ? JSON.stringify(selected.urls ?? [selected.url]) : "[]";
  const watchAnalysis = useCallback(async (service: string, urls: string[], submission?: object) => {
    jobMonitor.current?.abort();
    const monitor = new AbortController();
    jobMonitor.current = monitor;
    setBusy(true); setError(""); setFields([]); setResult(null); setJobMessage("");
    try {
      const value = await durableAnalysis(service, submission, urls, {signal:monitor.signal,onStatus:setJobMessage});
      if (!monitor.signal.aborted && value) setResult(value);
    } catch (error) {
      if (!monitor.signal.aborted) {
        setError((error as Error).message);
        setFields((error as Error & {fields?: FieldError[]}).fields ?? []);
      }
    } finally {
      if (!monitor.signal.aborted) {setBusy(false);setJobMessage("");}
    }
  },[]);
  useEffect(() => () => {jobMonitor.current?.abort();},[active]);
  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(""); setFields([]); setResult(null); setEndpoint(""); setCatalog([]); setDataset(null);
    const urls: string[] = JSON.parse(selectedURLs);
    if (!urls.length) {setLoading(false); return;}
    (async () => {
      for (const url of urls) {
        try {
          const value = await requestJSON(`${url.replace(/\/$/, "")}/api/stocks`);
          if (cancelled) return;
          setCatalog(value.stocks); setDataset(value.dataset); setEndpoint(url.replace(/\/$/, ""));
          setHoldings(previous => previous.length && previous.every(h => value.stocks.some((s: Stock) => s.symbol === h.symbol)) ? previous : value.stocks.slice(0,2).map((s: Stock,i: number) => ({symbol:s.symbol,weight:i===0?"60":"40"})));
          const dates = value.stocks as Stock[];
          setStart(previous => previous || dates.map(s => s.first_date).sort()[0]);
          setEnd(previous => previous || dates.map(s => s.last_date).sort().at(-1)!);
          setLoading(false); return;
        } catch { /* Try another registered instance if available. */ }
      }
      if (!cancelled) {setError("This service is currently unreachable. The other services remain available."); setLoading(false);}
    })();
    return () => {cancelled = true;};
  },[active,selectedURLs]);
  useEffect(() => {
    if (!endpoint) return;
    try {
      const urls: string[] = JSON.parse(selectedURLs);
      if (!urls.some(url => url.replace(/\/$/,"") === endpoint)) return;
      const pending = pendingAnalysis(active);
      if (pending) {
        // Show the original inputs beside the recovered result, not fresh defaults.
        const original = pending.body;
        if (Array.isArray(original.portfolio?.holdings)) {
          setHoldings(original.portfolio.holdings.map((h: {symbol: string; weight: number | null}) => ({symbol:h.symbol,weight:h.weight===null?"":String(h.weight)})));
          if (original.portfolio.capital !== undefined && original.portfolio.capital !== null) setCapital(String(original.portfolio.capital));
        } else if (Array.isArray(original.symbols)) {
          setHoldings(original.symbols.map((symbol: string) => ({symbol,weight:""})));
        }
        if (typeof original.start === "string") setStart(original.start);
        if (typeof original.end === "string") setEnd(original.end);
        void watchAnalysis(active,urls);
      }
    } catch {setError("Your browser blocked analysis recovery storage. Allow session storage to use recoverable analysis.");}
  },[active,endpoint,selectedURLs,watchAnalysis]);
  useEffect(() => {
    if (!result && !error) return;
    const target = document.getElementById(result ? "results-title" : "analysis-error");
    target?.focus({preventScroll:true});
    target?.scrollIntoView({block:"nearest",behavior:"instant"});
  },[result,error]);
  const choose = (id: string) => {if (id !== active) {jobMonitor.current?.abort();setBusy(false);setJobMessage("");setResult(null);}setOverview(false);setActive(id);window.history.replaceState(null,"",`/services/${id}`);requestAnimationFrame(() => {document.getElementById("workspace-title")?.focus({preventScroll:true});document.getElementById("workspace")?.scrollIntoView({block:"start",behavior:"instant"});});};
  const changeHolding = (index: number, patch: Partial<Holding>) => setHoldings(rows => rows.map((h,i) => i===index ? {...h,...patch} : h));
  const total = holdings.reduce((sum,h) => sum + Number(h.weight),0);
  const run = async (event: FormEvent) => {
    event.preventDefault();
    const portfolio = {weight_unit:"percent",currency:dataset?.currency,capital:capital.trim() === "" ? null : Number(capital), holdings:holdings.map(h => ({symbol:h.symbol,weight:h.weight.trim() === "" ? null : Number(h.weight)}))};
    const body = active === "s4" ? {symbols:holdings.map(h => h.symbol),start,end} : {portfolio,start,end};
    await watchAnalysis(active,JSON.parse(selectedURLs),body);
  };
  const usePortfolio = (p: Portfolio) => {setHoldings(p.holdings.map(h => ({symbol:h.symbol,weight:String(h.weight*100)})));setCapital(String(p.capital));choose("s2");};
  const matches = services.filter(service => {
    const display = descriptions[service.service_id];
    const terms = `${display?.label ?? ""} ${display?.short ?? ""} ${service.name} ${service.description} ${service.service_id}`;
    return terms.toLowerCase().includes(query.toLowerCase()) || Boolean(searchResults?.some(match => match.service_id === service.service_id));
  });
  const chosenStocks = catalog.filter(stock => holdings.some(holding => holding.symbol === stock.symbol));
  const coverageStart = chosenStocks.map(stock => stock.first_date).sort().at(-1);
  const coverageEnd = chosenStocks.map(stock => stock.last_date).sort()[0];
  const allocationError = fields.some(field => field.field.includes("weight") || field.field === "portfolio.holdings");
  const invalidField = (fragment: string) => fields.some(field => field.field.includes(fragment));
  const WorkspaceHeading = overview ? "h2" : "h1";
  const FormHeading = overview ? "h3" : "h2";
  const toolkit = <>
    <div className="section-title tools-heading"><div><h2>Your analysis toolkit</h2><p className="muted">Choose a view of your portfolio.</p></div><label className="search"><span aria-hidden="true"><InterfaceIcon name="search" /></span><input aria-label="Search services" placeholder="Search services…" value={query} onChange={e => setQuery(e.target.value)} /></label></div>
    {discoveryError && <div role="alert" className="error-box">{discoveryError} <button onClick={refresh}>Retry discovery</button></div>}
    <div className="tool-grid">{matches.map(service => <a href={`/services/${service.service_id}`} key={service.service_id} className={`tool-card ${active===service.service_id?"chosen":""}`} data-service={service.service_id} aria-current={active===service.service_id?"page":undefined} onClick={e => {e.preventDefault();choose(service.service_id);}}><div className="tool-card-top"><span className="tool-icon"><InterfaceIcon name={descriptions[service.service_id]?.icon ?? "portfolio"} /></span><span>{service.service_id.toUpperCase()} <InterfaceIcon className="tool-arrow" name="arrow-right" /></span></div><h3>{descriptions[service.service_id]?.label ?? service.name}</h3><p>{descriptions[service.service_id]?.short ?? service.description}</p><small><i className="live-dot"/>Available{service.instance_count>1?` · ${service.instance_count} instances`:""}</small></a>)}</div>
    {!matches.length && !discoveryError && <p role="status" className="empty">{registry==="connecting" ? "Finding available services…" : query ? "No services match your search." : "No services are currently registered. Start a service to make it available here."}</p>}
  </>;
  return <div className={`app-shell ${overview ? "overview-view" : "analysis-view"}`}><a className="skip-link" href="#workspace-title">Skip to analysis</a><aside className="sidebar"><Link className="brand" href="/" onClick={() => setOverview(true)}><span className="brand-symbol"><InterfaceIcon name="mark" /></span><span>portfolio<span className="brand-light">lab</span><small>ROOM TO EXPLORE</small></span></Link>
    <Link className={`nav-item ${overview ? "selected" : ""}`} href="/" onClick={() => setOverview(true)}><span><InterfaceIcon name="overview" /></span>Overview</Link>
    <nav aria-label="Analysis services">{Object.entries(descriptions).map(([id,info]) => <button key={id} className={`nav-item ${active===id?"active":""}`} aria-pressed={active===id} onClick={() => choose(id)}><span><InterfaceIcon name={info.icon} /></span>{info.label}{services.some(s=>s.service_id===id)&&<i className="live-dot" />}</button>)}</nav>
    <div className="sidebar-bottom"><div className="school-mark">15</div><div><strong>Group 15</strong><small>CS 4471A · Software Architectures</small></div></div></aside>
    <div className="main-shell"><header className="topbar"><span>Workspace <span className="crumb">/ Portfolio simulator</span></span><span className={`registry-badge ${registry==="unavailable"?"offline":""}`}><i />{registry==="primary"?"Primary registry online":registry==="backup"?"Backup registry active":registry==="unavailable"?"Discovery unavailable":"Connecting to registry"}</span></header>
    <main>{overview && <><div className="page-heading"><div><h1>Explore the possibilities.</h1><p className="intro">Build a portfolio. Look back in time. Understand the balance.</p></div><span className="project-tag">PORTFOLIO SIMULATOR</span></div>
    <section className="hero"><div><h2>What if you invested<br />a little differently?</h2><p>Turn a hypothetical allocation into a clearer view of historical returns, risk, and diversification.</p><button onClick={() => {choose("s1"); }}>Build your first portfolio <InterfaceIcon name="arrow-right" /></button></div><div className="hero-art" aria-hidden="true"><div className="orb orb-one"/><div className="orb orb-two"/><div className="mini-card"><span>PRICE-ONLY SIMULATION</span><svg viewBox="0 0 220 90"><path d="M0 80 L25 71 L40 74 L65 55 L80 60 L105 35 L130 43 L150 19 L170 27 L195 10 L220 0" fill="none" stroke="#315d44" strokeWidth="3"/></svg><div><strong>A portfolio, over time.</strong><span>Illustration · not a forecast.</span></div></div></div></section></>}

    {overview && toolkit}
    <section className="workspace" id="workspace" aria-labelledby="workspace-title"><div className="section-title"><div><WorkspaceHeading id="workspace-title" tabIndex={-1}>{descriptions[active].label}</WorkspaceHeading><p className="workspace-description">{descriptions[active].short}</p></div>{endpoint&&<a className="text-button" href={endpoint} target="_blank" rel="noreferrer">Open standalone service <InterfaceIcon name="arrow-up-right" /></a>}</div>
    {dataset?.synthetic && <div className="notice demo-notice"><strong>Demonstration dataset</strong><span>Synthetic prices for fictional stocks. Import an Alpha Vantage snapshot to analyze actual market history.</span></div>}
    {dataset && <p className="dataset-label">{dataset.source} <span> {dataset.year} · {dataset.currency} · Snapshot {dataset.sha256.slice(0,8)}</span></p>}
    {!selected ? <div className="empty">This service is not currently registered. Choose another available service.</div> : loading ? <div className="empty" role="status">Loading this service’s stock catalog…</div> : <form onSubmit={run}><div className="form-grid"><div><FormHeading>{active==="s4"?"Choose your stocks":"Choose your allocation"}</FormHeading><p className="muted">{active==="s4"?"Select at least two distinct stocks to compare.":"Choose stocks and assign a percentage to each holding."}</p><div className="holdings" role="group" aria-label="Portfolio holdings" aria-describedby={allocationError ? "analysis-error" : undefined}><div className="holding-labels"><span>STOCK SYMBOL</span>{active!=="s4"&&<span>ALLOCATION</span>}</div>{holdings.map((holding,i) => <div className="holding-row" key={i}><select aria-label={`Stock ${i+1}`} aria-invalid={invalidField("symbol") || undefined} aria-describedby={invalidField("symbol") ? "analysis-error" : undefined} value={holding.symbol} onChange={e => changeHolding(i,{symbol:e.target.value})}>{catalog.map(stock => <option key={stock.symbol} value={stock.symbol}>{stock.symbol}</option>)}</select>{active!=="s4"&&<label className="weight-input"><input aria-label={`Allocation ${i+1}`} aria-invalid={allocationError || undefined} aria-describedby={allocationError ? "analysis-error" : undefined} type="number" step="any" value={holding.weight} onChange={e => changeHolding(i,{weight:e.target.value})}/><span>%</span></label>}<button type="button" className="remove" aria-label={`Remove stock ${i+1}`} onClick={() => setHoldings(rows => rows.filter((_,j) => j!==i))}><InterfaceIcon name="close" /></button></div>)}</div><button type="button" className="add-stock" onClick={() => {const stock=catalog.find(s=>!holdings.some(h=>h.symbol===s.symbol));if(stock)setHoldings(rows=>[...rows,{symbol:stock.symbol,weight:""}]);}} disabled={holdings.length>=catalog.length}><InterfaceIcon name="plus" /> Add stock</button>{active!=="s4"&&<div className={`allocation-total ${Math.abs(total-100)>.01?"incomplete":""}`}><span>Total allocation</span><strong>{Number.isFinite(total)?total.toFixed(2):"—"}% <small>/ 100%</small></strong></div>}</div><div className="settings"><FormHeading>{["s2","s3","s4"].includes(active)?"Set your time horizon":active === "s5" ? "About this analysis" : "Initial investment"}</FormHeading><p className="muted">{["s2","s3","s4"].includes(active)?"We’ll use common valid dates within your range.":active === "s5" ? "Measured from your starting allocation." : "The amount allocated across your selected stocks."}</p>{active!=="s4"&&active!=="s5"&&<label>Initial investment <span className="currency">{dataset?.currency}</span><input aria-label="Initial investment" aria-invalid={invalidField("capital") || undefined} aria-describedby={invalidField("capital") ? "analysis-error" : undefined} type="number" step="any" value={capital} onChange={e=>setCapital(e.target.value)}/></label>}{["s2","s3","s4"].includes(active)&&<div className="date-inputs"><label>Start date<input type="date" aria-invalid={invalidField("start") || undefined} aria-describedby={invalidField("start") ? "analysis-error" : "date-coverage"} value={start} onChange={e=>setStart(e.target.value)}/></label><label>End date<input type="date" aria-invalid={invalidField("end") || undefined} aria-describedby={invalidField("end") ? "analysis-error" : "date-coverage"} value={end} onChange={e=>setEnd(e.target.value)}/></label></div>}{["s2","s3","s4"].includes(active) && <p className="coverage" id="date-coverage">{coverageStart && coverageEnd && coverageStart <= coverageEnd ? <>Selected stocks overlap from <strong>{dateLabel(coverageStart)}</strong> to <strong>{dateLabel(coverageEnd)}</strong>. Missing price dates are excluded.</> : "Select stocks with overlapping price history."}</p>}<div className="assumptions"><InterfaceIcon name="info" /><p>{active==="s5"?"Diversification uses initial weights. No price history or sector classification is needed.":"Fractional holdings. Buy once and hold. Price changes only, excluding fees, taxes, dividends, and rebalancing."}</p></div></div></div>
    <div aria-live="polite">{busy && jobMessage && <p className="muted" role="status">{jobMessage}</p>}{error&&<div className="error-box" id="analysis-error" role="alert" tabIndex={-1}><strong>{fields.length ? "Review your portfolio inputs" : error}</strong>{fields.length>0&&<ul>{fields.map((field,i)=><li key={i}><b>{fieldLabel(field.field)}:</b> {field.message}</li>)}</ul>}</div>}</div>
    <p className="sr-only" role="status">{result ? "Analysis complete. Results are ready below." : ""}</p><div className="form-footer"><span>Your hypothetical portfolio. No real trades.</span><button className="primary" disabled={busy||!endpoint} type="submit">{busy?"Calculating…":active==="s1"?"Build portfolio":"Run analysis"} <InterfaceIcon name="arrow-right" /></button></div></form>}
    </section>{result&&<Results envelope={result} usePortfolio={usePortfolio}/>}
    {!overview && toolkit}
    <SystemAvailability services={services} registry={registry} checkedAt={checkedAt} lastSuccess={lastSuccess} leaseTTL={leaseTTL} refreshing={refreshing} onRefresh={() => {void refresh();}} />
    <footer className="page-footer"><span><b>portfolio</b>lab · Built for learning.</span><span>Historical simulations do not predict future results.</span></footer></main></div></div>;
}
