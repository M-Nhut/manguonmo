/* ==========================================================================
   BiT-11 AI CHATBOT CONTROLLER v2 (Chibi Humanoid Robot + Exam Alert Toast)
   - No quick-chip clutter inside chat drawer
   - Proactive floating exam reminder bubble + pending count badge on load
   - User-scoped sessionStorage history + safe XSS Markdown renderer
   ========================================================================== */

(function () {
  const BASE_STORAGE_KEY = 'tin11_bit11_chat_v2';
  const TOAST_DISMISS_KEY = 'tin11_bit11_exam_toast_dismissed_v2';

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function renderSafeMarkdown(rawText) {
    const text = String(rawText || '').trim();
    if (!text) return '';

    const codeBlocks = [];
    const withPlaceholders = text.replace(/```(?:[a-zA-Z0-9_-]+)?\n?([\s\S]*?)```/g, (_, code) => {
      const idx = codeBlocks.length;
      codeBlocks.push(`<pre><code>${escapeHtml(code.trim())}</code></pre>`);
      return `@@CODEBLOCK_${idx}@@`;
    });

    let html = escapeHtml(withPlaceholders);
    html = html.replace(/`([^`\n]+)`/g, '<code>$1</code>');
    html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');

    const lines = html.split('\n');
    const out = [];
    let inList = false;
    for (const line of lines) {
      const m = line.match(/^\s*[-*•]\s+(.*)$/);
      if (m) {
        if (!inList) {
          out.push('<ul>');
          inList = true;
        }
        out.push(`<li>${m[1]}</li>`);
      } else {
        if (inList) {
          out.push('</ul>');
          inList = false;
        }
        if (line.trim() === '') {
          out.push('<br>');
        } else {
          out.push(`<div>${line}</div>`);
        }
      }
    }
    if (inList) out.push('</ul>');

    let joined = out.join('');
    codeBlocks.forEach((block, i) => {
      joined = joined.replace(`@@CODEBLOCK_${i}@@`, block);
    });
    return joined;
  }

  function initChatbot() {
    const root = document.getElementById('tin11-chatbot-root');
    if (!root) return;
    if (document.body.classList.contains('exam-focus-mode')) return;

    const fab = document.getElementById('tin11-chatbot-fab');
    const panel = document.getElementById('tin11-chatbot-panel');
    const closeBtn = document.getElementById('tin11-chatbot-close');
    const resetBtn = document.getElementById('tin11-chatbot-reset');
    const msgList = document.getElementById('tin11-chatbot-messages');
    const form = document.getElementById('tin11-chatbot-form');
    const input = document.getElementById('tin11-chatbot-input');
    const sendBtn = document.getElementById('tin11-chatbot-send');
    const tierBadge = document.getElementById('tin11-chatbot-tier');
    const mascots = root.querySelectorAll('.bit11-mascot-svg');
    const pageUserId = root.getAttribute('data-user-id') || 'guest';
    const BOOT_CACHE_KEY = `tin11_bit11_boot_v3_${pageUserId}`;
    const BOOT_TTL_MS = 90000;

    // Proactive Exam Reminder Elements
    const pendingBadge = document.getElementById('tin11-pending-badge');
    const examToast = document.getElementById('tin11-exam-toast');
    const toastMsg = document.getElementById('tin11-toast-msg');
    const toastSub = document.getElementById('tin11-toast-sub');
    const toastLink = document.getElementById('tin11-toast-link');
    const toastAskBtn = document.getElementById('tin11-toast-ask');
    const toastCloseBtn = document.getElementById('tin11-toast-close');

    let isOpen = false;
    let isSending = false;
    let bootstrapData = null;
    let storageKey = BASE_STORAGE_KEY;
    let history = [];

    const setMascotMood = (mood, revertMs) => {
      mascots.forEach((m) => m.setAttribute('data-mood', mood));
      if (revertMs) {
        setTimeout(() => {
          if (!isSending) {
            mascots.forEach((m) => m.setAttribute('data-mood', 'idle'));
          }
        }, revertMs);
      }
    };

    const saveSession = () => {
      try {
        sessionStorage.setItem(storageKey, JSON.stringify(history.slice(-16)));
      } catch (_e) {
        // Ignore storage errors
      }
    };

    const loadSession = () => {
      try {
        const raw = sessionStorage.getItem(storageKey);
        if (!raw) return [];
        const parsed = JSON.parse(raw);
        return Array.isArray(parsed) ? parsed : [];
      } catch (_e) {
        return [];
      }
    };

    const scrollBottom = () => {
      if (msgList) msgList.scrollTop = msgList.scrollHeight;
    };

    const hideExamToast = (rememberDismiss) => {
      if (examToast) examToast.classList.add('hidden');
      if (rememberDismiss) {
        try {
          sessionStorage.setItem(TOAST_DISMISS_KEY, '1');
        } catch (_e) {}
      }
    };

    const appendMessage = (role, text, links) => {
      const row = document.createElement('div');
      row.className = `bit11-msg-row ${role === 'user' ? 'is-user' : 'is-bot'}`;

      const bubble = document.createElement('div');
      bubble.className = 'bit11-bubble';
      if (role === 'user') {
        bubble.textContent = text;
      } else {
        bubble.innerHTML = renderSafeMarkdown(text);
      }
      row.appendChild(bubble);

      if (role !== 'user' && Array.isArray(links) && links.length > 0) {
        const linkWrap = document.createElement('div');
        linkWrap.className = 'bit11-links';
        links.forEach((item) => {
          const a = document.createElement('a');
          a.className = 'bit11-link-card';
          a.href = item.url || '#';
          const info = document.createElement('div');
          const t = document.createElement('div');
          t.className = 'bit11-link-title';
          t.textContent = item.title || 'Mở liên kết';
          const s = document.createElement('div');
          s.className = 'bit11-link-sub';
          s.textContent = item.subtitle || 'Xem chi tiết trên web';
          info.appendChild(t);
          info.appendChild(s);

          const arrow = document.createElement('span');
          arrow.setAttribute('aria-hidden', 'true');
          arrow.style.color = '#0D9488';
          arrow.style.fontWeight = '800';
          arrow.textContent = '→';

          a.appendChild(info);
          a.appendChild(arrow);
          linkWrap.appendChild(a);
        });
        row.appendChild(linkWrap);
      }

      msgList.appendChild(row);
      scrollBottom();
    };

    const showTyping = () => {
      const row = document.createElement('div');
      row.id = 'bit11-typing-row';
      row.className = 'bit11-msg-row is-bot';
      row.innerHTML = '<div class="bit11-typing" aria-label="BiT-11 đang trả lời"><span></span><span></span><span></span></div>';
      msgList.appendChild(row);
      scrollBottom();
    };

    const hideTyping = () => {
      const t = document.getElementById('bit11-typing-row');
      if (t) t.remove();
    };

    const renderStoredOrGreeting = (forceGreeting) => {
      msgList.innerHTML = '';
      if (!forceGreeting) {
        history = loadSession();
      } else {
        history = [];
      }
      if (history.length > 0) {
        history.forEach((h) => appendMessage(h.role, h.text, h.links));
      } else if (bootstrapData && bootstrapData.greeting) {
        history = [{ role: 'bot', text: bootstrapData.greeting, links: [] }];
        appendMessage('bot', bootstrapData.greeting, []);
        saveSession();
      }
    };

    const applyBootstrapData = (data) => {
      bootstrapData = data;

      if (data.blocked) {
        root.style.display = 'none';
        return;
      }

      // Scope sessionStorage to current user role + display name
      const userSig = `${data.role || 'guest'}_${data.display_name || 'anon'}`;
      storageKey = `${BASE_STORAGE_KEY}_${userSig}`;

      if (tierBadge && data.tier) tierBadge.textContent = `Hồ sơ: ${data.tier}`;

      // Proactive Floating Reminder for Pending Exams!
      const pendingCount = Number(data.pending_exams_count || 0);
      const pendingList = Array.isArray(data.pending_exams) ? data.pending_exams : [];
      if (pendingCount > 0 && pendingBadge) {
        pendingBadge.textContent = pendingCount > 9 ? '9+' : String(pendingCount);
        pendingBadge.classList.remove('hidden');

        let dismissed = false;
        try {
          dismissed = sessionStorage.getItem(TOAST_DISMISS_KEY) === '1';
        } catch (_e) {}

        if (!dismissed && !isOpen && examToast && toastMsg) {
          toastMsg.innerHTML = `Bạn còn <strong>${pendingCount} bài kiểm tra</strong> chưa làm!`;
          if (toastSub && pendingList[0]) {
            toastSub.textContent = `Đề gần nhất: ${pendingList[0].title}`;
          }
          if (toastLink) {
            toastLink.href = pendingList[0] ? pendingList[0].url : '/exams';
          }
          setTimeout(() => {
            if (!isOpen && examToast) {
              examToast.classList.remove('hidden');
              setMascotMood('alert', 2200);
            }
          }, 900);
        }
      }
    };

    const fetchBootstrapOnLoad = async () => {
      try {
        // Use short-lived sessionStorage cache to avoid hammering DB on every page navigation
        const cachedRaw = sessionStorage.getItem(BOOT_CACHE_KEY);
        if (cachedRaw) {
          const cached = JSON.parse(cachedRaw);
          if (cached && cached.data && (Date.now() - cached.ts) < BOOT_TTL_MS) {
            applyBootstrapData(cached.data);
            return;
          }
        }
      } catch (_e) {}

      try {
        const res = await fetch(`/api/chatbot/bootstrap?path=${encodeURIComponent(window.location.pathname)}`);
        if (!res.ok) return;
        const data = await res.json();
        applyBootstrapData(data);
        try {
          sessionStorage.setItem(BOOT_CACHE_KEY, JSON.stringify({ ts: Date.now(), data }));
        } catch (_e) {}
      } catch (_err) {
        // Silent fail if offline
      }
    };

    const setOpen = (nextOpen) => {
      isOpen = Boolean(nextOpen);
      panel.classList.toggle('is-open', isOpen);
      panel.setAttribute('aria-hidden', isOpen ? 'false' : 'true');
      fab.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      if (isOpen) {
        hideExamToast(false);
        setMascotMood('happy', 1100);
        if (msgList.children.length === 0) {
          renderStoredOrGreeting(false);
        }
        setTimeout(() => input && input.focus(), 120);
      }
    };

    const sendUserMessage = async (text) => {
      const msg = String(text || '').trim();
      if (!msg || isSending) return;
      isSending = true;
      sendBtn.disabled = true;
      input.value = '';

      appendMessage('user', msg);
      const historyForApi = history.slice(-8).map((h) => ({ role: h.role, text: h.text }));
      history.push({ role: 'user', text: msg });
      saveSession();

      setMascotMood('thinking');
      showTyping();

      try {
        const res = await fetch('/api/chatbot', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message: msg,
            history: historyForApi,
            current_path: window.location.pathname,
          }),
        });
        const data = await res.json();
        hideTyping();

        const reply = data.reply || data.error || 'Xin lỗi, BiT-11 chưa nhận được phản hồi. Bạn thử lại nhé!';
        const links = Array.isArray(data.links) ? data.links : [];
        appendMessage('bot', reply, links);
        history.push({ role: 'bot', text: reply, links });
        saveSession();

        if (tierBadge && data.tier) tierBadge.textContent = `Hồ sơ: ${data.tier}`;
        setMascotMood('happy', 1500);
      } catch (_err) {
        hideTyping();
        appendMessage('bot', 'Không thể kết nối máy chủ ngay lúc này. Vui lòng kiểm tra mạng và thử lại nhé!', []);
        setMascotMood('idle');
      } finally {
        isSending = false;
        sendBtn.disabled = false;
        if (isOpen && input) input.focus();
      }
    };

    // Bind events
    fab.addEventListener('click', () => setOpen(!isOpen));
    closeBtn.addEventListener('click', () => setOpen(false));
    resetBtn.addEventListener('click', () => {
      sessionStorage.removeItem(storageKey);
      renderStoredOrGreeting(true);
      setMascotMood('happy', 900);
    });

    if (toastCloseBtn) {
      toastCloseBtn.addEventListener('click', () => hideExamToast(true));
    }
    if (toastAskBtn) {
      toastAskBtn.addEventListener('click', () => {
        hideExamToast(true);
        setOpen(true);
        sendUserMessage('Tôi có bài kiểm tra nào chưa làm không?');
      });
    }

    form.addEventListener('submit', (e) => {
      e.preventDefault();
      sendUserMessage(input.value);
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && isOpen) {
        setOpen(false);
        fab.focus();
      }
    });

    // Proactively check DB for pending exams & learner profile on page load
    fetchBootstrapOnLoad();
  }

  document.addEventListener('DOMContentLoaded', initChatbot);
})();
