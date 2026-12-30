import React, { useEffect, useRef, useState, useCallback } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Search, Plus, Sun, Moon, Settings, History, Compass, Paperclip, Mic, MicOff,
  Send, Menu, X, ChevronRight, ArrowLeft, Bookmark, MessageSquare, Trash2,
  CheckCircle2, Volume2, VolumeX, Copy, FileText, AlertCircle, Loader2, Camera, ArrowUp,
  Contrast
} from 'lucide-react';
import './styles.css';
import bisLogo from "./assets/bis.png";

const API_KEY = import.meta.env.VITE_API_KEY || 'demo-key-123';

const prompts = [];

// ─────────────────────────────────────────────────────────────────────────────
// API helpers
// ─────────────────────────────────────────────────────────────────────────────

async function apiFetch(url, options = {}) {
  const isFormData = options.body instanceof FormData;
  const headers = {
    'X-API-Key': API_KEY,
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(options.headers || {}),
  };
  const response = await fetch(url, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const errorMsg = typeof data?.detail === 'string'
      ? data.detail
      : data?.detail?.message || data?.message || `Request failed (${response.status})`;
    const err = new Error(errorMsg);
    err.status = response.status;
    err.retryAfter = Number(response.headers.get('Retry-After')) ||
      (data?.detail && (data.detail.retry_after_seconds || data.detail.retry_after)) || null;
    throw err;
  }
  return data;
}

// ─────────────────────────────────────────────────────────────────────────────
// Markdown renderer (safe, no external dep)
// ─────────────────────────────────────────────────────────────────────────────

