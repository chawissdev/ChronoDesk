"use client";

import { useRef, useState, type FormEvent } from "react";
import AskAnswer from "@/components/ask/AskAnswer";
import { dict, type Lang } from "@/lib/i18n";
import {
  ASK_HISTORY_TURNS,
  ASK_MODES,
  AskOffline,
  postAsk,
  type AskHistoryTurn,
  type AskMode,
  type AskResponse,
} from "@/lib/ask";

type Turn =
  | { id: number; question: string; status: "loading" }
  | { id: number; question: string; status: "done"; result: AskResponse }
  | { id: number; question: string; status: "error"; message: string };

// The Ask chat, newest answer first. Short memory: each question is sent with the last
// few answered turns, so the backend can resolve follow-ups like "and the day after?".
// "New chat" forgets them. Talks to the backend straight from the browser.
export default function AskChat({ lang }: { lang: Lang }) {
  const t = dict[lang].ask;
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<AskMode>("graph");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const nextId = useRef(1);
  const busy = turns.some((x) => x.status === "loading");

  async function ask(q: string) {
    const text = q.trim();
    if (text.length < 3 || busy) return;
    const id = nextId.current++;
    const history: AskHistoryTurn[] = turns
      .flatMap((x) =>
        x.status === "done"
          ? [{ question: x.question, answer: x.result.answer, window: { start: x.result.window.start, end: x.result.window.end } }]
          : [],
      )
      .slice(0, ASK_HISTORY_TURNS)
      .reverse();
    setTurns((all) => [{ id, question: text, status: "loading" }, ...all]);
    setQuestion("");
    let next: Turn;
    try {
      const result = await postAsk({
        question: text,
        lang,
        mode,
        ...(from ? { time_from: from } : {}),
        ...(to ? { time_to: to } : {}),
        ...(history.length ? { history } : {}),
      });
      next = { id, question: text, status: "done", result };
    } catch (e) {
      next = { id, question: text, status: "error", message: e instanceof AskOffline ? t.offline : t.failed };
    }
    setTurns((all) => all.map((x) => (x.id === id ? next : x)));
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void ask(question);
  }

  return (
    <div className="space-y-6">
      <form onSubmit={onSubmit} className="space-y-4 rounded-2xl border border-white/10 p-5">
        <div className="flex gap-2">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={t.placeholder}
            maxLength={500}
            aria-label={t.placeholder}
            className="min-w-0 flex-1 rounded-lg border border-white/10 bg-white/5 px-4 py-2.5 text-sm outline-none placeholder:text-zinc-500 focus:border-purple-400/60"
          />
          <button
            type="submit"
            disabled={busy || question.trim().length < 3}
            className="rounded-lg bg-purple-600 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-purple-500 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {t.send}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-zinc-500">{t.examples}:</span>
          {t.exampleQuestions.map((q) => (
            <button
              key={q}
              type="button"
              disabled={busy}
              onClick={() => void ask(q)}
              className="rounded-full border border-white/10 px-3 py-1 text-zinc-300 transition-colors hover:border-purple-400/50 hover:text-white disabled:opacity-40"
            >
              {q}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-end gap-x-6 gap-y-3 border-t border-white/5 pt-4 text-xs">
          <fieldset>
            <legend className="mb-1.5 text-zinc-500">{t.mode}</legend>
            <div className="flex rounded-lg bg-white/5 p-0.5">
              {ASK_MODES.map((m) => (
                <button
                  key={m}
                  type="button"
                  title={t.modes[m][1]}
                  aria-pressed={mode === m}
                  onClick={() => setMode(m)}
                  className={`rounded-md px-3 py-1.5 transition-colors ${
                    mode === m ? "bg-purple-600 text-white" : "text-zinc-400 hover:text-white"
                  }`}
                >
                  {t.modes[m][0]}
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset className="flex items-end gap-2">
            <legend className="mb-1.5 text-zinc-500">
              {t.dates} <span className="text-zinc-600">· {t.datesHint}</span>
            </legend>
            <label className="flex items-center gap-1.5 text-zinc-400">
              {t.from}
              <input
                type="date"
                value={from}
                max={to || undefined}
                onChange={(e) => setFrom(e.target.value)}
                className="rounded-md border border-white/10 bg-white/5 px-2 py-1 text-zinc-200 scheme-dark"
              />
            </label>
            <label className="flex items-center gap-1.5 text-zinc-400">
              {t.to}
              <input
                type="date"
                value={to}
                min={from || undefined}
                onChange={(e) => setTo(e.target.value)}
                className="rounded-md border border-white/10 bg-white/5 px-2 py-1 text-zinc-200 scheme-dark"
              />
            </label>
          </fieldset>
        </div>
        <p className="text-xs text-zinc-500">{t.modes[mode][1]}</p>
        <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-500">
          <span>{t.followUps}</span>
          {turns.length > 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={() => setTurns([])}
              className="rounded-full border border-white/10 px-3 py-1 text-zinc-300 transition-colors hover:border-purple-400/50 hover:text-white disabled:opacity-40"
            >
              {t.newChat}
            </button>
          )}
        </div>
      </form>

      {turns.map((turn) => (
        <section key={turn.id} className="space-y-3">
          <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-purple-600/20 px-4 py-2 text-sm text-purple-100">
            {turn.question}
          </p>
          {turn.status === "loading" && (
            <div className="flex items-center gap-3 rounded-xl border border-white/10 p-5 text-sm text-zinc-400" aria-busy>
              <span className="h-2 w-2 animate-ping rounded-full bg-purple-400" />
              {t.thinking}
            </div>
          )}
          {turn.status === "error" && (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-5 text-sm text-rose-200">{turn.message}</div>
          )}
          {turn.status === "done" && <AskAnswer result={turn.result} lang={lang} anchor={`ask-${turn.id}`} />}
        </section>
      ))}

      <p className="text-xs text-zinc-500">{t.note}</p>
    </div>
  );
}
