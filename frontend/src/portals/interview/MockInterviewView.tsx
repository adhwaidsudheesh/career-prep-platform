import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Camera,
  CameraOff,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Mic,
  MicOff,
  Printer,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { api } from '../../lib/api';
import type { InterviewAnswerRecord, InterviewSessionDetail } from '../../lib/types';

declare global {
  interface Window {
    SpeechRecognition?: any;
    webkitSpeechRecognition?: any;
  }
}

export function MockInterviewView({
  session,
  onUpdate,
  onBack,
}: {
  session: InterviewSessionDetail;
  onUpdate: (updated: InterviewSessionDetail) => void;
  onBack: () => void;
}) {
  const [index, setIndex] = useState(0);
  const [transcript, setTranscript] = useState('');
  const [inputMode, setInputMode] = useState<'voice' | 'text'>('text');
  const [muted, setMuted] = useState(false);
  const [listening, setListening] = useState(false);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [timerActive, setTimerActive] = useState(false);
  const [cameraOn, setCameraOn] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const recognitionRef = useRef<any>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const question = session.questions[index];
  const answeredMap = new Map<number, InterviewAnswerRecord>(
    session.answers.map((a) => [a.question_index, a])
  );
  const currentAnswer = answeredMap.get(index);
  const speechSupported =
    typeof window !== 'undefined' &&
    Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);

  // Sync transcript when switching questions
  useEffect(() => {
    const existing = answeredMap.get(index);
    setTranscript(existing ? existing.transcript : '');
    setInputMode(existing ? existing.input_mode : 'text');
    setElapsedSec(existing?.duration_seconds ? Math.round(existing.duration_seconds) : 0);
    setTimerActive(false);
    stopListening();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [index, session.id]);

  // Read question aloud using browser speechSynthesis
  useEffect(() => {
    if (!question || session.report || muted || typeof window === 'undefined' || !('speechSynthesis' in window)) {
      return;
    }
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(question.question);
    utter.rate = 0.98;
    window.speechSynthesis.speak(utter);
    return () => window.speechSynthesis.cancel();
  }, [index, question, muted, session.report]);

  // Timer tick while answering
  useEffect(() => {
    if (!timerActive) return;
    const id = window.setInterval(() => setElapsedSec((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [timerActive]);

  // Cleanup camera and speech on unmount
  useEffect(() => {
    return () => {
      stopListening();
      stopCamera();
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  function startListening() {
    setError(null);
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      setError('Voice recognition is available in Chrome. Use the text box below instead.');
      return;
    }
    const rec = new SpeechRec();
    rec.lang = 'en-IN';
    rec.continuous = true;
    rec.interimResults = true;
    let finalChunk = transcript ? transcript.trim() + ' ' : '';
    rec.onresult = (event: any) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const res = event.results[i];
        if (res.isFinal) {
          finalChunk += res[0].transcript + ' ';
        } else {
          interim += res[0].transcript;
        }
      }
      setTranscript((finalChunk + interim).trim());
    };
    rec.onerror = (e: any) => {
      setError(`Microphone notice: ${e?.error || 'stopped'}. You can edit or type your answer.`);
      setListening(false);
      setTimerActive(false);
    };
    rec.onend = () => {
      setListening(false);
      setTimerActive(false);
    };
    recognitionRef.current = rec;
    setInputMode('voice');
    setListening(true);
    setTimerActive(true);
    rec.start();
  }

  function stopListening() {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
    setListening(false);
    setTimerActive(false);
  }

  async function toggleCamera() {
    if (cameraOn) {
      stopCamera();
      return;
    }
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      streamRef.current = stream;
      setCameraOn(true);
      window.setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      }, 50);
    } catch {
      setError('Could not access camera. Camera preview is optional and stays in your browser.');
    }
  }

  function stopCamera() {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraOn(false);
  }

  async function handleSubmitAnswer() {
    if (!transcript.trim()) {
      setError('Type or record an answer before submitting.');
      return;
    }
    stopListening();
    setError(null);
    setSubmitting(true);
    try {
      const record = await api.submitInterviewAnswer(session.id, {
        question_index: index,
        transcript,
        duration_seconds: elapsedSec > 0 ? elapsedSec : null,
        input_mode: inputMode,
      });
      const nextAnswers = [...session.answers.filter((a) => a.question_index !== index), record].sort(
        (a, b) => a.question_index - b.question_index
      );
      onUpdate({ ...session, answers: nextAnswers });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to score answer.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleFinish() {
    stopListening();
    stopCamera();
    setError(null);
    setFinishing(true);
    try {
      const updated = await api.finishInterview(session.id);
      onUpdate(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not build final report.');
    } finally {
      setFinishing(false);
    }
  }

  // Final printable report view
  if (session.report) {
    const r = session.report;
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 no-print">
          <button type="button" onClick={onBack} className="btn-secondary px-3 py-1.5 text-xs">
            ← Back to Interview Room
          </button>
          <div className="flex items-center gap-2">
            <Link to="/roadmaps?mode=countdown" className="btn-secondary px-3 py-1.5 text-xs">
              Open Interview Countdown
            </Link>
            <button
              type="button"
              onClick={() => window.print()}
              className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1.5"
            >
              <Printer size={13} /> Print report
            </button>
          </div>
        </div>

        <section className="panel p-6 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[var(--rule)] pb-4">
            <div>
              <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
                Mock Interview Report · Session #{session.id}
              </p>
              <h2 className="text-xl font-semibold text-[var(--ink)] mt-1">
                {r.answered_count} of {r.total_questions} questions answered
              </h2>
              <p className="text-xs text-[var(--ink-muted)] mt-1">{r.label}</p>
            </div>
            <div className="border border-[var(--blue-ink)] bg-[var(--blue-wash)] rounded px-5 py-3 text-center">
              <p className="text-3xl font-semibold text-[var(--blue-ink)] tabular-nums">
                {Math.round(r.overall_score)}
              </p>
              <p className="text-[11px] text-[var(--ink-muted)]">overall est.</p>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <h3 className="text-sm font-semibold text-[var(--ink)] mb-2">Score by category</h3>
              <div className="space-y-2">
                {r.category_scores.map((c) => (
                  <div key={c.category}>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="capitalize text-[var(--ink-muted)]">
                        {c.category} ({c.count})
                      </span>
                      <span className="font-medium text-[var(--ink)] tabular-nums">
                        {c.average_score}/100
                      </span>
                    </div>
                    <div className="h-2 bg-[#e8eef7] rounded-sm overflow-hidden">
                      <div
                        className="h-full bg-[var(--blue-ink)]"
                        style={{ width: `${Math.min(100, c.average_score)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              <div>
                <h3 className="text-sm font-semibold text-[var(--ink)] mb-1.5">
                  Top 3 things to practice
                </h3>
                <ol className="list-decimal pl-5 text-xs text-[var(--ink)] space-y-1">
                  {r.top_practice.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ol>
              </div>
              {r.strengths.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold text-[var(--ok-ink)] mb-1">Strengths</h3>
                  <ul className="list-disc pl-5 text-xs text-[var(--ink)] space-y-0.5">
                    {r.strengths.map((s) => (
                      <li key={s}>{s}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        </section>

        <section className="panel p-6 space-y-4">
          <h3 className="text-sm font-semibold text-[var(--ink)]">Question-by-question feedback</h3>
          {session.questions.map((q, idx) => {
            const ans = answeredMap.get(idx);
            return (
              <div key={idx} className="border-t border-[var(--rule)] pt-4 first:border-t-0 first:pt-0 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-[var(--ink)]">
                    Q{idx + 1}. {q.question}
                  </p>
                  <span className="text-xs font-semibold text-[var(--blue-ink)] tabular-nums">
                    {ans ? `${ans.evaluation.score}/100` : 'Skipped'}
                  </span>
                </div>
                {ans && (
                  <>
                    <p className="text-xs text-[var(--ink-muted)] italic">
                      &ldquo;{ans.transcript}&rdquo;
                    </p>
                    <p className="text-xs text-[var(--ink)]">
                      <strong>Rewrite tip:</strong> {ans.evaluation.rewrite_tip}
                    </p>
                  </>
                )}
              </div>
            );
          })}
        </section>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" onClick={onBack} className="btn-secondary px-3 py-1.5 text-xs">
          ← Exit session
        </button>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setMuted((m) => !m)}
            className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
          >
            {muted ? <VolumeX size={13} /> : <Volume2 size={13} />}
            {muted ? 'Unmute' : 'Read aloud'}
          </button>
          <button
            type="button"
            onClick={toggleCamera}
            className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
          >
            {cameraOn ? <CameraOff size={13} /> : <Camera size={13} />}
            {cameraOn ? 'Hide camera' : 'Camera preview'}
          </button>
          <button
            type="button"
            disabled={finishing || session.answers.length === 0}
            onClick={handleFinish}
            className="btn-primary px-3.5 py-1.5 text-xs"
          >
            {finishing ? 'Generating report...' : `Finish & report (${session.answers.length}/${session.questions.length})`}
          </button>
        </div>
      </div>

      {/* Question progress pills */}
      <div className="flex flex-wrap gap-1.5">
        {session.questions.map((q, idx) => {
          const done = answeredMap.has(idx);
          const active = idx === index;
          return (
            <button
              key={idx}
              type="button"
              onClick={() => setIndex(idx)}
              className={`px-2.5 py-1 rounded text-xs border font-medium tabular-nums ${
                active
                  ? 'bg-[var(--blue-ink)] text-white border-[var(--blue-ink)]'
                  : done
                  ? 'bg-[var(--ok-wash)] text-[var(--ok-ink)] border-[#b4dcc5]'
                  : 'bg-white text-[var(--ink-muted)] border-[var(--rule)] hover:border-[var(--blue-ink)]'
              }`}
              title={`${q.category} (${q.difficulty})`}
            >
              Q{idx + 1}
            </button>
          );
        })}
      </div>

      {error && (
        <div className="rounded border border-[#e3b2b2] bg-[var(--err-wash)] px-4 py-2.5 text-sm text-[var(--err-ink)]">
          {error}
        </div>
      )}

      <div className={`grid gap-5 ${cameraOn ? 'lg:grid-cols-[1fr_240px]' : ''}`}>
        <section className="panel p-5 md:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-[11px] uppercase tracking-wider font-medium px-2 py-0.5 rounded border border-[var(--rule)] bg-[#f4f7fc] text-[var(--ink-muted)]">
                {question.category}
              </span>
              <span className="text-[11px] px-2 py-0.5 rounded border border-[var(--rule)] bg-white text-[var(--ink-muted)]">
                {question.difficulty}
              </span>
            </div>
            <span className="text-xs text-[var(--ink-muted)] tabular-nums">
              Timer: {Math.floor(elapsedSec / 60)}:{String(elapsedSec % 60).padStart(2, '0')}
            </span>
          </div>

          <h2 className="text-lg font-semibold text-[var(--ink)] leading-snug">
            Q{index + 1}. {question.question}
          </h2>
          <p className="text-xs text-[var(--ink-muted)]">
            <strong>Why asked:</strong> {question.why_asked}
          </p>

          <div className="flex flex-wrap items-center gap-2 pt-1">
            {listening ? (
              <button
                type="button"
                onClick={stopListening}
                className="btn-primary px-3.5 py-2 text-xs inline-flex items-center gap-1.5"
              >
                <MicOff size={14} /> Stop recording
              </button>
            ) : (
              <button
                type="button"
                onClick={startListening}
                disabled={!speechSupported}
                className="btn-secondary px-3.5 py-2 text-xs inline-flex items-center gap-1.5 disabled:opacity-50"
                title={speechSupported ? 'Record with Chrome Web Speech' : 'Voice requires Chrome'}
              >
                <Mic size={14} /> {speechSupported ? 'Answer by voice (Chrome)' : 'Voice unavailable'}
              </button>
            )}
            <span className="text-[11px] text-[var(--ink-muted)]">
              Mode: <strong>{inputMode}</strong> · Transcript is editable before scoring.
            </span>
          </div>

          <textarea
            rows={6}
            className="field-input"
            placeholder="Speak your answer or type here (aim for 60–180 words using Situation → Action → Result)..."
            value={transcript}
            onChange={(e) => {
              setTranscript(e.target.value);
              if (!listening) setInputMode('text');
            }}
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={index === 0}
                onClick={() => setIndex((i) => Math.max(0, i - 1))}
                className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1 disabled:opacity-40"
              >
                <ChevronLeft size={13} /> Prev
              </button>
              <button
                type="button"
                disabled={index >= session.questions.length - 1}
                onClick={() => setIndex((i) => Math.min(session.questions.length - 1, i + 1))}
                className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1 disabled:opacity-40"
              >
                Next <ChevronRight size={13} />
              </button>
            </div>

            <button
              type="button"
              disabled={submitting || !transcript.trim()}
              onClick={handleSubmitAnswer}
              className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5"
            >
              <CheckCircle2 size={14} />
              {submitting ? 'Scoring...' : currentAnswer ? 'Re-score answer' : 'Submit & score answer'}
            </button>
          </div>
        </section>

        {cameraOn && (
          <aside className="panel p-3 space-y-2 h-fit">
            <video ref={videoRef} autoPlay muted playsInline className="w-full rounded border border-[var(--rule)] bg-[#16233b]" />
            <p className="margin-note text-[16px] leading-snug">
              Local preview only — never recorded or uploaded, no facial scoring.
            </p>
          </aside>
        )}
      </div>

      {/* Per-answer feedback */}
      {currentAnswer && (
        <section className="panel p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--rule)] pb-3">
            <div>
              <p className="text-xs font-medium text-[var(--ink-muted)]">
                {currentAnswer.evaluation.label}
              </p>
              <p className="text-xs text-[var(--ink-muted)] mt-0.5">
                {currentAnswer.evaluation.metrics.word_count} words
                {currentAnswer.evaluation.metrics.wpm ? ` · ${currentAnswer.evaluation.metrics.wpm} wpm` : ''}
                {` · ${currentAnswer.evaluation.metrics.filler_count} fillers · ${currentAnswer.evaluation.metrics.hedge_count} hedges`}
              </p>
            </div>
            <div className="border border-[var(--blue-ink)] bg-[var(--blue-wash)] rounded px-4 py-1.5 text-center">
              <span className="text-2xl font-semibold text-[var(--blue-ink)] tabular-nums">
                {currentAnswer.evaluation.score}
              </span>
              <span className="block text-[10px] text-[var(--ink-muted)] leading-none">/ 100</span>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-4">
            {[
              ['Relevance (35%)', currentAnswer.evaluation.breakdown.relevance],
              ['Coverage (25%)', currentAnswer.evaluation.breakdown.coverage],
              ['Delivery (25%)', currentAnswer.evaluation.breakdown.delivery],
              ['Length (15%)', currentAnswer.evaluation.breakdown.length],
            ].map(([lbl, val]) => (
              <div key={String(lbl)}>
                <div className="flex justify-between text-[11px] mb-1">
                  <span className="text-[var(--ink-muted)]">{lbl}</span>
                  <span className="font-medium tabular-nums">{val}%</span>
                </div>
                <div className="h-1.5 bg-[#e8eef7] rounded-sm overflow-hidden">
                  <div className="h-full bg-[var(--blue-ink)]" style={{ width: `${val}%` }} />
                </div>
              </div>
            ))}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <h4 className="text-xs font-semibold text-[var(--ok-ink)] mb-1">What went well</h4>
              {currentAnswer.evaluation.strengths.length ? (
                <ul className="list-disc pl-4 text-xs text-[var(--ink)] space-y-0.5">
                  {currentAnswer.evaluation.strengths.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-[var(--ink-muted)]">Add more concrete details to build strengths.</p>
              )}
            </div>

            <div>
              <h4 className="text-xs font-semibold text-[var(--err-ink)] mb-1">Uncovered points</h4>
              {currentAnswer.evaluation.missing_points.length ? (
                <ul className="list-disc pl-4 text-xs text-[var(--ink)] space-y-0.5">
                  {currentAnswer.evaluation.missing_points.map((m) => (
                    <li key={m}>{m}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-[var(--ok-ink)]">Covered every expected point.</p>
              )}
            </div>
          </div>

          <div className="panel-subtle p-3 space-y-1.5 text-xs">
            <p>
              <strong>Concrete rewrite tip:</strong> {currentAnswer.evaluation.rewrite_tip}
            </p>
            <p className="text-[var(--ink-muted)]">
              <strong>Model answer outline:</strong> {currentAnswer.evaluation.model_answer_outline}
            </p>
          </div>
        </section>
      )}
    </div>
  );
}
