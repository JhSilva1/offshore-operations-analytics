import { AlertTriangle, Loader2, Send, ShieldCheck } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, FIELD } from "../../components/ui/styles.ts";
import { ApiError } from "../../lib/api.ts";
import { formatDate } from "../../lib/dates.ts";
import { lastDay } from "../dashboard/format.ts";
import { useAsk, useAssistantStatus } from "./api.ts";
import { REFUSAL_TEXT, SAMPLE_QUESTIONS, TOOL_LABELS } from "./model.ts";
import type { AssistantAnswer, Citation, Exchange } from "./model.ts";

const MAX_CHARS = 500;

function citationText(citation: Citation): string {
  const subject = citation.subject ? ` · ${citation.subject}` : "";
  if (citation.period_start && citation.period_end) {
    return `${formatDate(citation.period_start)} – ${formatDate(lastDay(citation.period_end))}${subject}`;
  }
  if (citation.as_of) return `as of ${formatDate(citation.as_of)}${subject}`;
  return subject.slice(3);
}

/** Seconds since `running` turned true, for the "working" line. */
function useElapsed(running: boolean): number {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!running) return;
    const started = Date.now();
    setSeconds(0);
    const timer = window.setInterval(
      () => setSeconds(Math.round((Date.now() - started) / 1000)),
      1000,
    );
    return () => window.clearInterval(timer);
  }, [running]);
  return seconds;
}

function AskError({ error }: { error: unknown }) {
  if (error instanceof ApiError && [502, 503, 504].includes(error.status)) {
    return (
      <div role="alert" className="rounded-lg border border-warn/40 bg-warn/10 px-4 py-3 text-sm">
        <p className="font-semibold text-ink">
          {error.status === 503
            ? "The assistant is not available"
            : error.status === 504
              ? "The model took too long"
              : "The model failed"}
        </p>
        <p className="mt-1 text-ink-muted">{error.message}</p>
      </div>
    );
  }
  return <ErrorState error={error} />;
}

function AnswerCard({ exchange }: { exchange: Exchange }) {
  const { question, answer } = exchange;
  return (
    <article
      aria-label={`Answer to: ${question}`}
      className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4"
    >
      <p className="text-sm font-semibold text-ink">{question}</p>
      <AnswerBody answer={answer} />
    </article>
  );
}