function renderMarkdown(text) {
  if (!text) return '';
  // Escape HTML first to prevent XSS
  const escaped = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  const lines = escaped.split('\n');
  const output = [];
  let inCode = false;
  let codeLines = [];
  let codeLang = '';
  let inList = false;
  let listItems = [];
  let listType = null;

  const flushList = () => {
    if (!inList) return;
    const tag = listType === 'ol' ? 'ol' : 'ul';
    output.push(`<${tag}>${listItems.join('')}</${tag}>`);
    listItems = [];
    inList = false;
    listType = null;
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    // Fenced code blocks
    if (line.startsWith('```')) {
      if (!inCode) {
        flushList();
        inCode = true;
        codeLang = line.slice(3).trim();
        codeLines = [];
        continue;
      } else {
        inCode = false;
        const code = codeLines.join('\n');
        output.push(`<pre><code class="lang-${codeLang}">${code}</code></pre>`);
        codeLines = [];
        continue;
      }
    }
    if (inCode) {
      codeLines.push(line);
      continue;
    }

    // Headings
    const h3 = line.match(/^### (.+)/);
    const h2 = line.match(/^## (.+)/);
    const h1 = line.match(/^# (.+)/);
    if (h3) { flushList(); output.push(`<h3>${inlineFormat(h3[1])}</h3>`); continue; }
    if (h2) { flushList(); output.push(`<h3>${inlineFormat(h2[1])}</h3>`); continue; }  // intentionally h3 for cleaner look
    if (h1) { flushList(); output.push(`<h3>${inlineFormat(h1[1])}</h3>`); continue; }

    // Ordered list
    const olMatch = line.match(/^(\d+)\. (.+)/);
    if (olMatch) {
      if (!inList || listType !== 'ol') { flushList(); inList = true; listType = 'ol'; }
      listItems.push(`<li>${inlineFormat(olMatch[2])}</li>`);
      continue;
    }

    // Unordered list
    const ulMatch = line.match(/^[-*+] (.+)/);
    if (ulMatch) {
      if (!inList || listType !== 'ul') { flushList(); inList = true; listType = 'ul'; }
      listItems.push(`<li>${inlineFormat(ulMatch[1])}</li>`);
      continue;
    }

    // Empty line
    if (line.trim() === '') {
      flushList();
      output.push('<br>');
      continue;
    }

    // Horizontal rule
    if (/^---+$/.test(line.trim())) {
      flushList();
      output.push('<hr>');
      continue;
    }

    // Normal paragraph line
    flushList();
    output.push(`<p>${inlineFormat(line)}</p>`);
  }

  flushList();
  if (inCode && codeLines.length) {
    output.push(`<pre><code>${codeLines.join('\n')}</code></pre>`);
  }

  // Clean up consecutive <br> elements
  return output.join('').replace(/(<br>){3,}/g, '<br><br>');
}

function inlineFormat(text) {
  return text
    // Bold+italic
    .replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>')
    // Bold
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/__(.+?)__/g, '<strong>$1</strong>')
    // Italic
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/_(.+?)_/g, '<em>$1</em>')
    // Inline code
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    // Inline citations like [1], [2]
    .replace(/\[(\d+)\]/g, '<cite>[$1]</cite>');
}

function MarkdownContent({ text }) {
  const html = renderMarkdown(text || '');
  return (
    <div
      className="message-text markdown"
      // Safe: we escape HTML before processing markdown
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// App root
// ─────────────────────────────────────────────────────────────────────────────

const LAYOUT_STORAGE_KEY = 'bis-layout-v1';

function readLayoutPositions() {
  try {
    const saved = localStorage.getItem(LAYOUT_STORAGE_KEY);
    if (!saved) return { desktop: {}, mobile: {} };

    const parsed = JSON.parse(saved);
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed;
    console.error('Saved layout data is invalid; using the default layout.');
  } catch (error) {
    console.error('Failed to read saved layout:', error);
  }
  return { desktop: {}, mobile: {} };
}

function MovableItem({ as: Element = 'div', id, editing, positions, onPositionChange, className = '', children, ...elementProps }) {
  const itemRef = useRef(null);
  const dragRef = useRef(null);
  const savedOffset = positions?.[id];
  const offset = {
    x: Number.isFinite(savedOffset?.x) ? savedOffset.x : 0,
    y: Number.isFinite(savedOffset?.y) ? savedOffset.y : 0,
  };
  const [dragging, setDragging] = useState(false);

  const startDrag = (event) => {
    if (!editing || event.button !== 0 || !itemRef.current) return;
    event.preventDefault();
    const rect = itemRef.current.getBoundingClientRect();
    dragRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      rect,
      offset,
    };
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragging(true);
  };

  const moveItem = (event) => {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== event.pointerId) return;
    const deltaX = Math.min(
      Math.max(event.clientX - drag.startX, 12 - drag.rect.left),
      window.innerWidth - 12 - drag.rect.right
    );
    const deltaY = Math.min(
      Math.max(event.clientY - drag.startY, 76 - drag.rect.top),
      window.innerHeight - 12 - drag.rect.bottom
    );
    onPositionChange(id, drag.offset.x + deltaX, drag.offset.y + deltaY);
  };

  const finishDrag = (event) => {
    if (dragRef.current?.pointerId !== event.pointerId) return;
    dragRef.current = null;
    setDragging(false);
  };

  const moveWithKeyboard = (event) => {
    const directions = {
      ArrowLeft: [-10, 0],
      ArrowRight: [10, 0],
      ArrowUp: [0, -10],
      ArrowDown: [0, 10],
    };
    const direction = directions[event.key];
    if (!editing || !direction || !itemRef.current) return;
    event.preventDefault();
    const rect = itemRef.current.getBoundingClientRect();
    const step = event.shiftKey ? 40 : 10;
    const deltaX = Math.min(
      Math.max(direction[0] * (step / 10), 12 - rect.left),
      window.innerWidth - 12 - rect.right
    );
    const deltaY = Math.min(
      Math.max(direction[1] * (step / 10), 76 - rect.top),
      window.innerHeight - 12 - rect.bottom
    );
    onPositionChange(id, offset.x + deltaX, offset.y + deltaY);
  };

  return (
    <Element
      ref={itemRef}
      className={`movable ${editing ? 'movable-editing' : ''} ${dragging ? 'is-dragging' : ''} ${className}`}
      style={(offset.x || offset.y) ? { transform: `translate(${offset.x}px, ${offset.y}px)` } : undefined}
      onPointerMove={moveItem}
      onPointerUp={finishDrag}
      onPointerCancel={finishDrag}
      {...elementProps}
    >
      {children}
    </Element>
  );
}

function App() {
  const [page, setPage] = useState('home');
  const mainRef = useRef(null);
  const [showBackToTop, setShowBackToTop] = useState(false);
  const [theme, setTheme] = useState(() => {
    const stored = localStorage.getItem('bis-theme');
    return stored === 'light' ? 'light' : 'dark';
  });
  const [mobile, setMobile] = useState(false);
  const [sidebarHidden, setSidebarHidden] = useState(false);
  const [layoutEditing, setLayoutEditing] = useState(false);
  const [layoutBreakpoint, setLayoutBreakpoint] = useState(() =>
    window.matchMedia('(max-width: 800px)').matches ? 'mobile' : 'desktop'
  );
  const [layoutPositions, setLayoutPositions] = useState(readLayoutPositions);
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [mode, setMode] = useState('Simple');
  const [appSettings, setAppSettings] = useState(() => {
    const storedLang = localStorage.getItem('bis-lang') || 'en';
    return { large: false, citations: true, lang: storedLang };
  });
  const [isLoading, setIsLoading] = useState(false);

  // Pending attachment state (shared across chat pages)
  const [pendingFile, setPendingFile] = useState(null); // { file, document_id, name, status }

  // Model selector state
  const [selectedModel, setSelectedModel] = useState(() => {
    // Migrate from old key 'bis-model' to 'bis_selected_model'
    const stored = localStorage.getItem('bis_selected_model')
      || localStorage.getItem('bis-model')
      || 'auto';
    // Reset stale values from previous model key schemes (gemma4, qwen-9b, etc.)
    const validKeys = ['auto', 'gemini', 'qwen-3b', 'qwen-7b'];
    return validKeys.includes(stored) ? stored : 'auto';
  });
  const [availableModels, setAvailableModels] = useState([]);
  const [modelsLoading, setModelsLoading] = useState(true);

  useEffect(() => {
    const mediaQuery = window.matchMedia('(max-width: 800px)');
    const updateBreakpoint = () => {
      setLayoutBreakpoint(mediaQuery.matches ? 'mobile' : 'desktop');
      if (mediaQuery.matches) setSidebarHidden(false);
    };
    mediaQuery.addEventListener('change', updateBreakpoint);
    return () => mediaQuery.removeEventListener('change', updateBreakpoint);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify(layoutPositions));
      } catch (error) {
        console.error('Failed to save layout positions:', error);
      }
    }, 250);
    return () => window.clearTimeout(timer);
  }, [layoutPositions]);

  const updateLayoutPosition = useCallback((id, x, y) => {
    setLayoutPositions(current => ({
      ...current,
      [layoutBreakpoint]: {
        ...(current[layoutBreakpoint] || {}),
        [id]: { x, y },
      },
    }));
  }, [layoutBreakpoint]);

  const resetLayout = useCallback(() => {
    setLayoutPositions({ desktop: {}, mobile: {} });
  }, []);

  const layoutProps = {
    editing: layoutEditing,
    positions: layoutPositions[layoutBreakpoint] || {},
    onPositionChange: updateLayoutPosition,
  };

  useEffect(() => {
    const root = document.documentElement;
    root.classList.remove('light', 'bw', 'dark');
    root.classList.add('bw');
    if (theme === 'dark') root.classList.add('dark');
    localStorage.setItem('bis-theme', theme);
  }, [theme]);

  useEffect(() => {
    let cleanup = () => {};
    const frame = window.requestAnimationFrame(() => {
      const scrollAreas = mainRef.current
        ? [
            ...(page === 'chat' ? [] : [mainRef.current]),
            ...mainRef.current.querySelectorAll('.messages'),
          ]
        : [];

      const handleScroll = () => {
        setShowBackToTop(scrollAreas.some(area => area.scrollTop > 300));
      };

      scrollAreas.forEach(area => {
        area.scrollTop = 0;
        area.addEventListener('scroll', handleScroll, { passive: true });
      });
      setShowBackToTop(false);

      cleanup = () => {
        scrollAreas.forEach(area => area.removeEventListener('scroll', handleScroll));
      };
    });

    return () => {
      window.cancelAnimationFrame(frame);
      cleanup();
    };
  }, [page]);

  const scrollToTop = useCallback(() => {
    const scrollAreas = mainRef.current
      ? [
          ...(page === 'chat' ? [] : [mainRef.current]),
          ...mainRef.current.querySelectorAll('.messages'),
        ]
      : [];
    scrollAreas.forEach(area => {
      area.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }, [page]);

  const cycleTheme = useCallback(() => {
    setTheme(t => t === 'dark' ? 'light' : 'dark');
  }, []);

  // Fetch available models on mount (for selector UI)
  useEffect(() => {
    apiFetch('/api/models')
      .then(data => {
        setAvailableModels(data.models || []);
        setModelsLoading(false);
      })
      .catch(() => setModelsLoading(false)); // degrade gracefully
  }, []);

  // Persist preferred response language
  useEffect(() => {
    localStorage.setItem('bis-lang', appSettings.lang || 'en');
  }, [appSettings.lang]);

  // Persist model selection with canonical key
  useEffect(() => {
    localStorage.setItem('bis_selected_model', selectedModel);
    localStorage.removeItem('bis-model'); // clean up old key
  }, [selectedModel]);

  const fetchSessions = useCallback(async () => {
    try {
      const data = await apiFetch('/api/sessions');
      setSessions(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error('Failed to load sessions:', err);
    }
  }, []);

  useEffect(() => { fetchSessions(); }, [fetchSessions]);

  const loadSession = useCallback(async (sid) => {
    try {
      const msgs = await apiFetch(`/api/sessions/${sid}/messages`);
      setActiveSessionId(sid);
      setMessages(
        msgs.map(m => ({
          role: m.role,
          text: m.content,
          sources: m.metadata?.sources || [],
          relevance:
            typeof m.metadata?.relevance === 'number'
              ? m.metadata.relevance
              : m.metadata?.confidence,
        }))
      );
      setPage('chat');
    } catch (err) {
      console.error('Failed to load session messages:', err);
      alert('Failed to load session. Please try again.');
    }
  }, []);

  const deleteSession = useCallback(async (sid) => {
    try {
      await apiFetch(`/api/sessions/${sid}`, { method: 'DELETE' });
      if (activeSessionId === sid) newChat();
      fetchSessions();
    } catch (err) {
      console.error('Failed to delete session:', err);
    }
  }, [activeSessionId, fetchSessions]);

  const send = useCallback(async (text = query, attachmentDocId = null, forceNewSession = false) => {
    text = typeof text === 'string' ? text.trim() : '';
    if (!text || isLoading) return;

    const docId = attachmentDocId || (pendingFile?.document_id) || null;
    const sessionForRequest = forceNewSession ? undefined : (activeSessionId || undefined);

    setMessages(m => [
      ...m,
      { role: 'user', text, attachmentName: pendingFile?.name || null },
      { role: 'assistant', text: '', loading: true }
    ]);

    setQuery('');
    setPage('chat');
    setIsLoading(true);
    if (docId) setPendingFile(null); // clear attachment after send

    try {
      const styleMap = { Simple: 'simple', Short: 'short', Technical: 'technical' };
      const bodyPayload = {
        query: text,
        session_id: sessionForRequest,
        document_id: docId || undefined,
        lang: appSettings.lang || 'en',
        use_rag: true,
        n_results: 5,
        style: styleMap[mode] || 'simple',
        model: selectedModel || 'auto',
      };

      const data = await apiFetch('/api/chat', {
        method: 'POST',
        body: JSON.stringify(bodyPayload),
      });

      if (data.session_id) {
        setActiveSessionId(data.session_id);
        fetchSessions();
      }

      setMessages(m => m.map((msg, i) =>
        i === m.length - 1
          ? {
              role: 'assistant',
              text: data.answer || data.reply || 'No answer was returned by the BIS backend.',
              sources: data.sources || [],
              relevance: typeof data.relevance === 'number' ? data.relevance : data.confidence,
              intent: data.intent,
              responseLang: data.response_lang || 'en',
              modelUsed: data.model_used || null,
              fallbackUsed: data.fallback_used || false,
              fallbackReason: data.fallback_reason || null,
            }
          : msg
      ));
    } catch (error) {
      if (error.status === 404) {
        setActiveSessionId(null);
      }
      const friendlyMsg = error.status === 429
        ? `The AI service is rate limited. Please wait ${error.retryAfter || 30} seconds and press Retry.`
        : error.status === 404
        ? 'Session not found. Starting a new conversation.'
        : error.status >= 500
        ? 'The server encountered an error. Please try again shortly.'
        : error.status === 401
        ? 'Authentication error. Please refresh the page.'
        : `Unable to complete request: ${error.message}`;

      setMessages(m => m.map((msg, i) =>
        i === m.length - 1
          ? { role: 'assistant', text: friendlyMsg, error: true, retryAfter: error.retryAfter }
          : msg
      ));
    } finally {
      setIsLoading(false);
    }
  }, [query, isLoading, pendingFile, activeSessionId, mode, fetchSessions, selectedModel, appSettings.lang]);

  const newChat = useCallback(() => {
    setMessages([]);
    setActiveSessionId(null);
    setPage('home');
    setQuery('');
    setPendingFile(null);
  }, []);

  const nav = useCallback((p) => {
    setPage(p);
    setMobile(false);
  }, []);

  const toggleSidebar = () => {
    if (window.matchMedia('(max-width: 800px)').matches) {
      setMobile(value => !value);
      return;
    }
    setSidebarHidden(value => !value);
  };

  const retry = useCallback(() => {
    const lastUser = [...messages].reverse().find(m => m.role === 'user');
    if (lastUser) send(lastUser.text);
  }, [messages, send]);

  return (
    <div className={appSettings.large ? 'app large-text' : 'app'}>
      <header className="topbar">
        <MovableItem id="header-sidebar-toggle" {...layoutProps}>
          <button
            className="icon-btn sidebar-toggle"
            onClick={toggleSidebar}
            title={mobile ? 'Close navigation tray' : sidebarHidden ? 'Show navigation tray' : 'Hide navigation tray'}
            aria-label={mobile ? 'Close navigation tray' : sidebarHidden ? 'Show navigation tray' : 'Hide navigation tray'}
            aria-expanded={window.matchMedia('(max-width: 800px)').matches ? mobile : !sidebarHidden}
          >
            {mobile ? <X /> : <Menu />}
          </button>
        </MovableItem>

        <MovableItem id="header-brand" className="header-brand-movable" {...layoutProps}>
          <button className="brand" onClick={() => nav('home')}>
            <img src={bisLogo} alt="BIS" className="bis-logo" />
            <div>
              <div className="brand-title-row">
                <b>BIS Sahayta</b>
                <span className="version-badge">Version 1</span>
              </div>
              <span>Standards · Certification · Compliance</span>
            </div>
          </button>
        </MovableItem>

        <MovableItem id="header-actions" className="header-actions-movable" {...layoutProps}>
          <div className="top-actions">
            <button className="icon-btn" onClick={cycleTheme} title={`Theme: ${theme} (click to cycle)`}>
              {theme === 'dark' ? <Moon /> : theme === 'light' ? <Sun /> : <Contrast />}
            </button>
            <button className="new-btn" onClick={newChat}>
              <Plus size={18} />
              New Chat
            </button>
          </div>
        </MovableItem>
      </header>

      <div className={`layout ${sidebarHidden ? 'sidebar-hidden' : ''}`}>
        <aside className={'sidebar ' + (mobile ? 'open' : '')} aria-hidden={sidebarHidden}>
          <div className="sidebar-scroll">
            <MovableItem id="sidebar-new-chat" {...layoutProps}>
              <button className="new-chat" onClick={newChat}>
                <Plus />
                New Chat
              </button>
            </MovableItem>

            <nav>
              <Nav
                id="sidebar-ask"
                {...layoutProps}
                active={page === 'home' || page === 'chat'}
                icon={<MessageSquare />}
                label="Ask Sahayta"
                onClick={() => nav(messages.length ? 'chat' : 'home')}
              />
              <Nav
                id="sidebar-guide"
                {...layoutProps}
                active={page === 'guide'}
                icon={<Compass />}
                label="Guide Me"
                onClick={() => nav('guide')}
              />
              <Nav
                id="sidebar-requirements"
                {...layoutProps}
                active={page === 'requirements'}
                icon={<FileText />}
                label="Find Requirements"
                onClick={() => nav('requirements')}
              />
              <Nav
                id="sidebar-history"
                {...layoutProps}
                active={page === 'history'}
                icon={<History />}
                label="History"
                onClick={() => nav('history')}
              />
            </nav>
          </div>

          <div className="sidebar-bottom">
            <MovableItem id="sidebar-settings" {...layoutProps}>
              <button className="side-link" onClick={() => nav('settings')}>
                <Settings />
                Settings
              </button>
            </MovableItem>
            <div className="sidebar-version" aria-label="Application version">
              <span>BIS Sahayta</span>
              <span className="version-pill">Version 1</span>
            </div>
          </div>
        </aside>

        {mobile && <div className="backdrop" onClick={() => setMobile(false)} />}

        <MovableItem as="nav" id="mobile-tabbar" className="mobile-tabbar" aria-label="Primary navigation" {...layoutProps}>
          <MovableItem as="div" id="mobile-tab-ask" {...layoutProps}>
            <button
              aria-current={page === 'home' || page === 'chat' ? 'page' : undefined}
              onClick={() => nav(messages.length ? 'chat' : 'home')}
            >
              <MessageSquare size={18} />
              <span>Ask</span>
            </button>
          </MovableItem>
          <MovableItem as="div" id="mobile-tab-guide" {...layoutProps}>
            <button aria-current={page === 'guide' ? 'page' : undefined} onClick={() => nav('guide')}>
              <Compass size={18} />
              <span>Guide</span>
            </button>
          </MovableItem>
          <MovableItem as="div" id="mobile-tab-requirements" {...layoutProps}>
            <button aria-current={page === 'requirements' ? 'page' : undefined} onClick={() => nav('requirements')}>
              <FileText size={18} />
              <span>Requirements</span>
            </button>
          </MovableItem>
          <MovableItem as="div" id="mobile-tab-history" {...layoutProps}>
            <button aria-current={page === 'history' ? 'page' : undefined} onClick={() => nav('history')}>
              <History size={18} />
              <span>History</span>
            </button>
          </MovableItem>
        </MovableItem>

        <main className={`main ${page === 'chat' ? 'chat-main' : ''}`} ref={mainRef}>
          {page === 'home' && (
            <Home
              {...layoutProps}
              query={query}
              setQuery={setQuery}
              send={send}
              nav={nav}
              pendingFile={pendingFile}
              setPendingFile={setPendingFile}
              isLoading={isLoading}
            />
          )}

          {page === 'chat' && (
            <Chat
              {...layoutProps}
              messages={messages}
              query={query}
              setQuery={setQuery}
              send={send}
              mode={mode}
              setMode={setMode}
              retry={retry}
              pendingFile={pendingFile}
              setPendingFile={setPendingFile}
              isLoading={isLoading}
              selectedModel={selectedModel}
              setSelectedModel={setSelectedModel}
              availableModels={availableModels}
              modelsLoading={modelsLoading}
            />
          )}

          {page === 'guide' && (
            <Guide
              {...layoutProps}
              onContinue={(report) => {
                newChat();
                send(report.chatContext, null, true);
              }}
            />
          )}

          {page === 'requirements' && (
            <Requirements {...layoutProps} />
          )}

          {page === 'history' && (
            <HistoryPage
              {...layoutProps}
              sessions={sessions}
              loadSession={loadSession}
              deleteSession={deleteSession}
            />
          )}

          {page === 'settings' && (
            <SettingsPage
              {...layoutProps}
              theme={theme}
              setTheme={setTheme}
              settings={appSettings}
              setSettings={setAppSettings}
            />
          )}
          <button
            className={`back-to-top ${showBackToTop ? 'visible' : ''}`}
            onClick={scrollToTop}
            aria-label="Back to top"
            title="Back to top"
          >
            <ArrowUp size={20} />
          </button>
        </main>
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Nav item
// ─────────────────────────────────────────────────────────────────────────────

function Nav({ id, editing, positions, onPositionChange, active, icon, label, onClick }) {
  return (
    <MovableItem id={id} editing={editing} positions={positions} onPositionChange={onPositionChange}>
      <button className={'nav-item ' + (active ? 'active' : '')} onClick={onClick}>
        {icon}
        <span>{label}</span>
      </button>
    </MovableItem>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Voice (STT using Web Speech API)
// ─────────────────────────────────────────────────────────────────────────────

function VoiceButton({ onTranscript, disabled }) {
  const [listening, setListening] = useState(false);
  const [error, setError] = useState(null);
  const recognitionRef = useRef(null);

  const isSupported = typeof window !== 'undefined' &&
    ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window);

  const startListening = useCallback(() => {
    if (!isSupported) {
      setError('Voice input is not supported in this browser. Please use Chrome or Edge.');
      return;
    }
    if (listening) return;

    setError(null);
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = 'en-IN'; // Indian English

    recognition.onstart = () => setListening(true);

    recognition.onresult = (e) => {
      const transcript = Array.from(e.results)
        .map(r => r[0].transcript)
        .join(' ')
        .trim();
      if (transcript) {
        onTranscript(transcript);
      } else {
        setError('No speech detected. Please try again.');
      }
    };

    recognition.onerror = (e) => {
      setListening(false);
      if (e.error === 'not-allowed' || e.error === 'permission-denied') {
        setError('Microphone access denied. Please allow microphone access in your browser settings.');
      } else if (e.error === 'no-speech') {
        setError('No speech detected. Please speak clearly and try again.');
      } else if (e.error === 'network') {
        setError('Network error during voice recognition. Please check your connection.');
      } else {
        setError(`Voice input error: ${e.error}`);
      }
    };

    recognition.onend = () => {
      setListening(false);
      recognitionRef.current = null;
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch (err) {
      setListening(false);
      setError('Failed to start voice input. Please try again.');
    }
  }, [isSupported, listening, onTranscript]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
    }
    setListening(false);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.abort();
      }
    };
  }, []);

  return (
    <div className="voice-container">
      <button
        className={`mini voice-btn ${listening ? 'recording' : ''}`}
        onClick={listening ? stopListening : startListening}
        disabled={disabled || !isSupported}
        title={
          !isSupported
            ? 'Voice input not supported in this browser'
            : listening
            ? 'Click to stop recording'
            : 'Click to start voice input'
        }
      >
        {listening ? <MicOff size={17} /> : <Mic size={17} />}
        {listening ? 'Stop' : 'Voice'}
      </button>
      {error && (
        <div className="voice-error">
          <AlertCircle size={12} />
          {error}
          <button className="voice-error-close" onClick={() => setError(null)}>×</button>
        </div>
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// File Attachment
// ─────────────────────────────────────────────────────────────────────────────

const ALLOWED_TYPES = [
  'application/pdf',
  'image/jpeg',
  'image/png',
  'image/tiff',
  'image/webp',
];
const MAX_SIZE_MB = 20;

function AttachButton({ pendingFile, setPendingFile, disabled }) {
  const fileInputRef = useRef(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);

  const handleFileSelect = useCallback(async (file) => {
    if (!file) return;
    setError(null);

    // Client-side validation
    if (!ALLOWED_TYPES.includes(file.type)) {
      setError(`Unsupported file type. Allowed: PDF, JPEG, PNG, TIFF, WebP`);
      return;
    }
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      setError(`File too large. Maximum size is ${MAX_SIZE_MB} MB.`);
      return;
    }
    if (file.size === 0) {
      setError('File is empty. Please select a valid file.');
      return;
    }

    setUploading(true);
    setPendingFile({ file, name: file.name, status: 'uploading', document_id: null });

    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('lang', 'eng');

      const data = await apiFetch('/api/documents/upload', {
        method: 'POST',
        body: formData,
      });

      setPendingFile({
        file,
        name: file.name,
        status: 'ready',
        document_id: data.document_id,
        preview: data.extracted_text_preview || '',
      });
    } catch (err) {
      setPendingFile(null);
      if (err.status === 413) {
        setError('File too large for the server. Please use a smaller file.');
      } else if (err.status === 415) {
        setError('Unsupported file type. Please use PDF or an image.');
      } else {
        setError(`Upload failed: ${err.message}`);
      }
    } finally {
      setUploading(false);
    }
  }, [setPendingFile]);

  const handleInputChange = (e) => {
    const file = e.target.files?.[0];
    if (file) handleFileSelect(file);
    // Reset input so same file can be re-selected
    e.target.value = '';
  };

  const removeFile = useCallback(() => {
    setPendingFile(null);
    setError(null);
  }, [setPendingFile]);

  return (
    <div className="attach-container">
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.jpg,.jpeg,.png,.tiff,.webp"
        style={{ display: 'none' }}
        onChange={handleInputChange}
      />

      {pendingFile ? (
        <div className="file-pill">
          {pendingFile.status === 'uploading' ? (
            <Loader2 size={13} className="spin" />
          ) : (
            <FileText size={13} />
          )}
          <span className="file-pill-name">{pendingFile.name}</span>
          {pendingFile.status === 'uploading' && <span className="file-pill-status">Uploading…</span>}
          {pendingFile.status === 'ready' && <CheckCircle2 size={11} color="#000000" />}
          <button className="file-pill-remove" onClick={removeFile} title="Remove file">×</button>
        </div>
      ) : (
        <button
          className="mini"
          onClick={() => fileInputRef.current?.click()}
          disabled={disabled || uploading}
          title="Attach a PDF or image document"
        >
          {uploading ? <Loader2 size={17} className="spin" /> : <Paperclip size={17} />}
          Attach
        </button>
      )}

      {error && (
        <div className="attach-error">
          <AlertCircle size={12} />
          {error}
          <button className="voice-error-close" onClick={() => setError(null)}>×</button>
        </div>
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Live Camera Capture Modal & OCR
// ─────────────────────────────────────────────────────────────────────────────

function CameraButton({ setPendingFile, disabled }) {
  const [active, setActive] = useState(false);
  const [stream, setStream] = useState(null);
  const [capturedBlob, setCapturedBlob] = useState(null);
  const [capturedPreview, setCapturedPreview] = useState(null);
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState(null);

  const videoRef = useRef(null);
  const canvasRef = useRef(null);

  const startCamera = async () => {
    setError(null);
    setCapturedBlob(null);
    setCapturedPreview(null);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setError('Camera access is not supported in this browser.');
      return;
    }
    try {
      const mediaStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } }
      });
      setStream(mediaStream);
      setActive(true);
    } catch (err) {
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        setError('Camera permission denied. Please allow camera access in browser settings.');
      } else {
        setError(`Camera error: ${err.message || err.name}`);
      }
    }
  };

  useEffect(() => {
    if (active && stream && videoRef.current) {
      videoRef.current.srcObject = stream;
      videoRef.current.play().catch(console.error);
    }
  }, [active, stream]);

  const stopCamera = useCallback(() => {
    if (stream) {
      stream.getTracks().forEach(track => track.stop());
      setStream(null);
    }
    setActive(false);
  }, [stream]);

  const captureFrame = () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas) return;

    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    canvas.toBlob((blob) => {
      if (!blob) return;
      setCapturedBlob(blob);
      setCapturedPreview(canvas.toDataURL('image/jpeg'));
    }, 'image/jpeg', 0.9);
  };

  const confirmUpload = async () => {
    if (!capturedBlob) return;
    setProcessing(true);
    setError(null);
    try {
      const file = new File([capturedBlob], `camera-scan-${Date.now()}.jpg`, { type: 'image/jpeg' });
      setPendingFile({ file, name: file.name, status: 'uploading', document_id: null });

      const formData = new FormData();
      formData.append('file', file);
      formData.append('lang', 'eng');

      const data = await apiFetch('/api/documents/upload', {
        method: 'POST',
        body: formData,
      });

      setPendingFile({
        file,
        name: file.name,
        status: 'ready',
        document_id: data.document_id,
        preview: data.extracted_text_preview || '',
      });

      stopCamera();
    } catch (err) {
      setError(`OCR failed: ${err.message}`);
      setPendingFile(null);
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div className="camera-container">
      <button
        className="mini camera-btn"
        onClick={startCamera}
        disabled={disabled}
        title="Capture document with live camera"
      >
        <Camera size={17} />
        Scan
      </button>

      {error && !active && (
        <div className="attach-error">
          <AlertCircle size={12} />
          {error}
          <button className="voice-error-close" onClick={() => setError(null)}>×</button>
        </div>
      )}

      {active && (
        <div className="camera-modal-backdrop">
          <div className="camera-modal">
            <div className="camera-modal-header">
              <h3>Camera Document Scan</h3>
              <button className="file-pill-remove" onClick={stopCamera}>×</button>
            </div>

            {error && <div className="attach-error"><AlertCircle size={12} />{error}</div>}

            <div className="camera-viewport">
              {!capturedPreview ? (
                <video ref={videoRef} playsInline autoPlay muted />
              ) : (
                <img src={capturedPreview} alt="Captured Document" />
              )}
              <canvas ref={canvasRef} style={{ display: 'none' }} />
            </div>

            <div className="camera-modal-actions">
              {!capturedPreview ? (
                <button className="mini" onClick={captureFrame}>
                  <Camera size={15} /> Capture Photo
                </button>
              ) : (
                <>
                  <button className="mini" onClick={() => setCapturedPreview(null)} disabled={processing}>
                    Retake
                  </button>
                  <button className="mini send" onClick={confirmUpload} disabled={processing}>
                    {processing ? <Loader2 size={15} className="spin" /> : <CheckCircle2 size={15} />}
                    {processing ? 'Processing OCR…' : 'Process OCR & Attach'}
                  </button>
                </>
              )}
              <button className="mini" onClick={stopCamera} disabled={processing}>Cancel</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Composer
// ─────────────────────────────────────────────────────────────────────────────

function Composer({ query, setQuery, send, pendingFile, setPendingFile, isLoading }) {
  const textareaRef = useRef(null);

  // Auto-resize textarea
  useEffect(() => {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = Math.min(ta.scrollHeight, 200) + 'px';
  }, [query]);

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!isLoading && query.trim()) send();
    }
  };

  const handleVoiceTranscript = useCallback((transcript) => {
    setQuery(prev => prev ? prev + ' ' + transcript : transcript);
    textareaRef.current?.focus();
  }, [setQuery]);

  const canSend = query.trim().length > 0 && !isLoading;

  return (
    <div className="composer">
      <textarea
        ref={textareaRef}
        value={query}
        onChange={e => setQuery(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Ask anything about BIS…"
        rows="1"
        disabled={isLoading}
      />
      <div className="composer-row">
        <div className="composer-tools">
          <AttachButton
            pendingFile={pendingFile}
            setPendingFile={setPendingFile}
            disabled={isLoading}
          />
          <CameraButton
            setPendingFile={setPendingFile}
            disabled={isLoading}
          />
          <VoiceButton
            onTranscript={handleVoiceTranscript}
            disabled={isLoading}
          />
        </div>
        <button
          className={`send ${!canSend ? 'send-disabled' : ''}`}
          onClick={() => !isLoading && send()}
          disabled={!canSend}
          title={isLoading ? 'Waiting for response…' : 'Send message'}
        >
          {isLoading ? <Loader2 size={18} className="spin" /> : <Send size={18} />}
        </button>
      </div>
    </div>
  );
}

import { detectLanguage, ttsService } from './services/ttsService';

// ─────────────────────────────────────────────────────────────────────────────
// TTS Listen button
// ─────────────────────────────────────────────────────────────────────────────

function ListenButton({ text, messageId, lang }) {
  const [ttsState, setTtsState] = useState('idle');
  const [voicesLoaded, setVoicesLoaded] = useState(false);
  const idRef = useRef(messageId || Math.random().toString());

  useEffect(() => {
    const handleStateChange = (state) => {
      if (ttsService.activeMessageId === idRef.current) {
        setTtsState(state);
      } else {
        setTtsState('idle');
      }
    };
    ttsService.onStateChange = handleStateChange;
    ttsService.onVoicesUpdated = () => setVoicesLoaded(prev => !prev);
    return () => {
      if (ttsService.activeMessageId === idRef.current) {
        ttsService.stop();
      }
    };
  }, []);

  const isSpeakingThis = ttsState === 'speaking' && ttsService.activeMessageId === idRef.current;
  const isPausedThis = ttsState === 'paused' && ttsService.activeMessageId === idRef.current;

  const handleListen = () => {
    if (!('speechSynthesis' in window)) return;

    if (isSpeakingThis) {
      ttsService.pause();
    } else if (isPausedThis) {
      ttsService.resume();
    } else {
      ttsService.speak(text, idRef.current, () => setTtsState('idle'), lang);
    }
  };

  const handleStop = (e) => {
    e.stopPropagation();
    ttsService.stop();
    setTtsState('idle');
  };

  const isSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;
  const targetLang = lang || detectLanguage(text);
  const hasVoice = isSupported && ttsService.hasMatchingVoice(targetLang);

  return (
    <div className="listen-btn-group" style={{ display: 'inline-flex', gap: '4px', alignItems: 'center' }}>
      <button
        onClick={handleListen}
        disabled={!isSupported || !hasVoice}
        style={{ opacity: !hasVoice ? 0.5 : 1, cursor: !hasVoice ? 'not-allowed' : 'pointer' }}
        title={
          !hasVoice
            ? `No native ${targetLang.toUpperCase()} voice installed on this device`
            : isSpeakingThis
            ? 'Pause speaking'
            : isPausedThis
            ? 'Resume speaking'
            : 'Listen to response'
        }
      >
        {isSpeakingThis ? <VolumeX size={14} /> : <Volume2 size={14} />}
        {isSpeakingThis ? 'Pause' : isPausedThis ? 'Resume' : 'Listen'}
      </button>
      {(isSpeakingThis || isPausedThis) && (
        <button
          onClick={handleStop}
          className="mini"
          style={{ padding: '2px 6px', fontSize: '11px' }}
          title="Stop audio playback"
        >
          Stop
        </button>
      )}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Home page
// ─────────────────────────────────────────────────────────────────────────────

function Home({ editing, positions, onPositionChange, query, setQuery, send, nav, pendingFile, setPendingFile, isLoading }) {
  return (
    <section className="home page">
      <div className="hero">
        <MovableItem id="home-intro" editing={editing} positions={positions} onPositionChange={onPositionChange}>
          <div className="hero-intro">
            <div className="trust">
              <CheckCircle2 size={14} />
              BIS STANDARDS & COMPLIANCE
              <span className="trust-sep" aria-hidden="true">·</span>
              <span className="trust-version">Version 1</span>
            </div>

            <h1>Standards, made clear.</h1>

            <p>
              Ask about BIS certification, testing and product requirements.
              Get guidance with source links.
            </p>
            <div className="hero-meta" aria-label="Capabilities">
              <span><b>01</b> Standards</span>
              <span><b>02</b> Certification</span>
              <span><b>03</b> Compliance</span>
            </div>
          </div>
        </MovableItem>

        <MovableItem id="home-composer" editing={editing} positions={positions} onPositionChange={onPositionChange}>
          <Composer
            query={query}
            setQuery={setQuery}
            send={send}
            pendingFile={pendingFile}
            setPendingFile={setPendingFile}
            isLoading={isLoading}
          />
        </MovableItem>

        <MovableItem id="home-guide-card" editing={editing} positions={positions} onPositionChange={onPositionChange}>
          <button className="guide-card" onClick={() => nav('guide')}>
            <div className="guide-icon"><Compass /></div>
            <div>
              <b>Not sure where to start?</b>
              <span>Let Sahayta guide you step-by-step.</span>
            </div>
            <ChevronRight />
          </button>
        </MovableItem>
      </div>
    </section>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Chat page
// ─────────────────────────────────────────────────────────────────────────────

function Chat({ editing, positions, onPositionChange, messages, query, setQuery, send, mode, setMode, retry, pendingFile, setPendingFile, isLoading,
               selectedModel, setSelectedModel, availableModels, modelsLoading }) {
  const messagesEndRef = useRef(null);
  const messagesContainerRef = useRef(null);
  const [userScrolled, setUserScrolled] = useState(false);
  const [modelPanelOpen, setModelPanelOpen] = useState(false);
  const modelPanelRef = useRef(null);

  // Model metadata — labels, descriptions, deployment type
  const MODEL_META = {
    auto: {
      label: 'Auto',
      description: 'Recommended',
      detail: 'Picks the best available model automatically',
      cloud: null,
    },
    gemini: {
      label: 'Gemini',
      description: 'Cloud · Fast · Best quality',
      detail: 'Google Gemini — cloud inference, requires internet',
      cloud: true,
    },
    'qwen-3b': {
      label: 'Qwen 2.5 3B',
      description: 'Local · Lightweight · Offline capable',
      detail: 'Runs locally via Ollama — no cloud required',
      cloud: false,
    },
    'qwen-7b': {
      label: 'Qwen 2.5 7B',
      description: 'Local · Higher quality · Offline capable',
      detail: 'Runs locally via Ollama — no cloud required',
      cloud: false,
    },
  };

  const modelAvailMap = Object.fromEntries((availableModels || []).map(m => [m.key, m.available]));
  const isModelDisabled = (key) => {
    if (key === 'auto') return false; // auto is always available
    if (!availableModels.length) return false; // still loading
    return modelAvailMap[key] === false;
  };

  // Close model panel when clicking outside
  useEffect(() => {
    if (!modelPanelOpen) return;
    const handler = (e) => {
      if (modelPanelRef.current && !modelPanelRef.current.contains(e.target)) {
        setModelPanelOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [modelPanelOpen]);

  // Auto-scroll to bottom when new messages arrive, unless user scrolled up
  useEffect(() => {
    if (!userScrolled) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, userScrolled]);

  const handleScroll = () => {
    const container = messagesContainerRef.current;
    if (!container) return;
    const isAtBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 80;
    setUserScrolled(!isAtBottom);
  };

  // Scroll to bottom when user sends (reset scroll lock)
  const handleSend = useCallback((text) => {
    setUserScrolled(false);
    send(text);
  }, [send]);

  const copyToClipboard = useCallback((text) => {
    navigator.clipboard?.writeText(text || '').catch(() => {
      // Fallback for browsers without clipboard API
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    });
  }, []);

  return (
    <section className="chat page">
      <MovableItem id="chat-header" editing={editing} positions={positions} onPositionChange={onPositionChange}>
        <div className="chat-header">
          <div>
            <span className="eyebrow">BIS Sahayta</span>
            <h2>Conversation</h2>
          </div>
          <div className="mode">
            <span>Response:</span>
            {['Simple', 'Short', 'Technical'].map(x => (
              <button
                className={mode === x ? 'selected' : ''}
                onClick={() => setMode(x)}
                key={x}
                disabled={isLoading}
              >
                {x}
              </button>
            ))}
          </div>
          {setSelectedModel && (() => {
          const current = MODEL_META[selectedModel] || MODEL_META.auto;
          const available = selectedModel === 'auto' ? true : !isModelDisabled(selectedModel);
          const isLoadingModels = modelsLoading;
          return (
            <div className="model-selector" ref={modelPanelRef}>
              <button
                className={`model-trigger ${modelPanelOpen ? 'open' : ''}`}
                onClick={() => !isLoading && setModelPanelOpen(o => !o)}
                disabled={isLoading}
                title={current.detail}
                aria-haspopup="listbox"
                aria-expanded={modelPanelOpen}
              >
                {selectedModel !== 'auto' && !isLoadingModels && (
                  <span className={`status-dot ${available ? 'online' : 'offline'}`} />
                )}
                <span className="model-trigger-label">{current.label}</span>
                <span className="model-trigger-caret">▾</span>
              </button>

              {modelPanelOpen && (
                <div className="model-panel" role="listbox" aria-label="Select AI model">
                  {['auto', 'gemini', 'qwen-3b', 'qwen-7b'].map(key => {
                    const m = MODEL_META[key];
                    const avail = key === 'auto' ? true : (!isLoadingModels && modelAvailMap[key] !== false);
                    const offline = key !== 'auto' && !isLoadingModels && modelAvailMap[key] === false;
                    return (
                      <button
                        key={key}
                        className={`model-option ${selectedModel === key ? 'selected' : ''} ${offline ? 'offline' : ''}`}
                        role="option"
                        aria-selected={selectedModel === key}
                        onClick={() => { setSelectedModel(key); setModelPanelOpen(false); }}
                      >
                        <span className="model-option-left">
                          {key !== 'auto' && (
                            <span className={`status-dot ${offline ? 'offline' : 'online'}`} />
                          )}
                          <span className="model-option-name">{m.label}</span>
                        </span>
                        <span className="model-option-right">
                          <span className="model-option-desc">{m.description}</span>
                          {key !== 'auto' && !isLoadingModels && (
                            <span className={`model-avail-badge ${offline ? 'offline' : 'online'}`}>
                              {offline ? 'Offline' : 'Online'}
                            </span>
                          )}
                          {isLoadingModels && key !== 'auto' && (
                            <span className="model-avail-badge loading">…</span>
                          )}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
            );
            })()}
          </div>
      </MovableItem>

      <MovableItem id="chat-messages" className="chat-messages-movable" editing={editing} positions={positions} onPositionChange={onPositionChange}>
          <div
            className="messages"
            ref={messagesContainerRef}
            onScroll={handleScroll}
          >
            {messages.length === 0 ? (
              <div className="empty">
                <MessageSquare size={34} />
                <h3>Start a BIS conversation</h3>
                <p>Ask a question and your answer will appear here.</p>
              </div>
            ) : (
              messages.map((m, i) => (
                <MovableItem
                  key={i}
                  id={`chat-message-${i}`}
                  editing={editing}
                  positions={positions}
                  onPositionChange={onPositionChange}
                >
                  <MessageBubble
                    message={m}
                    onCopy={copyToClipboard}
                    onRetry={retry}
                  />
                </MovableItem>
              ))
            )}
            <div ref={messagesEndRef} />
          </div>
      </MovableItem>

      {userScrolled && (
        <button
          className="scroll-to-bottom"
          onClick={() => {
            setUserScrolled(false);
            messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
          }}
        >
          ↓ Latest message
        </button>
      )}

      <MovableItem
        id="chat-composer"
        className="chat-composer"
        editing={editing}
        positions={positions}
        onPositionChange={onPositionChange}
      >
        <Composer
          query={query}
          setQuery={setQuery}
          send={handleSend}
          pendingFile={pendingFile}
          setPendingFile={setPendingFile}
          isLoading={isLoading}
        />
      </MovableItem>
    </section>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Message bubble
// ─────────────────────────────────────────────────────────────────────────────

function MessageBubble({ message: m, onCopy, onRetry }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    onCopy(m.text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className={'message ' + m.role}>
      <div className="avatar">{m.role === 'user' ? 'You' : 'BIS'}</div>
      <div className={`bubble ${m.error ? 'bubble-error' : ''}`}>
        {m.loading ? (
          <div className="typing">
            <span /><span /><span />Searching BIS knowledge…
          </div>
        ) : m.role === 'assistant' ? (
          <MarkdownContent text={m.text} />
        ) : (
          <div className="message-text">
            {m.text}
            {m.attachmentName && (
              <div className="msg-attachment">
                <FileText size={12} />
                <span>{m.attachmentName}</span>
              </div>
            )}
          </div>
        )}

        {m.error && (
          <div style={{ marginTop: '10px', display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <button className="mini" onClick={onRetry}>
              Retry Question
            </button>
          </div>
        )}

        {m.role === 'assistant' && !m.loading && !m.error && (
          <div className="answer-tools">
            <button onClick={handleCopy}>
              <Copy size={14} />{copied ? 'Copied!' : 'Copy'}
            </button>
            <ListenButton
              text={m.text}
              messageId={m.id || m.timestamp || m.text?.slice(0, 20)}
              lang={m.responseLang || m.lang}
            />
          </div>
        )}

        {m.role === 'assistant' && !m.loading && (m.sources?.length > 0) && (
          <div className="sources-list">
            <div className="sources-title">
              <CheckCircle2 size={14} />BIS sources
            </div>
            {m.sources.map((s, j) => {
              const sourceUrl = /^https?:\/\//i.test(s.url || '') ? s.url : '';
              return (
                <div className="source" key={j}>
                  <b>{s.title || s.document_id || 'BIS Standard'}</b>
                  <span>
                    {s.clause ? `Clause/Page ${s.clause}` : ''}
                    {s.snippet ? ` · ${s.snippet.slice(0, 120)}${s.snippet.length > 120 ? '…' : ''}` : ''}
                  </span>
                  {sourceUrl && (
                    <a href={sourceUrl} target="_blank" rel="noopener noreferrer">
                      Open official source <ChevronRight size={13} />
                    </a>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {m.role === 'assistant' && !m.loading && typeof m.relevance === 'number' && (
          <div className="confidence">
            Relevance: {Math.round(m.relevance * 100)}%
          </div>
        )}

        {m.role === 'assistant' && !m.loading && m.modelUsed && (() => {
          const MODEL_DISPLAY = {
            'gemini': 'Gemini',
            'qwen-3b': 'Qwen 2.5 3B',
            'qwen-7b': 'Qwen 2.5 7B',
            'mock': 'Mock (Dev)',
            'bis-live-catalogue': 'BIS catalogue',
            'public-rag-extractive': 'BIS document search',
            'demo-registry': 'Demo registry',
          };
          const displayName = MODEL_DISPLAY[m.modelUsed] || m.modelUsed;
          return (
            <div className={`model-attribution ${m.fallbackUsed ? 'fallback' : ''}`}
                 title={m.fallbackReason || `Answered by ${displayName}`}>
              {m.fallbackUsed
                ? `Fallback: ${displayName}`
                : `${displayName}`}
            </div>
          );
        })()}
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Requirements page
// ─────────────────────────────────────────────────────────────────────────────

function Requirements({ editing, positions, onPositionChange }) {
  const [category, setCategory] = useState('Toys');
  const [subCategory, setSubCategory] = useState('Plastic Toys');
  const [description, setDescription] = useState('');
  const [scale, setScale] = useState('unknown');
  const [isImported, setIsImported] = useState(false);
  const [lang, setLang] = useState('en');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const checkRequirements = async () => {
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const data = await apiFetch('/compliance/check?explain=true', {
        method: 'POST',
        body: JSON.stringify({
          category,
          sub_category: subCategory,
          description: description || `${subCategory} ${category}`,
          materials: [],
          intended_use: '',
          is_imported: isImported,
          manufacturer_scale: scale,
          lang: { lang_code: lang },
        }),
      });
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const primary = result?.qco_result;

  return (
    <section className="requirements-page page">
      <MovableItem id="requirements-header" editing={editing} positions={positions} onPositionChange={onPositionChange}>
        <div className="guide-head">
          <span className="eyebrow">PRODUCT REQUIREMENTS</span>
          <h2>Find applicable BIS requirements</h2>
          <p>Structured check against the current QCO demo database. Always verify the official order before action.</p>
        </div>
      </MovableItem>

      <div className="requirements-layout">
        <MovableItem id="requirements-form" editing={editing} positions={positions} onPositionChange={onPositionChange}>
          <div className="requirements-form">
          <label>Product category</label>
          <select
            value={category}
            onChange={e => {
              const nextCategory = e.target.value;
              setCategory(nextCategory);
              if (nextCategory.startsWith('Automotive')) setSubCategory('Passenger car');
            }}
          >
            <option>Toys</option>
            <option>Footwear</option>
            <option>Steel Products</option>
            <option>Solar PV</option>
            <option>Automotive vehicles &amp; components</option>
          </select>

          <label>Sub-category</label>
          <input
            value={subCategory}
            onChange={e => setSubCategory(e.target.value)}
            placeholder={category.startsWith('Automotive') ? 'e.g. passenger car, tyre, or brake component' : ''}
          />
          {category.startsWith('Automotive') && (
            <p className="requirements-note">
              Automotive is available for lookup, but the demo database has no automotive QCO records.
              A no-match result does not mean the product has no requirements.
            </p>
          )}

          <label>Product description</label>
          <textarea
            rows="4"
            value={description}
            onChange={e => setDescription(e.target.value)}
            placeholder={category.startsWith('Automotive')
              ? 'Example: passenger car, tyre, brake, or lighting component'
              : 'Example: reusable plastic toy for children'}
          />

          <div className="requirements-row">
            <div>
              <label>Manufacturer type</label>
              <select value={scale} onChange={e => setScale(e.target.value)}>
                <option value="unknown">Unknown</option>
                <option value="msme">MSME</option>
                <option value="large">Large manufacturer</option>
              </select>
            </div>
            <div>
              <label>Response language</label>
              <select value={lang} onChange={e => setLang(e.target.value)}>
                <option value="en">English</option>
                <option value="hi">Hindi</option>
              </select>
            </div>
          </div>

          <label className="check-row">
            <input type="checkbox" checked={isImported} onChange={e => setIsImported(e.target.checked)} />
            Imported product
          </label>

          <button className="primary requirements-submit" disabled={loading} onClick={checkRequirements}>
            {loading ? <Loader2 className="spin" /> : <Search />}
            Check requirements
          </button>
          {error && <div className="requirements-error"><AlertCircle /> {error}</div>}
          </div>
        </MovableItem>

        <MovableItem id="requirements-results" editing={editing} positions={positions} onPositionChange={onPositionChange}>
        {!result && (
          <div className="requirements-results requirements-empty-state">
            <div className="requirements-empty-icon"><FileText size={22} /></div>
            <span className="eyebrow">YOUR CHECK SUMMARY</span>
            <h3>Product requirements, made clearer.</h3>
            <p>
              Choose a category and describe your product. The checker will show any
              matching records in the demo database, along with registered requirements
              and source links.
            </p>
            <span className="requirements-empty-note">
              Coverage depends on the records currently available in the demo database.
            </span>
          </div>
        )}

        {result && (
          <div className="requirements-results">
            {primary?.applies ? (
              <>
                <div className="result-status">
                  <CheckCircle2 />
                  <div>
                    <span>Ranked result</span>
                    <b>{primary.standard_id}</b>
                  </div>
                  <em>{Math.round(primary.confidence * 100)}% confidence</em>
                </div>
                <h3>{primary.reasoning}</h3>
                <div className="source-card">
                  <b>Source</b>
                  <span>{primary.source.title}</span>
                  {primary.source.clause && <span>Clause: {primary.source.clause}</span>}
                  {primary.source.url && <a href={primary.source.url} target="_blank" rel="noreferrer">Open official source</a>}
                </div>

                <h4>Requirements</h4>
                <div className="requirements-list">
                  {(result.requirements || []).map((req, index) => (
                    <div className="requirement-item" key={`${req.requirement}-${index}`}>
                      <CheckCircle2 />
                      <div>
                        <b>{req.requirement}</b>
                        <span>{req.test_or_document} · {req.source.clause || 'Source registered'}</span>
                      </div>
                    </div>
                  ))}
                </div>

                {result.recommended_labs?.length > 0 && (
                  <>
                    <h4>Testing laboratories</h4>
                    <p>{result.recommended_labs.join(', ')}</p>
                  </>
                )}
              </>
            ) : (
              <div className="requirements-error">
                <AlertCircle />
                <div>
                  <p>{primary?.reasoning || 'No matching requirement could be verified in the current demo database.'}</p>
                  {primary?.source?.url && (
                    <a href={primary.source.url} target="_blank" rel="noreferrer">
                      Search the official BIS standards catalogue
                    </a>
                  )}
                </div>
              </div>
            )}

            {result.low_confidence_warning && (
              <div className="requirements-warning">
                Low-confidence match. Confirm applicability against the current official source.
              </div>
            )}
          </div>
        )}
        </MovableItem>
      </div>
    </section>
  );
}

// Guide page
// ─────────────────────────────────────────────────────────────────────────────

function Guide({ editing, positions, onPositionChange, onContinue }) {
  const [step, setStep] = useState(1);
  const [answers, setAnswers] = useState({});
  const [report, setReport] = useState(null);

  const qs = [
    'What are you trying to get help with?',
    'What product, service or activity is involved?',
    'What do you need right now?',
    'What would you like to do next?'
  ];

  const opts = [
    ['BIS certification', 'Find a standard', 'Testing / laboratory', 'Consumer complaint'],
    ['Food or water', 'Electrical product', 'Construction material', 'Other product'],
    ['Requirements', 'Documents', 'Fees / process', 'Explain a standard'],
    ['Show me the next steps', 'I want to ask another question']
  ];

  const makeReport = () => {
    const goal = answers[1] || 'BIS information';
    const product = answers[2] || 'Not specified';
    const need = answers[3] || 'General guidance';
    const next = answers[4] || 'Show me the next steps';

    setReport({
      goal, product, need, next,
      summary: `You are looking for help with ${goal.toLowerCase()} for ${product.toLowerCase()}, mainly around ${need.toLowerCase()}.`,
      chatContext: `Please guide me on ${goal} for ${product} focusing on ${need}.`
    });
  };

  if (report) {
    return (
      <section className="guide page">
        <MovableItem id="guide-report-header" editing={editing} positions={positions} onPositionChange={onPositionChange}>
          <div className="guide-head">
            <span className="eyebrow">GUIDE ME · REPORT</span>
            <h2>Your BIS guidance report</h2>
          </div>
        </MovableItem>
        <MovableItem id="guide-report-card" editing={editing} positions={positions} onPositionChange={onPositionChange}>
          <div className="report-card">
            <div className="report-top">
              <div className="report-icon"><CheckCircle2 /></div>
              <div>
                <b>Guidance summary</b>
                <p>{report.summary}</p>
              </div>
            </div>
            <div className="report-actions">
              <button onClick={() => setReport(null)}><ArrowLeft />Edit answers</button>
              <button className="primary" onClick={() => onContinue(report)}>
                Continue to Chat <ChevronRight />
              </button>
            </div>
          </div>
        </MovableItem>
      </section>
    );
  }

  return (
    <section className="guide page">
      <MovableItem id="guide-header" editing={editing} positions={positions} onPositionChange={onPositionChange}>
        <div className="guide-head">
          <span className="eyebrow">GUIDE ME</span>
          <h2>A simpler way to find your BIS path</h2>
        </div>
      </MovableItem>
      <MovableItem id="guide-wizard" editing={editing} positions={positions} onPositionChange={onPositionChange}>
        <div className="wizard">
        <div className="guide-progress">
          <div className="guide-progress-meta">
            <span>YOUR GUIDANCE PATH</span>
            <b>0{step}<i> / 04</i></b>
          </div>
          <div className="guide-progress-track">
            <span style={{ width: `${step * 25}%` }} />
          </div>
        </div>
        <h3>{qs[step - 1]}</h3>
        <div className="options">
          {opts[step - 1].map(o => (
            <button
              key={o}
              className={answers[step] === o ? 'chosen' : ''}
              onClick={() => setAnswers({ ...answers, [step]: o })}
            >
              {o} <ChevronRight size={17} />
            </button>
          ))}
        </div>
        <div className="wizard-actions">
          <button disabled={step === 1} onClick={() => setStep(step - 1)}><ArrowLeft />Back</button>
          {step < 4 ? (
            <button className="primary" disabled={!answers[step]} onClick={() => setStep(step + 1)}>
              Continue <ChevronRight />
            </button>
          ) : (
            <button className="primary" disabled={!answers[step]} onClick={makeReport}>
              Generate Report <ChevronRight />
            </button>
          )}
        </div>
        </div>
      </MovableItem>
    </section>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// History page
// ─────────────────────────────────────────────────────────────────────────────

function HistoryPage({ editing, positions, onPositionChange, sessions, loadSession, deleteSession }) {
  return (
    <section className="history-page page">
      <MovableItem id="history-header" editing={editing} positions={positions} onPositionChange={onPositionChange}>
        <div className="section-head">
          <div>
            <span className="eyebrow">YOUR ACTIVITY</span>
            <h2>Search & chat history</h2>
          </div>
        </div>
      </MovableItem>
      <div className="history-list">
        {sessions.length === 0 ? (
          <MovableItem id="history-empty" editing={editing} positions={positions} onPositionChange={onPositionChange}>
            <p style={{ color: 'var(--muted)' }}>No previous chat history found.</p>
          </MovableItem>
        ) : (
          sessions.map(c => (
            <MovableItem
              key={c.id}
              id={`history-session-${c.id}`}
              editing={editing}
              positions={positions}
              onPositionChange={onPositionChange}
            >
            <div className="history-card">
              <div className="history-icon"><MessageSquare /></div>
              <div className="history-content" onClick={() => loadSession(c.id)} style={{ cursor: 'pointer' }}>
                <b>{(c.preview || 'Chat session').slice(0, 60)}</b>
                <span>{new Date(c.updated_at).toLocaleString()}</span>
              </div>
              <button className="icon-btn danger" onClick={() => deleteSession(c.id)}>
                <Trash2 size={17} />
              </button>
            </div>
            </MovableItem>
          ))
        )}
      </div>
    </section>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Settings page
// ─────────────────────────────────────────────────────────────────────────────

function SettingsPage({ editing, positions, onPositionChange, theme, setTheme, settings, setSettings }) {
  const [backendStatus, setBackendStatus] = useState('Checking...');
  const [backendDetails, setBackendDetails] = useState(null);

  useEffect(() => {
    apiFetch('/api/health')
      .then(d => {
        setBackendStatus(d.status === 'ok' ? 'Backend connected' : 'Degraded');
      })
      .catch(() => setBackendStatus('Disconnected'));

    apiFetch('/api/ready')
      .then(d => setBackendDetails(d.checks))
      .catch(() => {});
  }, []);

  const voiceSupported = typeof window !== 'undefined' &&
    ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window);

  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;

  return (
    <section className="settings-page page">
      <MovableItem id="settings-header" editing={editing} positions={positions} onPositionChange={onPositionChange}>
        <div className="section-head">
          <div>
            <span className="eyebrow">PREFERENCES</span>
            <h2>Settings & accessibility</h2>
          </div>
        </div>
      </MovableItem>
      <div className="settings-grid">
        <MovableItem id="settings-appearance" {...{ editing, positions, onPositionChange }}>
          <Setting title="Appearance" desc="Switch between the light and dark themes.">
            <button className="toggle" onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}>
              <span className={theme !== 'light' ? 'on' : ''} />
              {theme === 'dark' ? 'Dark' : theme === 'light' ? 'Light' : 'B&W'}
            </button>
          </Setting>
        </MovableItem>

        <MovableItem id="settings-text-size" {...{ editing, positions, onPositionChange }}>
          <Setting title="Text size" desc="Use larger text for better readability.">
            <button className="toggle" onClick={() => setSettings(s => ({ ...s, large: !s.large }))}>
              <span className={settings.large ? 'on' : ''} />
              {settings.large ? 'Large text' : 'Normal text'}
            </button>
          </Setting>
        </MovableItem>

        <MovableItem id="settings-language" {...{ editing, positions, onPositionChange }}>
          <Setting title="Response language" desc="Preferred language for chat requests (translation requires Bhashini credentials).">
            <select
              className="setting-select"
              value={settings.lang || 'en'}
              onChange={e => setSettings(s => ({ ...s, lang: e.target.value }))}
              aria-label="Response language"
            >
              <option value="en">English</option>
              <option value="hi">Hindi</option>
              <option value="te">Telugu</option>
              <option value="ta">Tamil</option>
              <option value="bn">Bengali</option>
              <option value="mr">Marathi</option>
            </select>
          </Setting>
        </MovableItem>

        <MovableItem id="settings-version" {...{ editing, positions, onPositionChange }}>
          <Setting title="Release" desc="Current frontend & workspace release channel.">
            <span className="version-badge version-badge-lg">Version 1</span>
          </Setting>
        </MovableItem>

        <MovableItem id="settings-backend-status" {...{ editing, positions, onPositionChange }}>
          <Setting title="Backend connection" desc="Status from GET /api/health">
            <span className={`status ${backendStatus === 'Backend connected' ? 'connected' : 'error'}`}>
              <span />
              {backendStatus}
            </span>
          </Setting>
        </MovableItem>

        <MovableItem id="settings-voice-support" {...{ editing, positions, onPositionChange }}>
          <Setting title="Voice input (STT)" desc="Speech-to-text using browser Web Speech API.">
            <span className={`status ${voiceSupported ? 'connected' : 'error'}`}>
              <span />
              {voiceSupported ? 'Supported' : 'Not supported (use Chrome/Edge)'}
            </span>
          </Setting>
        </MovableItem>

        <MovableItem id="settings-tts-support" {...{ editing, positions, onPositionChange }}>
          <Setting title="Text-to-speech (TTS)" desc="Listen to AI responses using browser speech synthesis.">
            <span className={`status ${ttsSupported ? 'connected' : 'error'}`}>
              <span />
              {ttsSupported ? 'Supported' : 'Not supported in this browser'}
            </span>
          </Setting>
        </MovableItem>
      </div>
    </section>
  );
}

function Setting({ title, desc, children }) {
  return (
    <div className="setting">
      <div>
        <b>{title}</b>
        <p>{desc}</p>
      </div>
      {children}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Mount
// ─────────────────────────────────────────────────────────────────────────────

createRoot(document.getElementById('root')).render(<App />);