// WhatsConnect – Main JavaScript

document.addEventListener('DOMContentLoaded', () => {
  // ===== Sidebar toggle =====
  const sidebarToggle = document.getElementById('sidebarToggle');
  const sidebar       = document.getElementById('sidebar');
  const mainWrapper   = document.getElementById('mainWrapper');

  // Create overlay
  const overlay = document.createElement('div');
  overlay.className = 'sidebar-overlay';
  document.body.appendChild(overlay);

  if (sidebarToggle) {
    sidebarToggle.addEventListener('click', () => {
      if (window.innerWidth <= 768) {
        sidebar.classList.toggle('open');
        overlay.classList.toggle('show');
      } else {
        const collapsed = sidebar.style.transform === 'translateX(-100%)';
        if (collapsed) {
          sidebar.style.transform = '';
          mainWrapper.style.marginLeft = 'var(--sidebar-width)';
        } else {
          sidebar.style.transform = 'translateX(-100%)';
          mainWrapper.style.marginLeft = '0';
        }
      }
    });
  }

  overlay.addEventListener('click', () => {
    sidebar.classList.remove('open');
    overlay.classList.remove('show');
  });

  // ===== Auto-dismiss alerts =====
  document.querySelectorAll('.alert:not(.alert-permanent)').forEach(el => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(el);
      if (bsAlert) bsAlert.close();
    }, 6000);
  });

  // ===== Confirm delete modals =====
  document.querySelectorAll('[data-confirm]').forEach(btn => {
    btn.addEventListener('click', e => {
      const msg = btn.dataset.confirm || 'Are you sure?';
      if (!confirm(msg)) e.preventDefault();
    });
  });

  // ===== Contact edit modal population =====
  document.querySelectorAll('[data-contact-edit]').forEach(btn => {
    btn.addEventListener('click', async () => {
      const id = btn.dataset.contactEdit;
      const res = await fetch(`/contacts/${id}/json/`);
      const data = await res.json();
      const form = document.getElementById('editContactForm');
      if (!form) return;
      form.action = `/contacts/${id}/edit/`;
      form.querySelector('[name="name"]').value  = data.name;
      form.querySelector('[name="phone"]').value = data.phone;
      form.querySelector('[name="email"]').value = data.email;
      form.querySelector('[name="tags"]').value  = data.tags;
      const catSel = form.querySelector('[name="category"]');
      if (catSel) catSel.value = data.category || '';
      const notesTa = form.querySelector('[name="notes"]');
      if (notesTa) notesTa.value = data.notes;
      const activeChk = form.querySelector('[name="is_active"]');
      if (activeChk) activeChk.checked = data.is_active;
    });
  });

  // ===== Template preview =====
  const templateSelect = document.getElementById('id_template');
  if (templateSelect) {
    templateSelect.addEventListener('change', async () => {
      const id = templateSelect.value;
      if (!id) return;
      const res = await fetch(`/templates/${id}/json/`);
      const data = await res.json();
      const contentField = document.getElementById('id_content');
      if (contentField) contentField.value = data.content;
      updatePreview(data.content);
    });
  }

  // ===== Live message preview =====
  const contentField = document.getElementById('id_content');
  const previewBox   = document.getElementById('messagePreview');
  if (contentField && previewBox) {
    contentField.addEventListener('input', () => updatePreview(contentField.value));
  }

  function updatePreview(text) {
    if (!previewBox) return;
    previewBox.textContent = text || 'Your message will appear here...';
  }

  // ===== OTP copy button =====
  document.querySelectorAll('[data-copy-otp]').forEach(btn => {
    btn.addEventListener('click', () => {
      const code = btn.dataset.copyOtp;
      navigator.clipboard.writeText(code).then(() => {
        btn.textContent = 'Copied!';
        setTimeout(() => btn.textContent = 'Copy', 1500);
      });
    });
  });

  // ===== Chart.js global defaults =====
  if (typeof Chart !== 'undefined') {
    const isDark = document.documentElement.dataset.theme !== 'light';
    Chart.defaults.color = isDark ? '#8b949e' : '#6b7280';
    Chart.defaults.borderColor = isDark ? '#30363d' : '#e5e7eb';
    Chart.defaults.font.family = 'Inter, system-ui, sans-serif';
    Chart.defaults.font.size = 12;
    Chart.defaults.plugins.legend.labels.padding = 16;
    Chart.defaults.plugins.legend.labels.usePointStyle = true;
  }

  // ===== Tooltip init =====
  document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(el => {
    new bootstrap.Tooltip(el, { trigger: 'hover' });
  });

  // ===== Fade-in-up on stat cards =====
  document.querySelectorAll('.stat-card').forEach((card, i) => {
    card.style.animationDelay = `${i * 60}ms`;
    card.classList.add('fade-in-up');
  });
});

