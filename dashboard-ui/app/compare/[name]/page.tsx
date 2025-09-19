"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import { motion } from "framer-motion";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from "recharts";

function Loader() {
  return (
    <div className="flex items-center gap-2 text-muted">
      <div className="h-2 w-2 animate-ping rounded-full bg-accent"></div>
      <div className="h-2 w-2 animate-ping rounded-full bg-accent [animation-delay:150ms]"></div>
      <div className="h-2 w-2 animate-ping rounded-full bg-accent [animation-delay:300ms]"></div>
      <span>Loading compare…</span>
    </div>
  );
}

export default function ComparePage() {
  const params = useParams();
  const name = params?.name as string;
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const res = await fetch(`http://127.0.0.1:8000/compare-json/${name}`);
        if (!res.ok) throw new Error(`Failed to load: ${res.status}`);
        const json = await res.json();
        if (!cancelled) setData(json);
      } catch (e: any) {
        if (!cancelled) setError(e.message || String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    if (name) load();
    return () => { cancelled = true; };
  }, [name]);

  const deltas = (data?.deltas as any[]) || [];
  const promptA = data?.prompt_a ?? {};
  const promptB = data?.prompt_b ?? {};

  const scoreSeries = useMemo(() => {
    const rows = [...deltas];
    rows.sort((a: any, b: any) => (b.score_delta ?? 0) - (a.score_delta ?? 0));
    return rows.map((r: any) => ({ scenario: r.scenario_id, delta: Number(r.score_delta ?? 0) }));
  }, [deltas]);

  if (error) return <div className="p-8 text-rose-400">Failed to load compare: {error}</div>;
  if (loading) return <div className="p-8"><Loader /></div>;

  return (
    <div className="min-h-screen px-8 py-10 text-white/90">
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="rounded-2xl border border-border bg-gradient-to-b from-panel to-panel2 p-6 shadow-panel">
        <div className="text-xs uppercase tracking-wider text-muted">Prompt Compare</div>
        <div className="mt-2 text-2xl md:text-3xl font-semibold break-all">{name}</div>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
            <div className="text-xs text-muted">Prompt A</div>
            <div className="mt-1 text-sm">tag: <span className="font-semibold">{promptA?.tag ?? '-'}</span></div>
            <div className="text-sm">hash: <span className="font-mono">{promptA?.hash ?? '-'}</span></div>
            <div className="text-xs text-muted mt-1">{promptA?.preview ?? ''}</div>
          </div>
          <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
            <div className="text-xs text-muted">Prompt B</div>
            <div className="mt-1 text-sm">tag: <span className="font-semibold">{promptB?.tag ?? '-'}</span></div>
            <div className="text-sm">hash: <span className="font-mono">{promptB?.hash ?? '-'}</span></div>
            <div className="text-xs text-muted mt-1">{promptB?.preview ?? ''}</div>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
            <div className="text-sm text-muted">Score Delta by Scenario (B - A)</div>
            <div className="mt-3 h-64 w-full">
              {scoreSeries.length === 0 ? (
                <div className="text-xs text-muted">No scenarios found.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={scoreSeries} layout="vertical">
                    <CartesianGrid stroke="#1a1b25" horizontal={false} />
                    <XAxis type="number" stroke="#889" domain={[-1,1]} tickLine={false} axisLine={{ stroke: '#223' }} />
                    <YAxis type="category" dataKey="scenario" width={160} stroke="#889" tickLine={false} axisLine={{ stroke: '#223' }} />
                    <Tooltip contentStyle={{ background: '#0f1018', border: '1px solid #25273a' }} cursor={{ fill: '#11131c' }} />
                    <Bar dataKey="delta" fill="#7aa2ff" radius={[0,6,6,0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-border bg-[#0e0f15] p-4">
            <div className="text-sm text-muted">Summary</div>
            <div className="mt-3 space-y-1 text-sm">
              <div>Total scenarios: <strong>{deltas.length}</strong></div>
              <div>Improved (delta &gt; 0): <strong>{deltas.filter((d: any) => (d.score_delta ?? 0) > 0).length}</strong></div>
              <div>Regressed (delta &lt; 0): <strong>{deltas.filter((d: any) => (d.score_delta ?? 0) < 0).length}</strong></div>
            </div>
          </div>
        </div>

        <div className="mt-6 rounded-xl border border-border bg-[#0e0f15] p-4">
          <div className="text-sm text-muted">Details</div>
          <div className="mt-3 overflow-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-muted">
                  <th className="text-left p-2">Scenario</th>
                  <th className="text-right p-2">Score A</th>
                  <th className="text-right p-2">Score B</th>
                  <th className="text-right p-2">Delta</th>
                  <th className="text-right p-2">Cost A</th>
                  <th className="text-right p-2">Cost B</th>
                  <th className="text-right p-2">Δ Cost</th>
                </tr>
              </thead>
              <tbody>
                {deltas.map((d: any) => (
                  <tr key={d.scenario_id} className="border-t border-border/60">
                    <td className="p-2 font-medium">{d.scenario_id}</td>
                    <td className="p-2 text-right">{Number(d.score_a ?? 0).toFixed(3)}</td>
                    <td className="p-2 text-right">{Number(d.score_b ?? 0).toFixed(3)}</td>
                    <td className={`p-2 text-right ${Number(d.score_delta ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>{Number(d.score_delta ?? 0).toFixed(3)}</td>
                    <td className="p-2 text-right">${Number(d.cost_a ?? 0).toFixed(6)}</td>
                    <td className="p-2 text-right">${Number(d.cost_b ?? 0).toFixed(6)}</td>
                    <td className={`p-2 text-right ${Number(d.cost_delta ?? 0) >= 0 ? 'text-rose-300' : 'text-emerald-300'}`}>${Number(d.cost_delta ?? 0).toFixed(6)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </motion.div>
    </div>
  );
} 