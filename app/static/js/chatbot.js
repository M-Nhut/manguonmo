/* ==========================================================================
   BiT-11 AI CHATBOT CONTROLLER (Gemini 3.5 Flash + Animated SVG Mascot)
   - Personalized bootstrap from live SQLite DB
   - Safe XSS-escaped Markdown-lite renderer (bold, code, SQL blocks, lists)
   - Clickable extracted Lesson / Exam / Feature deep-link cards
   - Mascot mood controller: idle | thinking | happy
   ========================================================================== */

(function () {
  const STORAGE_KEY = 'tin11_bit11_chat_v1';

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

    // 1. Extract fenced code blocks first so they aren't mangled
    const codeBlocks = [];
    const withPlaceholders = text.replace(/```(?:[a-zA-Z0-9_-]+)?\n?([\s\S]*?)```/g, (_, code) => {
      const idx = codeBlocks.length;
      codeBlocks.push(`<pre><code>${escapeHtml(code.trim())}</code></pre>`);
      return `@@CODEBLOCK_${idx}@@`;
    });

    // 2. Escape remaining HTML safely
    let html = escapeHtml(withPlaceholders);

    // 3. Inline code & bold
    html = html.replace(/`([^`\n]+)`/g, '<code>$1</code>');
    html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');

    // 4. Bullet lists & line breaks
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
    const chipsBox = document.getElementById('tin11-chatbot-chips');
    const form = document.getElementById('tin11-chatbot-form');
    const input = document.getElementById('tin11-chatbot-input');
    const sendBtn = document.getElementById('tin11-chatbot-send');
    const tierBadge = document.getElementById('tin11-chatbot-tier');
    const modelBadge = document.getElementById('tin11-chatbot-model');
    const mascots = root.querySelectorAll('.bit11-mascot-svg');

    let isOpen = false;
    let isSending = false;
    let bootstrapped = false;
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
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(history.slice(-16)));
      } catch (_e) {
        // Ignore private browsing quota errors
      }
    };

    const loadSession = () => {
      try {
        const raw = sessionStorage.getItem(STORAGE_KEY);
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

    const renderChips = (chips) => {
      if (!chipsBox) return;
      chipsBox.innerHTML = '';
      (chips || []).slice(0, 4).forEach((label) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'bit11-chip';
        btn.textContent = label;
        btn.addEventListener('click', () => {
          if (isSending) return;
          sendUserMessage(label);
        });
        chipsBox.appendChild(btn);
      });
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

    const fetchBootstrap = async (forceGreeting) => {
      try {
        const res = await fetch(`/api/chatbot/bootstrap?path=${encodeURIComponent(window.location.pathname)}`);
        if (!res.ok) return;
        const data = await res.json();
        if (tierBadge && data.tier) tierBadge.textContent = `Hồ sơ: ${data.tier}`;
        if (modelBadge && data.model) modelBadge.textContent = data.model.replace('gemini-', 'Gemini ');
        if (data.blocked) {
          root.style.display = 'none';
          return;
        }
        renderChips(data.suggestions || []);
        if (forceGreeting || history.length === 0) {
          msgList.innerHTML = '';
          history = [{ role: 'bot', text: data.greeting, links: [] }];
          appendMessage('bot', data.greeting, []);
          saveSession();
        }
        bootstrapped = true;
      } catch (_err) {
        if (history.length === 0) {
          appendMessage('bot', 'Xin chào! Mình là **BiT-11**, trợ lý học tập Tin Học 11. Bạn cần mình hỗ trợ gì nào?', []);
        }
      }
    };

    const setOpen = (nextOpen) => {
      isOpen = Boolean(nextOpen);
      panel.classList.toggle('is-open', isOpen);
      panel.setAttribute('aria-hidden', isOpen ? 'false' : 'true');
      fab.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      if (isOpen) {
        setMascotMood('happy', 1100);
        if (!bootstrapped) {
          fetchBootstrap(history.length === 0);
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

        if (Array.isArray(data.suggestions) && data.suggestions.length) {
          renderChips(data.suggestions);
        }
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

    // Restore prior session messages if any
    history = loadSession();
    if (history.length > 0) {
      history.forEach((h) => appendMessage(h.role, h.text, h.links));
    }

    fab.addEventListener('click', () => setOpen(!isOpen));
    closeBtn.addEventListener('click', () => setOpen(false));
    resetBtn.addEventListener('click', () => {
      history = [];
      sessionStorage.removeItem(STORAGE_KEY);
      fetchBootstrap(true);
      setMascotMood('happy', 900);
    });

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
  }

  document.addEventListener('DOMContentLoaded', initChatbot);
})();