// ===== Chatbot Simulator =====
function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    document.cookie.split(';').forEach(cookie => {
      cookie = cookie.trim();
      if (cookie.startsWith(name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
      }
    });
  }
  return cookieValue;
}

function initChatbotSimulator(botPk, csrfToken) {
  let sessionId = null;
  const messagesEl = document.getElementById('chatMessages');
  const inputEl    = document.getElementById('chatInput');
  const sendBtn    = document.getElementById('chatSendBtn');

  // Always use cookie-based CSRF (most reliable for AJAX)
  const getCSRF = () => getCookie('csrftoken') || csrfToken;

  function appendMessage(content, sender, quickReplies = []) {
    const now  = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const wrap = document.createElement('div');
    wrap.style.cssText = `display:flex;flex-direction:column;align-items:${sender === 'user' ? 'flex-end' : 'flex-start'};margin-bottom:4px`;

    // Sanitize content — replace newlines with <br>
    const safeContent = content
      .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
      .replace(/\n/g, '<br>');

    let html = `<div class="chat-bubble ${sender}">
      ${safeContent}
      <div class="time">${now}</div>
    </div>`;

    if (quickReplies && quickReplies.length) {
      html += '<div class="quick-replies">';
      quickReplies.forEach(r => {
        const safeR = r.replace(/'/g, "\\'").replace(/"/g, '&quot;');
        html += `<button class="quick-reply-btn" onclick="sendQuickReply('${safeR}')">${r}</button>`;
      });
      html += '</div>';
    }

    wrap.innerHTML = html;
    messagesEl.appendChild(wrap);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function showTyping() {
    removeTyping();
    const wrap = document.createElement('div');
    wrap.id = 'typingWrap';
    wrap.style.cssText = 'display:flex;flex-direction:column;align-items:flex-start;margin-bottom:4px';
    wrap.innerHTML = `<div class="chat-bubble bot" id="typingIndicator" style="padding:10px 14px">
      <span style="display:inline-flex;gap:4px;align-items:center">
        <span style="width:7px;height:7px;border-radius:50%;background:var(--text-muted);animation:blink 1s infinite 0s"></span>
        <span style="width:7px;height:7px;border-radius:50%;background:var(--text-muted);animation:blink 1s infinite .2s"></span>
        <span style="width:7px;height:7px;border-radius:50%;background:var(--text-muted);animation:blink 1s infinite .4s"></span>
      </span>
    </div>`;
    messagesEl.appendChild(wrap);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function removeTyping() {
    const el = document.getElementById('typingWrap');
    if (el) el.remove();
  }

  async function sendMessage(text) {
    text = text.trim();
    if (!text) return;
    if (inputEl) inputEl.value = '';

    appendMessage(text, 'user');
    showTyping();

    try {
      const res = await fetch(`/chatbot/${botPk}/chat/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCSRF(),
          'X-Requested-With': 'XMLHttpRequest',
        },
        body: JSON.stringify({ message: text, session_id: sessionId }),
        credentials: 'same-origin',
      });

      removeTyping();

      if (!res.ok) {
        const errText = await res.text();
        console.error('Chat API error:', res.status, errText);
        appendMessage(`⚠️ Error ${res.status}: Could not reach the bot. Please refresh and try again.`, 'bot');
        return;
      }

      const data = await res.json();
      sessionId  = data.session_id;
      appendMessage(data.response || bot.fallback_message, 'bot', data.quick_replies || []);

    } catch (err) {
      removeTyping();
      console.error('Chat fetch error:', err);
      appendMessage('⚠️ Network error. Please check your connection and try again.', 'bot');
    }
  }

  // Add blink animation
  if (!document.getElementById('blinkStyle')) {
    const style = document.createElement('style');
    style.id = 'blinkStyle';
    style.textContent = '@keyframes blink { 0%,100%{opacity:.3} 50%{opacity:1} }';
    document.head.appendChild(style);
  }

  if (sendBtn) sendBtn.addEventListener('click', () => sendMessage(inputEl ? inputEl.value : ''));
  if (inputEl) {
    inputEl.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage(inputEl.value);
      }
    });
  }

  window.sendQuickReply = (text) => sendMessage(text);
}
