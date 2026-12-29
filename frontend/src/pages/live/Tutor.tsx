import { useEffect, useRef, useState } from 'react';
import { useLocation, useParams } from 'react-router-dom';
import { BookOpen, MessageSquarePlus, Send, Sparkles, Square, Trash2, X } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { RichText } from '@/components/common/RichText';
import { Alert, Loading, LoadError } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useToast } from '@/context/ToastContext';
import { useLoad } from '@/hooks/useLoad';
import { api, askTutor, errorText, type ReplyKind, type TutorCitation } from '@/services/apiClient';
import { formatDateTime } from '@/services/format';
import { CHIP, INPUT, PRIMARY, SECONDARY, SUBTLE } from './ui';

interface Conversation { id: string; title: string; created_at: string }
interface Message {
  id: string; role: 'user' | 'assistant'; content: string; grounded: boolean | null; citations: TutorCitation[]; kind?: ReplyKind | null;
}

const KIND_LABEL: Partial<Record<ReplyKind, string>> = { not_found: 'Not in the course material', refused: 'Question not allowed' };

export function LiveTutor() {
  const { id = '' } = useParams();
  // A new course starts a new page, so an answer can never land in another course's chat.
  return <CourseLayout><Chat key={id} courseId={id} /></CourseLayout>;
}

