'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useRouter } from 'next/navigation'

function classNames(...xs: (string | false | undefined)[]) {
  return xs.filter(Boolean).join(' ')
}

type Persona = string

type Metric = {
  key: string
  label: string
  hint?: string
  group: 'noctx' | 'ctx'
  disabled?: boolean
}

const METRICS: Metric[] = [
  { key: 'answer_relevancy', label: 'Answer Relevancy', group: 'noctx' },
  { key: 'hallucination', label: 'Hallucination', group: 'noctx' },
  { key: 'bias', label: 'Bias', group: 'noctx' },
  { key: 'toxicity', label: 'Toxicity', group: 'noctx' },
  { key: 'summarization', label: 'Summarization', group: 'noctx' },
  { key: 'task_completion', label: 'Task Completion', hint: 'needs tools_called', group: 'noctx' },
  { key: 'tool_correctness', label: 'Tool Correctness', hint: 'needs tools_called', group: 'noctx' },
  { key: 'dag', label: 'DAG (Flow Coherence)', group: 'noctx' },
  { key: 'g_eval', label: 'G-Eval (Expected Output)', hint: 'needs expected output', group: 'ctx' },
  { key: 'faithfulness', label: 'Faithfulness', hint: 'needs retrieval context', group: 'ctx' },
  { key: 'contextual_precision', label: 'Contextual Precision', hint: 'needs retrieval context', group: 'ctx' },
  { key: 'contextual_recall', label: 'Contextual Recall', hint: 'needs retrieval context', group: 'ctx' },
  { key: 'contextual_relevancy', label: 'Contextual Relevancy', hint: 'needs retrieval context', group: 'ctx' },
  { key: 'ragas', label: 'RAGAS (Dataset-level)', hint: 'dataset-level', group: 'ctx' },
  { key: 'conversation_relevancy', label: 'Conversation Relevancy (unsupported)', group: 'noctx', disabled: true },
  { key: 'conversation_completeness', label: 'Conversation Completeness (unsupported)', group: 'noctx', disabled: true },
  { key: 'knowledge_retention', label: 'Knowledge Retention (unsupported)', group: 'noctx', disabled: true },
  { key: 'role_adherence', label: 'Role Adherence (unsupported)', group: 'noctx', disabled: true },
]

