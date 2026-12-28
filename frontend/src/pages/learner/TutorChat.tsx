import React, { useEffect, useRef, useState } from 'react';
import { useLocation, useParams } from 'react-router-dom';
import {
  BookOpen,
  MessageSquarePlus,
  PanelLeftClose,
  PanelLeftOpen,
  Send,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
} from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { RichText } from '@/components/common/RichText';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { mockAskTutor } from '@/services/mockAiService';
import { SEED_CITATIONS } from '@/data/mock';

const STARTER_PROMPTS = [
  'Compare asyncio.TaskGroup() vs asyncio.gather() with a short example',
  'Why does hybrid BM25 + dense retrieval improve recall@5?',
  'Explain how asyncio.Semaphore prevents rate-limit errors',
];

export function TutorChat() {
  const { id = 'c1' } = useParams();
  const location = useLocation();
  const prefill = (location.state as { prompt?: string } | null)?.prompt ?? '';

  const {
    orgCourses,
    orgMaterials,
    orgTutorConversations,
    createTutorConversation,
    appendTutorMessage,
    updateTutorMessage,
    deleteTutorConversation,
    recordMockAIUsage,
    isReadOnly,
  } = useAppData();
  const { authenticatedUser, effectiveOrgId } = useAuth();

  const course = orgCourses.find((c) => c.id === id);
  const courseMaterials = orgMaterials.filter((m) => m.courseId === id);

  const [historyOpen, setHistoryOpen] = useState(true);
  const [activeConvId, setActiveConvId] = useState<string>(
    orgTutorConversations[0]?.id ?? ''
  );
  const [input, setInput] = useState(prefill);
  const [streaming, setStreaming] = useState(false);
  const [streamingText, setStreamingText] = useState('');
  const endRef = useRef<HTMLDivElement>(null);

  const activeConv =
    orgTutorConversations.find((c) => c.id === activeConvId) ??
    orgTutorConversations[0];

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [activeConv?.messages.length, streamingText]);

  const handleNewChat = () => {
    if (isReadOnly) return;
    const conv = createTutorConversation(id, 'New study session');
    if (!conv) return;
    setActiveConvId(conv.id);
    setInput('');
  };

  const handleSend = async (promptText?: string) => {
    if (isReadOnly) return;
    const text = (promptText ?? input).trim();
    if (!text || streaming) return;

    // Capture originating context & stable operationId BEFORE any async work
    const operationId = `op-tutor-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const originOrgId = effectiveOrgId;
    const originAccountId = authenticatedUser?.id;
    const originCourseId = course?.id ?? id;
    const startedReadOnly = isReadOnly;

    let convId = activeConv?.id;
    if (!convId) {
      const conv = createTutorConversation(id, text.slice(0, 32));
      if (!conv) return;
      convId = conv.id;
      setActiveConvId(convId);
    }

    setInput('');
    appendTutorMessage(convId, {
      id: `m-u-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    });

    setStreaming(true);
    setStreamingText('');
    try {
      const reply = await mockAskTutor({
        question: text,
        courseTitle: course?.title ?? 'Course',
        materials: courseMaterials,
        onChunk: (partial) => setStreamingText(partial),
      });
      appendTutorMessage(convId, {
        id: `m-a-${Date.now()}`,
        role: 'assistant',
        content: reply.content,
        citations: reply.citations,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        feedback: null,
      });
      if (!startedReadOnly && originOrgId && originAccountId) {
        recordMockAIUsage({
          operationId,
          orgId: originOrgId,
          accountId: originAccountId,
          courseId: originCourseId,
          feature: 'ai_tutor',
          modelId: 'meridian-flash-demo',
          inputTokens: Math.max(400, Math.round(text.length * 4) + courseMaterials.length * 320),
          outputTokens: Math.max(180, Math.round(reply.content.length * 1.3)),
        });
      }
    } finally {
      setStreaming(false);
      setStreamingText('');
    }
  };

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void handleSend();
  };

  return (
    <CourseLayout>
      <div className="max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-5">
        <div className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm flex min-h-[620px] max-h-[calc(100vh-220px)]">
          {/* Collapsible contextual chat history panel */}
          {historyOpen && (
            <aside className="hidden md:flex w-64 shrink-0 border-r border-outline-variant bg-surface-container-low/40 flex-col">
              <div className="p-3 border-b border-outline-variant flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={handleNewChat}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container cursor-pointer"
                >
                  <MessageSquarePlus className="w-4 h-4" />
                  New Chat
                </button>
                <button
                  type="button"
                  onClick={() => setHistoryOpen(false)}
                  aria-label="Collapse chat history"
                  className="p-2 rounded border border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:text-on-surface cursor-pointer"
                >
                  <PanelLeftClose className="w-4 h-4" />
                </button>
              </div>
              <div className="flex-1 overflow-y-auto p-2 flex flex-col gap-1">
                <p className="px-2 py-1 font-label text-[11px] uppercase tracking-wider text-on-surface-variant">
                  Recent Chats
                </p>
                {orgTutorConversations.map((c) => {
                  const selected = c.id === activeConv?.id;
                  return (
                    <div
                      key={c.id}
                      className={`group rounded px-2.5 py-2 flex items-start justify-between gap-2 cursor-pointer ${
                        selected
                          ? 'bg-primary-container/70 text-on-primary-container'
                          : 'hover:bg-surface-container-low text-on-surface'
                      }`}
                      onClick={() => setActiveConvId(c.id)}
                    >
                      <div className="min-w-0">
                        <p className="font-label text-label-sm truncate">{c.title}</p>
                        <p className="font-body text-[11px] text-on-surface-variant">{c.metaDate}</p>
                      </div>
                      <button
                        type="button"
                        aria-label="Delete conversation"
                        onClick={(e) => {
                          e.stopPropagation();
                          deleteTutorConversation(c.id);
                        }}
                        className="opacity-0 group-hover:opacity-100 text-error p-1 cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            </aside>
          )}

          {/* Main Chat Column */}
          <div className="flex-1 flex flex-col min-w-0">
            <div className="px-4 py-3 border-b border-outline-variant flex items-center justify-between gap-3 bg-surface-container-lowest">
              <div className="flex items-center gap-2.5 min-w-0">
                {!historyOpen && (
                  <button
                    type="button"
                    onClick={() => setHistoryOpen(true)}
                    aria-label="Show chat history"
                    className="hidden md:inline-flex p-1.5 rounded border border-outline-variant text-on-surface-variant hover:text-primary cursor-pointer"
                  >
                    <PanelLeftOpen className="w-4 h-4" />
                  </button>
                )}
                <span className="w-8 h-8 rounded bg-secondary-container text-on-secondary-container flex items-center justify-center shrink-0">
                  <Sparkles className="w-4 h-4" />
                </span>
                <div className="min-w-0">
                  <h2 className="font-title text-title-md text-on-surface truncate">
                    AI Tutor · {course?.shortTitle ?? 'Course'}
                  </h2>
                  <p className="font-body text-[11px] text-on-surface-variant truncate">
                    Grounded in {courseMaterials.length} course document(s) · Simulated responses
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={handleNewChat}
                className="md:hidden inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-primary text-on-primary font-label text-label-sm cursor-pointer"
              >
                <MessageSquarePlus className="w-3.5 h-3.5" /> New
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-4 sm:p-6 flex flex-col gap-4">
              {(!activeConv || activeConv.messages.length === 0) && !streaming ? (
                <div className="my-auto max-w-lg mx-auto text-center flex flex-col items-center gap-4 py-8">
                  <span className="w-12 h-12 rounded-full bg-secondary-container text-on-secondary-container flex items-center justify-center">
                    <Sparkles className="w-6 h-6" />
                  </span>
                  <div>
                    <h3 className="font-headline text-headline-sm text-on-surface">
                      Ask anything about {course?.title}
                    </h3>
                    <p className="font-body text-body-sm text-on-surface-variant mt-1">
                      Answers include inline citations back to indexed course documents.
                    </p>
                  </div>
                  <div className="flex flex-col gap-2 w-full">
                    {STARTER_PROMPTS.map((p) => (
                      <button
                        key={p}
                        type="button"
                        onClick={() => void handleSend(p)}
                        className="text-left rounded-md border border-outline-variant bg-surface px-4 py-2.5 font-body text-body-sm text-on-surface hover:border-secondary hover:bg-secondary-container/30 cursor-pointer"
                      >
                        {p}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <>
                  {activeConv?.messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`flex flex-col gap-1.5 max-w-3xl ${
                        msg.role === 'user' ? 'self-end items-end' : 'self-start items-start'
                      }`}
                    >
                      <div
                        className={`rounded-lg px-4 py-3 ${
                          msg.role === 'user'
                            ? 'bg-primary text-on-primary'
                            : 'bg-surface-container-low/70 border border-outline-variant text-on-surface'
                        }`}
                      >
                        {msg.role === 'user' ? (
                          <p className="font-body text-body-md">{msg.content}</p>
                        ) : (
                          <RichText content={msg.content} />
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-2 px-1">
                        <span className="font-body text-[11px] text-on-surface-variant">{msg.timestamp}</span>
                        {msg.citations?.map((cit) => (
                          <span
                            key={cit}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-secondary-container/60 text-on-secondary-container font-mono text-[10px]"
                          >
                            <BookOpen className="w-3 h-3" /> {cit}
                          </span>
                        ))}
                        {msg.role === 'assistant' && activeConv && (
                          <div className="inline-flex items-center gap-1 ml-1">
                            <button
                              type="button"
                              aria-label="Helpful"
                              onClick={() =>
                                updateTutorMessage(activeConv.id, msg.id, { feedback: 'up' })
                              }
                              className={`p-1 rounded cursor-pointer ${
                                msg.feedback === 'up' ? 'text-success' : 'text-on-surface-variant hover:text-on-surface'
                              }`}
                            >
                              <ThumbsUp className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              aria-label="Not helpful"
                              onClick={() =>
                                updateTutorMessage(activeConv.id, msg.id, { feedback: 'down' })
                              }
                              className={`p-1 rounded cursor-pointer ${
                                msg.feedback === 'down' ? 'text-error' : 'text-on-surface-variant hover:text-on-surface'
                              }`}
                            >
                              <ThumbsDown className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  ))}

                  {streaming && (
                    <div className="self-start max-w-3xl rounded-lg px-4 py-3 bg-surface-container-low/70 border border-outline-variant">
                      {streamingText ? (
                        <RichText content={streamingText} />
                      ) : (
                        <div className="flex items-center gap-1.5 py-1">
                          <span className="ml-typing-dot w-2 h-2 rounded-full bg-secondary" />
                          <span className="ml-typing-dot w-2 h-2 rounded-full bg-secondary" />
                          <span className="ml-typing-dot w-2 h-2 rounded-full bg-secondary" />
                        </div>
                      )}
                    </div>
                  )}
                </>
              )}
              <div ref={endRef} />
            </div>

            <form
              onSubmit={onSubmit}
              className="p-3 sm:p-4 border-t border-outline-variant bg-surface-container-lowest flex items-center gap-2.5"
            >
              <input
                id="tutor-chat-input"
                name="tutorPrompt"
                type="text"
                aria-label="Ask AI Tutor a question"
                autoComplete="off"
                disabled={isReadOnly}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={isReadOnly ? 'Read-only View As mode: messaging disabled' : 'Ask a question grounded in your course notes...'}
                className="flex-1 rounded border border-outline-variant bg-surface px-3.5 py-2.5 font-body text-body-md focus:border-primary focus:outline-none"
              />
              <button
                type="submit"
                disabled={streaming || !input.trim() || isReadOnly}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
              >
                <Send className="w-4 h-4" />
                <span className="hidden sm:inline">Send</span>
              </button>
            </form>
          </div>
        </div>

        {/* Source grounding strip */}
        <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-3">
          {SEED_CITATIONS.map((c) => (
            <div key={c.id} className="rounded-md border border-outline-variant bg-surface-container-lowest p-3.5">
              <span className="font-mono text-[11px] text-secondary">{c.badge}</span>
              <p className="font-label text-label-sm text-on-surface mt-0.5 truncate">{c.title}</p>
              <p className="font-body text-[12px] text-on-surface-variant mt-1 line-clamp-2">{c.excerpt}</p>
            </div>
          ))}
        </div>
      </div>
    </CourseLayout>
  );
}
