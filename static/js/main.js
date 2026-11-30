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
function initChatbotSimulator(botPk, csrfToken) {
  let sessionId = null;
  const messagesEl = document.getElementById('chatMessages');
  const inputEl    = document.getElementById('chatInput');
  const sendBtn    = document.getElementById('chatSendBtn');

  function appendMessage(content, sender, quickReplies = []) {
    const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const wrap = document.createElement('div');
    wrap.style.display = 'flex';
    wrap.style.flexDirection = 'column';
    wrap.style.alignItems = sender === 'user' ? 'flex-end' : 'flex-start';

    let html = `<div class="chat-bubble ${sender}">
      ${content.replace(/\n/g, '<br>')}
      <div class="time">${now}</div>
    </div>`;

    if (quickReplies.length) {
      html += '<div class="quick-replies">';
      quickReplies.forEach(r => {
        html += `<button class="quick-reply-btn" onclick="sendQuickReply('${r.replace(/'/g, "\\'")}')">${r}</button>`;
      });
      html += '</div>';
    }

    wrap.innerHTML = html;
    messagesEl.appendChild(wrap);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  async function sendMessage(text) {
    if (!text.trim()) return;
    appendMessage(text, 'user');
    inputEl.value = '';

    // Typing indicator
    const typing = document.createElement('div');
    typing.className = 'chat-bubble bot';
    typing.id = 'typingIndicator';
    typing.innerHTML = '<span class="typing-dots"><span>.</span><span>.</span><span>.</span></span>';
    messagesEl.appendChild(typing);
    messagesEl.scrollTop = messagesEl.scrollHeight;

    try {
      const res = await fetch(`/chatbot/${botPk}/chat/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ message: text, session_id: sessionId }),
      });
      const data = await res.json();
      document.getElementById('typingIndicator')?.remove();
      sessionId = data.session_id;
      appendMessage(data.response, 'bot', data.quick_replies || []);
    } catch (err) {
      document.getElementById('typingIndicator')?.remove();
      appendMessage('Error connecting to bot. Please try again.', 'bot');
    }
  }

  if (sendBtn) sendBtn.addEventListener('click', () => sendMessage(inputEl.value));
  if (inputEl) {
    inputEl.addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(inputEl.value); }
    });
  }

  window.sendQuickReply = (text) => sendMessage(text);
}