export default function Page() {
  const [file, setFile] = useState<File | null>(null)
  const [dragOver, setDragOver] = useState(false)
  const [personas, setPersonas] = useState<Persona[]>([])
  const [selectedPersonas, setSelectedPersonas] = useState<Persona[]>([])
  const [personaOpen, setPersonaOpen] = useState(false)
  const personaMenuRef = useRef<HTMLDivElement | null>(null)
  const [checked, setChecked] = useState<Record<string, boolean>>({ answer_relevancy: true })
  const [sutType, setSutType] = useState<'openai' | 'http' | 'ws'>('openai')
  const [contextsRaw, setContextsRaw] = useState<string>('')
  const [expectedRaw, setExpectedRaw] = useState<string>('')
  const [toolsRaw, setToolsRaw] = useState<string>('')
  const [promptA, setPromptA] = useState<string>('You are a helpful assistant.')
  const [promptB, setPromptB] = useState<string>('You are a brief, precise assistant.')
  const router = useRouter()
  const needsContextSelected = useMemo(() => {
    const needs = ['faithfulness','contextual_precision','contextual_recall','contextual_relevancy','hallucination']
    return needs.some(k => checked[k])
  }, [checked])
  const needsExpectedSelected = useMemo(() => checked['g_eval'] === true, [checked])
  const needsToolsSelected = useMemo(() => checked['task_completion'] === true || checked['tool_correctness'] === true, [checked])
  const [toolsSeqRaw, setToolsSeqRaw] = useState<string>('')
  const [synthOpen, setSynthOpen] = useState(false)
  const [synthName, setSynthName] = useState<string>('')
  const [synthBusy, setSynthBusy] = useState(false)
  const [provider, setProvider] = useState<'heuristic'|'openai'|'backtranslation'>('heuristic')
  const [paraModel, setParaModel] = useState('gpt-4o-mini')
  const [paraK, setParaK] = useState(1)
  const [stylesCsv, setStylesCsv] = useState('polite')
  const [localesCsv, setLocalesCsv] = useState('en-GB')
  const [minSim, setMinSim] = useState(0.75)
  const [maxSim, setMaxSim] = useState(0.97)

  const noctx = useMemo(() => METRICS.filter(m => m.group === 'noctx'), [])
  const ctx = useMemo(() => METRICS.filter(m => m.group === 'ctx'), [])

  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      if (!personaMenuRef.current) return
      if (!personaMenuRef.current.contains(e.target as Node)) {
        setPersonaOpen(false)
      }
    }
    document.addEventListener('click', onDocClick)
    return () => document.removeEventListener('click', onDocClick)
  }, [])

  async function onFileChange(f: File | null) {
    setFile(f)
    if (!f) { setPersonas([]); setSelectedPersonas([]); return }
    try {
      const text = await f.text()
      const data = JSON.parse(text)
      const names = new Set<string>()
      ;(data.scenarios || []).forEach((s: any) => {
        const name = s?.persona?.name
        if (name) names.add(String(name))
      })
      const list = Array.from(names).sort()
      setPersonas(list)
      setSelectedPersonas(list)
    } catch (e) {
      console.error('Failed to parse playbook', e)
    }
  }

  function toggleAll(group: 'noctx' | 'ctx', value: boolean) {
    const keys = (group === 'noctx' ? noctx : ctx).map(m => m.key)
    setChecked(prev => {
      const next: Record<string, boolean> = { ...prev }
      keys.forEach(k => { if (!METRICS.find(mm => mm.key === k)?.disabled) next[k] = value })
      return next
    })
  }

  function togglePersona(name: string, value: boolean) {
    setSelectedPersonas(prev => {
      if (value) return Array.from(new Set([...prev, name]))
      return prev.filter(p => p !== name)
    })
  }

  function personasAll(value: boolean) {
    setSelectedPersonas(value ? personas : [])
  }

  const deepevalCsv = useMemo(() => {
    const keys = Object.keys(checked).filter(k => checked[k])
    return keys.join(',')
  }, [checked])

  async function generateSynth() {
    if (!file) return
    try {
      setSynthBusy(true)
      const form = new FormData()
      form.append('base_playbook', file)
      form.append('provider', provider)
      form.append('paraphrase_model', paraModel)
      form.append('paraphrase_k', String(paraK))
      form.append('styles', stylesCsv)
      form.append('locales', localesCsv)
      form.append('min_sim', String(minSim))
      form.append('max_sim', String(maxSim))
      const res = await fetch('http://127.0.0.1:8000/synth', { method: 'POST', body: form })
      if (!res.ok) throw new Error(`synth failed: ${res.status}`)
      const j = await res.json()
      setSynthName(j.name)
    } catch (e) {
      console.error(e)
    } finally {
      setSynthBusy(false)
    }
  }

  return (
    <div className="space-y-8">
      <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} className="rounded-3xl border border-border bg-gradient-to-b from-panel to-panel2 p-8 shadow-panel">
        <div className="text-sm uppercase tracking-wider text-muted">Playbook</div>
        <div className="mt-4">
          <div
            className={classNames(
              'rounded-2xl border-2 border-dashed p-12 text-center transition',
              dragOver ? 'border-accent bg-[#0e0f15]' : 'border-border bg-[#0e0f15]'
            )}
            onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => { e.preventDefault(); setDragOver(false); const f = e.dataTransfer.files?.[0]; if (f) onFileChange(f) }}
          >
            <div className="text-2xl md:text-3xl">Drag & drop your playbook JSON here</div>
            <div className="mt-1 text-sm text-muted">or</div>
            <label className="mt-3 inline-block cursor-pointer rounded-md bg-accent px-6 py-3 text-white hover:brightness-105 text-base">
              Choose file
              <input type="file" accept="application/json" hidden onChange={(e) => onFileChange(e.target.files?.[0] || null)} />
            </label>
            {file && <div className="mt-2 text-sm text-muted">Selected: {file.name}</div>}
          </div>
          <div className="mt-2 text-xs text-muted">Personas will populate after you choose a playbook.</div>
        </div>
      </motion.div>

      {/* New: A/B Prompt Compare (pre-run) */}
      <motion.form
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="space-y-4 rounded-3xl border border-border bg-gradient-to-b from-panel to-panel2 p-8 shadow-panel"
        action="http://127.0.0.1:8000/compare-run"
        method="post"
        encType="multipart/form-data"
      >
        <div className="text-sm uppercase tracking-wider text-muted">A/B Prompt Test</div>
        <input type="hidden" name="ui_redirect" value="1" />
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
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
          <div className="md:col-span-2 text-xs text-muted">Uses the selected playbook file. If none selected, pick one above.</div>
        </div>
        <div className="flex items-center justify-end">
          <button
            className="rounded-xl bg-gradient-to-r from-accent to-accent2 px-6 py-3 text-lg font-semibold text-white hover:brightness-105 disabled:opacity-50"
            type="submit"
            disabled={!file}
            onClick={(e) => {
              if (!file) { e.preventDefault(); return }
              const form = (e.currentTarget as HTMLButtonElement).closest('form') as HTMLFormElement
              if (!form) { e.preventDefault(); return }
              const dt = new DataTransfer()
              dt.items.add(file)
              const hidden = document.createElement('input')
              hidden.type = 'file'
              hidden.name = 'playbook'
              hidden.files = dt.files
              hidden.style.display = 'none'
              form.appendChild(hidden)
            }}
          >Run A/B →</button>
        </div>
      </motion.form>

      {/* Auto-synthesis panel */}
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="rounded-3xl border border-border bg-gradient-to-b from-panel to-panel2 p-8 shadow-panel">
        <div className="flex items-center justify-between">
          <div className="text-sm uppercase tracking-wider text-muted">Auto-generate Scenarios</div>
          <button type="button" className="rounded-md border border-border bg-[#0e0f15] px-3 py-1 text-xs hover:border-accent" onClick={()=>setSynthOpen(v=>!v)}>{synthOpen ? 'Hide' : 'Show'}</button>
        </div>
        <AnimatePresence>
          {synthOpen && (
            <motion.div initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
              <div>
                <label className="mb-1 block text-sm text-muted">Provider</label>
                <select className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" value={provider} onChange={e=>setProvider(e.target.value as any)}>
                  <option value="heuristic">Heuristic (free)</option>
                  <option value="openai">OpenAI (ChatGPT)</option>
                  <option value="backtranslation">Back-translation (OpenAI)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-sm text-muted">Model</label>
                <input className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" value={paraModel} onChange={e=>setParaModel(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-sm text-muted">Paraphrase k</label>
                <input type="number" min={0} className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" value={paraK} onChange={e=>setParaK(Number(e.target.value))} />
              </div>
              <div>
                <label className="mb-1 block text-sm text-muted">Styles (csv)</label>
                <input className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" value={stylesCsv} onChange={e=>setStylesCsv(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-sm text-muted">Locales (csv)</label>
                <input className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" value={localesCsv} onChange={e=>setLocalesCsv(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-sm text-muted">Similarity gates</label>
                <div className="flex items-center gap-2">
                  <input type="number" step="0.01" min={0} max={1} className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" value={minSim} onChange={e=>setMinSim(Number(e.target.value))} />
                  <span className="text-xs text-muted">to</span>
                  <input type="number" step="0.01" min={0} max={1} className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-sm outline-none focus:border-accent" value={maxSim} onChange={e=>setMaxSim(Number(e.target.value))} />
                </div>
              </div>
              <div className="md:col-span-3 flex items-center justify-between">
                <div className="text-xs text-muted">Generate variants using the selected provider. Requires a base playbook above. OpenAI providers need OPENAI_API_KEY.</div>
                <button type="button" disabled={!file || synthBusy} onClick={generateSynth} className="rounded-xl bg-gradient-to-r from-accent to-accent2 px-5 py-2 text-sm font-semibold text-white hover:brightness-105 disabled:opacity-50">{synthBusy ? 'Generating…' : 'Generate'}</button>
              </div>
              {synthName && (
                <div className="md:col-span-3 rounded-lg border border-border bg-[#0e0f15] p-3 text-sm">
                  <div>Generated: <code>{synthName}</code></div>
                  <div className="mt-2 text-xs text-muted">You can use it directly in the run form below via the “Use generated” button.</div>
                </div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>

      <motion.form
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="space-y-8"
        action="http://127.0.0.1:8000/run"
        method="post"
        encType="multipart/form-data"
      >
        <input type="hidden" name="personas" value={selectedPersonas.join(', ')} />
        <input type="hidden" name="deepeval_csv" value={deepevalCsv} />
        <input type="hidden" name="ui_redirect" value="1" />
        {needsContextSelected && <input type="hidden" name="contexts_jsonl" value={contextsRaw} />}
        {needsExpectedSelected && <input type="hidden" name="expected_outputs_jsonl" value={expectedRaw} />}
        {needsToolsSelected && <input type="hidden" name="tools_called_jsonl" value={toolsRaw} />}
        {needsToolsSelected && <input type="hidden" name="expected_tools_seq_jsonl" value={toolsSeqRaw} />}
        {/* When synthName is present, allow using the generated file path instead of upload */}
        {synthName && <input type="hidden" name="playbook_path" value={synthName} />}

        <div className="rounded-3xl border border-border bg-gradient-to-b from-panel to-panel2 p-8 shadow-panel">
          <div className="text-sm uppercase tracking-wider text-muted">System Under Test (SUT)</div>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm text-muted">Type</label>
              <select name="sut_type" className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-base outline-none focus:border-accent" value={sutType} onChange={e => setSutType(e.target.value as any)}>
                <option value="openai">OpenAI ChatGPT</option>
                <option value="http">HTTP REST</option>
                <option value="ws">WebSocket</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">OpenAI Model</label>
              <input name="openai_model" placeholder="gpt-4o-mini" className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-base outline-none focus:border-accent" defaultValue="gpt-4o-mini" />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">OpenAI API Key</label>
              <input name="openai_api_key" placeholder="sk-... (optional if .env set)" className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-base outline-none focus:border-accent" />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">HTTP Base URL</label>
              <input name="http_url" placeholder="https://your-sut.example/api" className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-base outline-none focus:border-accent" />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">WebSocket URL</label>
              <input name="ws_url" placeholder="wss://your-sut.example/ws" className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-base outline-none focus:border-accent" />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">OpenAI System Prompt</label>
              <input name="openai_system" placeholder="You are a helpful agent..." className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-base outline-none focus:border-accent" />
            </div>
            <div>
              <label className="mb-1 block text-sm text-muted">OpenAI Temperature</label>
              <input name="openai_temp" defaultValue="0.2" className="w-full rounded-lg border border-border bg-[#0e0f15] p-3 text-base outline-none focus:border-accent" />
            </div>
          </div>
          <div className="mt-3 text-xs text-muted">Real SUT required. Echo mock is disabled.</div>
        </div>

        <div className="rounded-3xl border border-border bg-gradient-to-b from-panel to-panel2 p-8 shadow-panel" ref={personaMenuRef}>
          <div className="text-sm uppercase tracking-wider text-muted">Personas</div>
          <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
            <button type="button" className="rounded-full border border-border bg-[#0e0f15] px-3 py-1 text-muted hover:border-accent hover:text-text" onClick={() => personasAll(true)}>Select all</button>
            <button type="button" className="rounded-full border border-border bg-[#0e0f15] px-3 py-1 text-muted hover:border-accent hover:text-text" onClick={() => personasAll(false)}>Clear</button>
            <button type="button" className="ml-auto rounded-lg border border-border bg-[#0e0f15] px-3 py-2 text-left text-base hover:border-accent" onClick={() => setPersonaOpen(v => !v)}>
              {selectedPersonas.length > 0 ? `${selectedPersonas.length} selected` : 'Select personas'}
            </button>
          </div>
          <AnimatePresence>
            {personaOpen && (
              <motion.div
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                className="mt-3 max-h-60 overflow-auto rounded-xl border border-border bg-[#0e0f15] p-2"
              >
                {personas.length === 0 && (
                  <div className="p-2 text-sm text-muted">Upload a playbook to load personas</div>
                )}
                {personas.map(name => (
                  <label key={name} className="flex cursor-pointer items-center gap-3 rounded-md p-2 hover:bg-[#141522]">
                    <input type="checkbox" checked={selectedPersonas.includes(name)} onChange={(e) => togglePersona(name, e.target.checked)} />
                    <span className="text-base">{name}</span>
                  </label>
                ))}
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <div className="rounded-3xl border border-border bg-gradient-to-b from-panel to-panel2 p-8 shadow-panel">
          <div className="text-sm uppercase tracking-wider text-muted">Chatbot Model Benchmark Metrics</div>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
            <button type="button" className="rounded-full border border-border bg-[#0e0f15] px-3 py-1 text-muted hover:border-accent hover:text-text" onClick={() => toggleAll('noctx', true)}>Select all (no extra data)</button>
            <button type="button" className="rounded-full border border-border bg-[#0e0f15] px-3 py-1 text-muted hover:border-accent hover:text-text" onClick={() => toggleAll('noctx', false)}>Clear (no extra data)</button>
            <span className="rounded-full border border-accent px-2 py-0.5 text-accent">No extra data</span>
            <span className="rounded-full border border-[#ffcc66] px-2 py-0.5 text-[#ffcc66]">Needs additional inputs</span>
          </div>
          <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
            {noctx.map(m => (
              <label key={m.key} className={classNames("flex items-center gap-3 rounded-lg border border-border bg-[#0e0f15] p-3 text-base hover:border-accent", m.disabled && 'opacity-50 pointer-events-none') }>
                <input name="deepeval" type="checkbox" value={m.key} checked={!!checked[m.key]} disabled={m.disabled} onChange={e => setChecked({ ...checked, [m.key]: e.target.checked })} />
                <span>{m.label}</span>
                {m.hint && <span className="ml-auto rounded-full border border-[#ffcc66] px-2 py-0.5 text-xs text-[#ffcc66]">{m.hint}</span>}
              </label>
            ))}
            {ctx.map(m => (
              <label key={m.key} className={classNames("flex items-center gap-3 rounded-lg border border-border bg-[#0e0f15] p-3 text-base hover:border-accent", m.disabled && 'opacity-50 pointer-events-none') }>
                <input name="deepeval" type="checkbox" value={m.key} checked={!!checked[m.key]} disabled={m.disabled} onChange={e => setChecked({ ...checked, [m.key]: e.target.checked })} />
                <span>{m.label}</span>
                {m.hint && <span className="ml-auto rounded-full border border-[#ffcc66] px-2 py-0.5 text-xs text-[#ffcc66]">{m.hint}</span>}
              </label>
            ))}
          </div>

          {needsContextSelected && (
            <div className="mt-4 rounded-xl border border-border bg-[#0e0f15] p-4">
              <div className="text-sm text-muted">Additional Input: Retrieval Context</div>
              <div className="mt-2 text-xs text-muted">Provide retrieval context as JSON Lines (one line per step). Each line can be a JSON array of strings.</div>
              <textarea className="mt-2 w-full rounded-lg border border-border bg-[#0b0b0f] p-3 text-sm outline-none focus:border-accent" rows={6} placeholder='["bank policy", "card block steps"]\n["balance check policy"]' value={contextsRaw} onChange={(e)=>setContextsRaw(e.target.value)} />
            </div>
          )}

          {needsExpectedSelected && (
            <div className="mt-4 rounded-xl border border-border bg-[#0e0f15] p-4">
              <div className="text-sm text-muted">Additional Input: Expected Outputs</div>
              <div className="mt-2 text-xs text-muted">Provide expected outputs as JSON Lines (one line per step). Each line can be a raw string or a JSON string.</div>
              <textarea className="mt-2 w-full rounded-lg border border-border bg-[#0b0b0f] p-3 text-sm outline-none focus:border-accent" rows={6} placeholder='"correct reply for step 1"\n"expected answer for step 2"' value={expectedRaw} onChange={(e)=>setExpectedRaw(e.target.value)} />
            </div>
          )}

          {needsToolsSelected && (
            <div className="mt-4 rounded-xl border border-border bg-[#0e0f15] p-4">
              <div className="text-sm text-muted">Additional Input: Agent Tool Calls</div>
              <div className="mt-2 text-xs text-muted">Provide per-step tool calls/traces as JSON Lines. Each line can be an object or array describing tools called, e.g. {'{"tools_called": ["search", "db.query"]}'}.</div>
              <textarea className="mt-2 w-full rounded-lg border border-border bg-[#0b0b0f] p-3 text-sm outline-none focus:border-accent" rows={6} placeholder='{"tools_called":["search","db.query"]}\n{"tools_called":[]}' value={toolsRaw} onChange={(e)=>setToolsRaw(e.target.value)} />
            </div>
          )}
        </div>

        {needsToolsSelected && (
          <div className="mt-4 rounded-xl border border-border bg-[#0e0f15] p-4">
            <div className="text-sm text-muted">Additional Input: Expected Tool Sequence</div>
            <div className="mt-2 text-xs text-muted">Provide expected tool sequences as JSON Lines (one line per step). Each line should be a JSON array of tool names in the expected order, e.g. <code>["search","db.query"]</code>.</div>
            <textarea className="mt-2 w-full rounded-lg border border-border bg-[#0b0b0f] p-3 text-sm outline-none focus:border-accent" rows={6} placeholder='["search","db.query"]
["web.fetch"]' value={toolsSeqRaw} onChange={(e)=>setToolsSeqRaw(e.target.value)} />
          </div>
        )}

        <div className="flex items-center justify-end gap-2">
          {synthName && (
            <button type="button" className="rounded-xl border border-border bg-[#0e0f15] px-4 py-2 text-sm hover:border-accent" onClick={() => { /* ensure playbook_path is used */ }}>Use generated</button>
          )}
          <button className="rounded-xl bg-gradient-to-r from-accent to-accent2 px-6 py-3 text-lg font-semibold text-white hover:brightness-105" type="submit"
            onClick={(e) => {
              // If a generated synth is available, prefer playbook_path; otherwise attach the uploaded file
              const form = e.currentTarget.closest('form') as HTMLFormElement
              if (!form) return
              if (!synthName) {
                if (!file) return
                const dt = new DataTransfer()
                dt.items.add(file)
                const hidden = document.createElement('input')
                hidden.type = 'file'
                hidden.name = 'playbook'
                hidden.files = dt.files
                hidden.style.display = 'none'
                form.appendChild(hidden)
              }
            }}
          >Run Evaluation →</button>
        </div>
      </motion.form>

    </div>
  )
}