function AnswerBody({ answer }: { answer: AssistantAnswer }) {
  return (
    <div className="mt-3 space-y-3">
      {answer.refused && (
        <p className="flex items-center gap-2 text-xs font-medium text-warn">
          <ShieldCheck aria-hidden="true" className="size-4" />
          Refused before the model: the assistant only reads data.
        </p>
      )}
      {answer.fallback && (
        <p className="flex items-start gap-2 text-xs font-medium text-warn">
          <AlertTriangle aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          <span>
            The model's wording failed the number check
            {answer.unsupported_numbers.length > 0 &&
              ` (${answer.unsupported_numbers.join(", ")} came from no tool)`}
            , so this answer lists the tool results instead.
          </span>
        </p>
      )}
      <p className="whitespace-pre-line text-sm text-ink">{answer.answer}</p>

      {answer.citations.length > 0 && (
        <div>
          <h3 className="text-xs font-semibold tracking-wide text-ink-muted uppercase">Sources</h3>
          <ul className="mt-1 space-y-1 text-xs text-ink-muted">
            {answer.citations.map((citation) => (
              <li key={`${citation.tool}-${citation.period_start}-${citation.subject}`}>
                <span className="font-medium text-ink">
                  {TOOL_LABELS[citation.tool] ?? citation.tool}
                </span>
                {citationText(citation) && `, ${citationText(citation)}`} — {citation.source}
              </li>
            ))}
          </ul>
        </div>
      )}

      {answer.tools.length > 0 && (
        <details className="text-xs text-ink-muted">
          <summary className="cursor-pointer select-none hover:text-ink">
            Tools called ({answer.tools.length})
          </summary>
          <ul className="mt-1 space-y-1 font-mono">
            {answer.tools.map((tool, index) => (
              <li key={`${tool.name}-${index}`}>
                {tool.name}({JSON.stringify(tool.arguments)}){" "}
                {tool.ok ? (
                  <span className="text-ok">ok</span>
                ) : (
                  <span className="text-warn">
                    refused: {REFUSAL_TEXT[tool.refused ?? ""] ?? tool.refused}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}

      <p className="text-xs text-ink-muted">
        {answer.model ? `${answer.model} · ` : ""}
        {answer.seconds.toLocaleString("en-US", { maximumFractionDigits: 1 })} s
      </p>
    </div>
  );
}

export function AssistantPage() {
  const status = useAssistantStatus();
  const ask = useAsk();
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<Exchange[]>([]);
  const nextId = useRef(1);
  const elapsed = useElapsed(ask.isPending);
  const fieldId = useId();
  const hintId = useId();

  function submit(text: string) {
    const clean = text.trim();
    if (!clean || ask.isPending) return;
    ask.mutate(clean, {
      onSuccess: (answer) => {
        setHistory((items) => [{ id: nextId.current++, question: clean, answer }, ...items]);
        setQuestion("");
      },
    });
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    submit(question);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Assistant"
        description="Ask about the simulated fleet in plain English. The assistant can only call read-only tools; every figure comes from them and is checked before it is shown, with its source. It cannot change data or take decisions."
      />

      {status.isPending && <LoadingState label="Checking the assistant" />}
      {status.isError && <ErrorState error={status.error} onRetry={() => void status.refetch()} />}
      {status.data && !status.data.enabled && (
        <div role="status" className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4">
          <h2 className="text-sm font-semibold text-ink">The assistant is off</h2>
          <p className="mt-1 text-sm text-ink-muted">
            No model is configured (LLM_BASE_URL is empty). See docs/assistant.md to run a free
            local model with Ollama. Requests to change data are still refused.
          </p>
        </div>
      )}

      {status.data && (
        <form onSubmit={onSubmit} className="space-y-3">
          <label htmlFor={fieldId} className="block text-sm font-medium text-ink">
            Question
          </label>
          <textarea
            id={fieldId}
            aria-describedby={hintId}
            value={question}
            maxLength={MAX_CHARS}
            rows={3}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                submit(question);
              }
            }}
            placeholder="Which vessel burned the most fuel from Dec 2025 to Nov 2026?"
            className={FIELD}
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p id={hintId} className="text-xs text-ink-muted">
              {question.length}/{MAX_CHARS} · Enter to ask, Shift+Enter for a new line
              {status.data.model && ` · model ${status.data.model}`}
            </p>
            <button
              type="submit"
              className={BUTTON_PRIMARY}
              disabled={ask.isPending || !question.trim()}
            >
              {ask.isPending ? (
                <Loader2 aria-hidden="true" className="size-4 animate-spin" />
              ) : (
                <Send aria-hidden="true" className="size-4" />
              )}
              Ask
            </button>
          </div>
          <div>
            <p className="text-xs text-ink-muted">Try one:</p>
            <ul className="mt-1 flex flex-wrap gap-2">
              {SAMPLE_QUESTIONS.map((sample) => (
                <li key={sample}>
                  <button
                    type="button"
                    className={`${BUTTON_SECONDARY} text-xs`}
                    disabled={ask.isPending}
                    onClick={() => {
                      setQuestion(sample);
                      submit(sample);
                    }}
                  >
                    {sample}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </form>
      )}

      {ask.isPending && (
        <div
          role="status"
          aria-live="polite"
          className="flex items-center gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4 text-sm text-ink-muted"
        >
          <Loader2 aria-hidden="true" className="size-4 animate-spin text-accent" />
          Working on “{ask.variables}” · {elapsed} s. A small local model on a CPU can take one to
          two minutes.
        </div>
      )}
      {ask.isError && <AskError error={ask.error} />}

      {history.length > 0 && (
        <section aria-label="Answers" className="space-y-4">
          {history.map((exchange) => (
            <AnswerCard key={exchange.id} exchange={exchange} />
          ))}
          <p className="text-xs text-ink-muted">
            Answers stay on this page until you leave it. Each question is logged (who, the
            question, the tools called), never the answer.
          </p>
        </section>
      )}
    </div>
  );
}
