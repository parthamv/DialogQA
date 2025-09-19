"use client"

import React, { useEffect, useMemo, useState } from "react"
import { useParams, useRouter } from "next/navigation"
import { motion, AnimatePresence } from "framer-motion"
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts'

interface Step {
  step_index: number
  user_utterance: string
  sut_response: string
  contains_pass: boolean | null
  goal_progress: number
  latency_ms?: number
  tokens_total?: number
  cost_usd?: number
}

interface ScenarioResult {
  scenario_id: string
  persona_name?: string
  steps: Step[]
  goal_achieved: boolean
  score: number
  deepeval_scores?: Record<string, number>
}

interface ReportData {
  summary: { total: number; achieved: number; avg_score: number }
  details: { title: string; results: ScenarioResult[] }
}

function Loader() {
  return (
    <div className="flex items-center gap-2 text-muted">
      <div className="h-2 w-2 animate-ping rounded-full bg-accent"></div>
      <div className="h-2 w-2 animate-ping rounded-full bg-accent [animation-delay:150ms]"></div>
      <div className="h-2 w-2 animate-ping rounded-full bg-accent [animation-delay:300ms]"></div>
      <span>Loading report…</span>
    </div>
  )
}

export default function ReportPage() {
  const params = useParams();
  const router = useRouter();
  const name = params?.name as string;
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [promptA, setPromptA] = useState<string>('You are a helpful assistant.');
  const [promptB, setPromptB] = useState<string>('You are a brief, precise assistant.');
  const [showSynth, setShowSynth] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function fetchData() {
      try {
        const res = await fetch(`http://127.0.0.1:8000/report-json/${name}`);
        if (!res.ok) throw new Error(`Failed to load report: ${res.status}`);
        const json = await res.json();
        if (!cancelled) setData(json);
      } catch (e: any) {
        if (!cancelled) setError(e.message || String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    if (name) fetchData();
    return () => { cancelled = true; };
  }, [name]);

  const summary = data?.summary ?? {};
  const totals = summary?.totals ?? {};
  const budgets = summary?.budgets ?? {};
  const alerts: string[] = summary?.alerts ?? [];

  const details = data?.details as { title: string; results: ScenarioResult[] }

  const achievements = useMemo(() => {
    const total: number = (summary as any)?.total ?? 0;
    const achieved: number = (summary as any)?.achieved ?? 0;
    return [
      { label: 'Achieved', value: achieved },
      { label: 'Failed', value: Math.max(0, total - achieved) },
    ];
  }, [summary])

  const metricAverages = useMemo(() => {
    const results: ScenarioResult[] = (details?.results ?? []) as ScenarioResult[];
    const keys = Array.from(new Set(results.flatMap((r: ScenarioResult) => Object.keys(r.deepeval_scores || {}))));
    return keys.map((k: string) => {
      const vals: number[] = results
        .map((r: ScenarioResult) => (r.deepeval_scores || {})[k])
        .filter((x: any): x is number => typeof x === 'number');
      const avg = vals.length ? vals.reduce((a: number, b: number) => a + b, 0) / vals.length : 0;
      return { metric: k, avg };
    });
  }, [details])

  // Synthesis insights (UI-only heuristic based on scenario_id suffixes)
  const synthInfo = useMemo(() => {
    const results: ScenarioResult[] = (details?.results ?? []) as ScenarioResult[];
    const paraRe = /_para\d+$/;
    const styleRe = /_style_([^_]+)$/;
    const locRe = /_loc_([^_]+)$/;
    const stripSuffix = (id: string) => id.replace(paraRe, '').replace(styleRe, '').replace(locRe, '');

    let paraphrase = 0, style = 0, locale = 0;
    const styleCounts: Record<string, number> = {};
    const localeCounts: Record<string, number> = {};
    const groups: Record<string, { ids: string[]; types: string[] } > = {};

    for (const r of results) {
      const id = r.scenario_id;
      const base = stripSuffix(id);
      const types: string[] = [];
      if (paraRe.test(id)) { paraphrase += 1; types.push('para'); }
      const s = id.match(styleRe)?.[1];
      if (s) { style += 1; types.push(`style:${s}`); styleCounts[s] = (styleCounts[s]||0)+1; }
      const l = id.match(locRe)?.[1];
      if (l) { locale += 1; types.push(`loc:${l}`); localeCounts[l] = (localeCounts[l]||0)+1; }
      if (!groups[base]) groups[base] = { ids: [], types: [] };
      groups[base].ids.push(id);
      groups[base].types.push(...types);
    }

    // Preview: pick step-0 utterances for each group
    const previews = Object.entries(groups).map(([base, g]) => {
      const items = results.filter(r => stripSuffix(r.scenario_id) === base);
      const sample = items.slice(0, 4).map(r => ({ id: r.scenario_id, u0: r.steps[0]?.user_utterance || '' }));
      return { base, count: g.ids.length, items: sample };
    }).sort((a,b)=>a.base.localeCompare(b.base));

    return { counts: { paraphrase, style, locale }, styleCounts, localeCounts, groups, previews };
  }, [details]);

  if (error) return <div className="text-rose-400">Failed to load report: {error}</div>
  if (loading) return <Loader />

  return (
    <div className="min-h-screen px-8 py-10 text-white/90">
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="rounded-2xl border border-border bg-gradient-to-b from-panel to-panel2 p-6 shadow-panel">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div>
            <div className="text-xs uppercase tracking-wider text-muted">Report</div>
            <div className="mt-2 text-2xl md:text-3xl font-semibold">{details!.title}</div>
            <div className="mt-1 text-sm text-muted">{name}</div>
          </div>
          <div className="flex items-center gap-2">
            <motion.button
              initial={{ opacity: 0, scale: 0.98 }}
              animate={{ opacity: 1, scale: 1 }}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="rounded-xl bg-gradient-to-r from-accent to-accent2 px-4 py-2 text-sm font-semibold text-white shadow-panel hover:brightness-105"
              onClick={() => router.push('/compare/compare_tmp.json')}
            >
              View A/B Compare
            </motion.button>
            <motion.button
              initial={{ opacity: 0, scale: 0.98 }}
              animate={{ opacity: 1, scale: 1 }}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="rounded-xl border border-border bg-[#0e0f15] px-4 py-2 text-sm font-semibold hover:border-accent"
              onClick={() => setShowSynth(v => !v)}
            >
              {showSynth ? 'Hide' : 'Auto-Synthesis Insights'}
            </motion.button>
          </div>
        </div>

        <AnimatePresence>
          {showSynth && (
            <motion.div initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} className="mt-4 rounded-xl border border-border bg-[#0e0f15] p-4">
              <div className="text-sm text-muted">Auto-Synthesis Summary</div>
              <div className="mt-2 grid grid-cols-1 md:grid-cols-3 gap-3 text-sm">
                <div className="rounded-lg border border-border p-3">
                  <div>Paraphrase variants: <strong>{synthInfo.counts.paraphrase}</strong></div>
                  <div>Style variants: <strong>{synthInfo.counts.style}</strong></div>
                  <div>Locale variants: <strong>{synthInfo.counts.locale}</strong></div>
                </div>
                <div className="rounded-lg border border-border p-3">
                  <div className="text-xs text-muted">Styles</div>
                  <div className="mt-1 flex flex-wrap gap-2">
                    {Object.entries(synthInfo.styleCounts).length === 0 ? (<span className="text-muted text-xs">-</span>) : (
                      Object.entries(synthInfo.styleCounts).map(([k,v]) => (
                        <span key={k} className="rounded-full border border-border px-2 py-0.5 text-xs">{k}: {v}</span>
                      ))
                    )}
                  </div>
                </div>
                <div className="rounded-lg border border-border p-3">
                  <div className="text-xs text-muted">Locales</div>
                  <div className="mt-1 flex flex-wrap gap-2">
                    {Object.entries(synthInfo.localeCounts).length === 0 ? (<span className="text-muted text-xs">-</span>) : (
                      Object.entries(synthInfo.localeCounts).map(([k,v]) => (
                        <span key={k} className="rounded-full border border-border px-2 py-0.5 text-xs">{k}: {v}</span>
                      ))
                    )}
                  </div>
                </div>
              </div>
              <div className="mt-3 text-sm">
                <div className="text-xs text-muted">Groups (sample of step 1 utterances)</div>
                <div className="mt-2 grid grid-cols-1 md:grid-cols-2 gap-3">
                  {synthInfo.previews.map(g => (
                    <div key={g.base} className="rounded-lg border border-border p-3">
                      <div className="font-medium">{g.base}</div>
                      <div className="text-xs text-muted">variants: {g.count}</div>
                      <ol className="mt-2 space-y-1 text-xs">
                        {g.items.map(it => (
                          <li key={it.id} className="rounded border border-border p-2">
                            <div className="font-mono text-[11px] text-muted">{it.id}</div>
                            <div className="mt-1">{it.u0}</div>
                          </li>
                        ))}
                      </ol>
                    </div>
                  ))}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
            <div className="text-xs text-muted">Total Scenarios</div>
            <div className="mt-1 text-2xl font-semibold">{summary!.total}</div>
          </div>
          <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
            <div className="text-xs text-muted">Achieved</div>
            <div className="mt-1 text-2xl font-semibold text-emerald-400">{summary!.achieved}</div>
          </div>
          <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
            <div className="text-xs text-muted">Avg Score</div>
            <div className="mt-1 text-2xl font-semibold">{Number((summary as any)?.avg_score ?? 0).toFixed(3)}</div>
          </div>
        </div>

        {/* A/B Prompt Runner */}
        <div className="mt-4 rounded-xl border border-border bg-[#0e0f15] p-4">
          <div className="text-xs uppercase tracking-wider text-muted">A/B Prompt Test</div>
          <form action="http://127.0.0.1:8000/compare-run" method="post" encType="multipart/form-data" className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
            <input type="hidden" name="ui_redirect" value="1" />
            <div className="md:col-span-2">
              <label className="mb-1 block text-sm text-muted">Playbook JSON</label>
              <input name="playbook" type="file" accept="application/json" required className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">Prompt A</label>
              <textarea name="prompt_a" rows={3} className="w-full rounded-lg border border-border bg-[#0b0b0f] p-3 text-sm outline-none focus:border-accent" value={promptA} onChange={(e)=>setPromptA(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">Prompt B</label>
              <textarea name="prompt_b" rows={3} className="w-full rounded-lg border border-border bg-[#0b0b0f] p-3 text-sm outline-none focus:border-accent" value={promptB} onChange={(e)=>setPromptB(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">OpenAI Model</label>
              <input name="openai_model" defaultValue="gpt-4o-mini" className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">Personas (optional, comma-separated)</label>
              <input name="personas" placeholder="e.g. Retail, SME" className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" />
            </div>
            <div className="md:col-span-2 flex items-center justify-between">
              <div className="text-xs text-muted">Upload the same playbook used for this report to compare prompts A vs B.</div>
              <motion.button
                type="submit"
                initial={{ opacity: 0, scale: 0.98 }}
                animate={{ opacity: 1, scale: 1 }}
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="rounded-xl bg-gradient-to-r from-accent to-accent2 px-4 py-2 text-sm font-semibold text-white shadow-panel hover:brightness-105"
              >
                Run A/B →
              </motion.button>
            </div>
          </form>
        </div>

        {/* Totals / Budgets / Alerts strip */}
        <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="rounded-lg border border-white/10 bg-white/5 p-4">
            <div className="text-sm uppercase tracking-wide text-white/60">Totals</div>
            <div className="mt-1 text-sm">Latency: <span className="font-semibold">{Number(totals?.latency_ms ?? 0).toFixed(1)} ms</span></div>
            <div className="text-sm">Tokens: <span className="font-semibold">{totals.tokens ?? 0}</span></div>
            <div className="text-sm">Cost: <span className="font-semibold">${totals.cost_usd ?? 0}</span></div>
          </div>
          <div className="rounded-lg border border-white/10 bg-white/5 p-4">
            <div className="text-sm uppercase tracking-wide text-white/60">Budgets</div>
            <div className="mt-1 text-sm">Latency: <span className="font-semibold">{budgets.latency_ms ?? "-"} ms</span></div>
            <div className="text-sm">Tokens: <span className="font-semibold">{budgets.tokens ?? "-"}</span></div>
            <div className="text-sm">Cost: <span className="font-semibold">{budgets.cost_usd ?? "-"}</span></div>
          </div>
          <div className={`rounded-lg border p-4 ${alerts.length ? "border-red-400/40 bg-red-400/10" : "border-white/10 bg-white/5"}`}>
            <div className="text-sm uppercase tracking-wide text-white/60">Alerts</div>
            <div className="mt-1 text-sm">{alerts.length ? alerts.join(", ") : "none"}</div>
          </div>
        </div>

        <div className="mt-6">
          <div className="text-xs uppercase tracking-wider text-muted">Overview</div>
          <div className="mt-3 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
              <div className="text-sm text-muted">Scenario Outcomes</div>
              <div className="mt-3 h-48 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={achievements}>
                    <CartesianGrid stroke="#1a1b25" vertical={false} />
                    <XAxis dataKey="label" stroke="#889" tickLine={false} axisLine={{ stroke: '#223' }} />
                    <YAxis stroke="#889" tickLine={false} axisLine={{ stroke: '#223' }} allowDecimals={false} />
                    <Tooltip contentStyle={{ background: '#0f1018', border: '1px solid #25273a' }} cursor={{ fill: '#11131c' }} />
                    <Bar dataKey="value" fill="#7aa2ff" radius={[6,6,0,0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
              <div className="text-sm text-muted">Average Scores by Metric</div>
              <div className="mt-3 h-48 w-full">
                {metricAverages.length === 0 ? (
                  <div className="text-xs text-muted">No DeepEval scores recorded.</div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={metricAverages} layout="vertical">
                      <CartesianGrid stroke="#1a1b25" horizontal={false} />
                      <XAxis type="number" stroke="#889" domain={[0,1]} tickLine={false} axisLine={{ stroke: '#223' }} />
                      <YAxis type="category" dataKey="metric" width={140} stroke="#889" tickLine={false} axisLine={{ stroke: '#223' }} />
                      <Tooltip contentStyle={{ background: '#0f1018', border: '1px solid #25273a' }} cursor={{ fill: '#11131c' }} />
                      <Bar dataKey="avg" fill="#6fffe9" radius={[0,6,6,0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>
          </div>
        </div>
      </motion.div>

      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mt-6 rounded-2xl border border-border bg-gradient-to-b from-panel to-panel2 p-6 shadow-panel">
        <div className="text-xs uppercase tracking-wider text-muted">Scenarios</div>
        <div className="mt-3 space-y-4">
          {(details!.results as ScenarioResult[]).map((r: ScenarioResult) => (
            <motion.div key={r.scenario_id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }} className="rounded-xl border border-border bg-[#0e0f15] p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-medium">{r.scenario_id}</div>
                <div className="text-sm text-muted">{r.persona_name || ''}</div>
                <div className={"text-sm " + (r.goal_achieved ? 'text-emerald-400' : 'text-rose-400')}>{r.goal_achieved ? 'Achieved' : 'Not achieved'}</div>
                <div className="text-sm">Score: <strong>{r.score.toFixed(3)}</strong></div>
              </div>
              <div className="mt-2 text-sm">
                <div className="mb-1 text-muted">DeepEval</div>
                {r.deepeval_scores && Object.keys(r.deepeval_scores).length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(r.deepeval_scores).map(([k, v]) => {
                      const glow = typeof v === 'number' && v >= 0.8 ? 'shadow-[0_0_20px_rgba(36,209,181,0.2)]' : v >= 0.5 ? 'shadow-[0_0_20px_rgba(122,162,255,0.15)]' : 'shadow-[0_0_20px_rgba(244,63,94,0.15)]'
                      return (
                        <span key={k} className={`rounded-full border border-border bg-[#0f1020] px-3 py-1 text-sm md:text-base ${glow}`}>
                          <strong>{k}</strong>: {Number(v).toFixed(3)}
                        </span>
                      )
                    })}
                  </div>
                ) : (
                  <div className="text-muted">-</div>
                )}
              </div>
              <div className="mt-3 text-sm">
                <div className="mb-1 text-muted">Steps</div>
                <ol className="space-y-2">
                  {r.steps.map((s: Step) => (
                    <li key={s.step_index} className="rounded-lg border border-border p-3">
                      <div><span className="text-muted">User:</span> <code className="text-base">{s.user_utterance}</code></div>
                      <div className="mt-1"><span className="text-muted">SUT:</span> <code className="text-base">{s.sut_response}</code></div>
                      <div className="mt-1 text-muted">contains_pass: {s.contains_pass === null ? '-' : String(s.contains_pass)} · progress: {s.goal_progress.toFixed(3)}</div>
                      <div className="mt-1 text-xs text-muted">latency: {Number(s.latency_ms ?? 0).toFixed(1)} ms · tokens: {s.tokens_total ?? 0} · cost: ${ Number(s.cost_usd ?? 0).toFixed(6) }</div>
                    </li>
                  ))}
                </ol>
              </div>
            </motion.div>
          ))}
        </div>
      </motion.div>
    </div>
  )
} 