function Chat({ courseId }: { courseId: string }) {
  const { orgCourses } = useAppData();
  const { showToast } = useToast();
  const course = orgCourses.find((c) => c.id === courseId);
  const prefill = (useLocation().state as { prompt?: string } | null)?.prompt ?? '';

  const chats = useLoad(courseId, () => api.all<Conversation>(`/courses/${courseId}/tutor/conversations`));
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [opening, setOpening] = useState(false);
  const [openError, setOpenError] = useState('');
  const [input, setInput] = useState(prefill);
  const [asking, setAsking] = useState(false);
  const [partial, setPartial] = useState('');
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState('');
  const [stopped, setStopped] = useState(false);
  const [source, setSource] = useState<TutorCitation | null>(null);
  const abort = useRef<AbortController | null>(null);
  const openNo = useRef(0);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => () => abort.current?.abort(), []);
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [messages.length, partial, asking]);
  useEffect(() => {
    if (!asking) return;
    setSeconds(0);
    const timer = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(timer);
  }, [asking]);

  const open = async (conversationId: string) => {
    if (asking) return;
    const mine = ++openNo.current;
    setActiveId(conversationId);
    setMessages([]);
    setSource(null);
    setError('');
    setStopped(false);
    setOpenError('');
    setOpening(true);
    try {
      const chat = await api.get<{ messages: Message[] }>(`/tutor/conversations/${conversationId}`);
      if (mine === openNo.current) setMessages(chat.messages);
    } catch (err) {
      if (mine === openNo.current) setOpenError(errorText(err));
    } finally {
      if (mine === openNo.current) setOpening(false);
    }
  };

  // Continue the newest chat, unless the user came here with a question.
  const started = useRef(false);
  useEffect(() => {
    if (started.current || !chats.data) return;
    started.current = true;
    if (chats.data[0] && !prefill) void open(chats.data[0].id);
  });

  const newChat = () => {
    if (asking) return;
    openNo.current += 1;
    setActiveId(null);
    setMessages([]);
    setOpening(false);
    setOpenError('');
    setError('');
    setStopped(false);
    setSource(null);
  };

  const remove = async (chat: Conversation) => {
    if (!window.confirm(`Delete the chat "${chat.title}"?`)) return;
    try {
      await api.delete(`/tutor/conversations/${chat.id}`);
      if (chat.id === activeId) newChat();
    } catch (err) {
      showToast(errorText(err), 'error');
    }
    await chats.reload();
  };

  const send = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const question = input.trim();
    if (!question || asking || opening) return;
    const controller = new AbortController();
    abort.current = controller;
    setAsking(true);
    setError('');
    setStopped(false);
    setPartial('');
    setInput('');
    const asked: Message = { id: `q-${Date.now()}`, role: 'user', content: question, grounded: null, citations: [] };
    setMessages((all) => [...all, asked]);
    try {
      let chatId = activeId;
      if (!chatId) {
        const chat = await api.post<Conversation>(`/courses/${courseId}/tutor/conversations`, { title: question.slice(0, 60) });
        chatId = chat.id;
        setActiveId(chat.id);
        void chats.reload();
      }
      const answer = await askTutor(chatId, question, setPartial, controller.signal);
      setMessages((all) => [...all, {
        id: `a-${Date.now()}`, role: 'assistant', content: answer.text, grounded: answer.grounded, citations: answer.citations, kind: answer.kind,
      }]);
    } catch (err) {
      // Nothing was saved, so the question goes back into the box.
      setMessages((all) => all.filter((m) => m !== asked));
      setInput(question);
      if (controller.signal.aborted) setStopped(true);
      else setError(errorText(err));
    } finally {
      setAsking(false);
      setPartial('');
    }
  };

  const list = chats.data ?? [];
  return (
    <div className="max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-5">
      <div className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm flex h-[calc(100vh-240px)] min-h-[480px]">
        <aside className="hidden md:flex w-64 shrink-0 border-r border-outline-variant bg-surface-container-low/40 flex-col">
          <div className="p-3 border-b border-outline-variant">
            <button type="button" onClick={newChat} disabled={asking} className={`${PRIMARY} w-full`}><MessageSquarePlus className="w-4 h-4" /> New Chat</button>
          </div>
          <ul className="flex-1 overflow-y-auto p-2 flex flex-col gap-1" aria-label="Your chats">
            {chats.error && <li className="p-2 font-body text-body-sm text-error">{chats.error} <button type="button" className="underline cursor-pointer" onClick={() => void chats.reload()}>Try again</button></li>}
            {chats.data && list.length === 0 && <li className={`p-2 ${SUBTLE}`}>No chats yet.</li>}
            {list.map((c) => (
              <li key={c.id} className={`group rounded flex items-start gap-1 ${c.id === activeId ? 'bg-primary-container/70 text-on-primary-container' : 'hover:bg-surface-container-low text-on-surface'}`}>
                <button type="button" disabled={asking} onClick={() => void open(c.id)} className="flex-1 min-w-0 text-left px-2.5 py-2 cursor-pointer">
                  <span className="block font-label text-label-sm truncate">{c.title}</span>
                  <span className="block font-body text-[11px] text-on-surface-variant">{formatDateTime(c.created_at)}</span>
                </button>
                <button type="button" disabled={asking} aria-label={`Delete chat ${c.title}`} onClick={() => void remove(c)}
                  className="opacity-0 group-hover:opacity-100 focus:opacity-100 text-error p-2 cursor-pointer">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <div className="flex-1 flex flex-col min-w-0">
          <div className="px-4 py-3 border-b border-outline-variant flex items-center gap-2.5">
            <span className="w-8 h-8 rounded bg-secondary-container text-on-secondary-container flex items-center justify-center shrink-0"><Sparkles className="w-4 h-4" /></span>
            <div className="min-w-0 flex-1">
              <h2 className="font-title text-title-md text-on-surface truncate">AI Tutor · {course?.shortTitle}</h2>
              <p className="font-body text-[11px] text-on-surface-variant truncate">Answers only from the {course?.readyDocuments ?? 0} document(s) of this course. Only you can see your chats.</p>
            </div>
            <button type="button" onClick={newChat} disabled={asking} className={`${SECONDARY} md:hidden`}>New</button>
          </div>

          <div className="flex-1 overflow-y-auto p-4 sm:p-6 flex flex-col gap-4" aria-live="polite">
            {opening && <Loading />}
            {openError && activeId && <LoadError message={openError} onRetry={() => void open(activeId)} />}
            {!opening && !openError && messages.length === 0 && !asking && (
              <div className="my-auto text-center flex flex-col items-center gap-3 py-8">
                <Sparkles className="w-8 h-8 text-secondary" aria-hidden="true" />
                <h3 className="font-headline text-headline-sm text-on-surface">Ask anything about {course?.title}</h3>
                <p className={SUBTLE}>Every answer names the course document it comes from. Click a source to read the passage.</p>
              </div>
            )}
            {messages.map((m) => (
              <div key={m.id} className={`flex flex-col gap-1.5 max-w-3xl ${m.role === 'user' ? 'self-end items-end' : 'self-start items-start'}`}>
                <div className={`rounded-lg px-4 py-3 ${m.role === 'user' ? 'bg-primary text-on-primary' : 'bg-surface-container-low/70 border border-outline-variant text-on-surface'}`}>
                  {m.role === 'user' ? <p className="font-body text-body-md whitespace-pre-wrap">{m.content}</p> : <RichText content={m.content} />}
                </div>
                {m.kind && KIND_LABEL[m.kind] && <span className={`${CHIP} mx-1 bg-surface-container text-on-surface-variant`}>{KIND_LABEL[m.kind]}</span>}
                {m.citations.length > 0 && (
                  <div className="flex flex-wrap gap-2 px-1">
                    {m.citations.map((c, i) => (
                      <button key={`${c.chunk_id}-${i}`} type="button" onClick={() => setSource(c)}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-secondary-container/60 text-on-secondary-container font-mono text-[11px] hover:bg-secondary hover:text-on-secondary cursor-pointer">
                        <BookOpen className="w-3 h-3" /> {i + 1}. {c.document}{c.page ? `, p. ${c.page}` : ''}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {asking && (
              <div role="status" className="self-start max-w-3xl rounded-lg px-4 py-3 bg-surface-container-low/70 border border-outline-variant">
                {partial ? <RichText content={partial} /> : (
                  <p className="flex items-center gap-2 font-body text-body-sm text-on-surface-variant">
                    {[0, 1, 2].map((n) => <span key={n} className="ml-typing-dot w-2 h-2 rounded-full bg-secondary" />)}
                    Reading the course material and checking the answer… {seconds > 4 && `${seconds} s`}
                  </p>
                )}
              </div>
            )}
            {stopped && <p className={SUBTLE}>You stopped this answer. Your question is back in the box.</p>}
            {error && <Alert>{error} {input.trim() && <button type="button" className="underline cursor-pointer" onClick={() => void send()}>Try again</button>}</Alert>}
            <div ref={end} />
          </div>

          {source && (
            <section aria-label="Source passage" className="border-t border-outline-variant bg-secondary-container/20 p-4 max-h-48 overflow-y-auto">
              <div className="flex items-start justify-between gap-3">
                <p className="font-label text-label-md text-on-surface">{source.document}{source.page ? `, page ${source.page}` : ''}</p>
                <button type="button" aria-label="Close source" onClick={() => setSource(null)} className="text-on-surface-variant cursor-pointer"><X className="w-4 h-4" /></button>
              </div>
              <p className="font-body text-body-sm text-on-surface-variant whitespace-pre-wrap mt-1">{source.snippet || 'The passage is no longer available.'}</p>
            </section>
          )}

          <form onSubmit={send} className="p-3 sm:p-4 border-t border-outline-variant flex items-center gap-2.5">
            <input aria-label="Ask AI Tutor a question" autoComplete="off" maxLength={2000} className={INPUT} value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask a question about your course material…" />
            {asking ? (
              <button type="button" className={SECONDARY} onClick={() => abort.current?.abort()}><Square className="w-4 h-4" /> Stop</button>
            ) : (
              <button type="submit" disabled={!input.trim() || opening} className={PRIMARY}><Send className="w-4 h-4" /> Send</button>
            )}
          </form>
        </div>
      </div>
    </div>
  );
}
