(function () {
  const toast = (message, type = 'info') => {
    const box = document.getElementById('toasts');
    if (!box) return;
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => {
      el.classList.add('leaving');
      setTimeout(() => el.remove(), 220);
    }, 3200);
  };

  const parseError = async (res) => {
    try {
      const data = await res.json();
      if (typeof data.detail === 'string') return data.detail;
      if (Array.isArray(data.detail)) {
        return data.detail.map((item) => item.msg || JSON.stringify(item)).join('; ');
      }
      return JSON.stringify(data);
    } catch (err) {
      return `请求失败（HTTP ${res.status}）`;
    }
  };

  const api = async (url, options = {}) => {
    const opts = { ...options };
    if (opts.body !== undefined && opts.body !== null &&
        !(opts.body instanceof FormData) && typeof opts.body !== 'string') {
      opts.headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
      opts.body = JSON.stringify(opts.body);
    }
    const res = await fetch(url, opts);
    if (!res.ok) {
      const error = new Error(await parseError(res));
      error.status = res.status;
      throw error;
    }
    if (res.status === 204) return null;
    const ct = res.headers.get('content-type') || '';
    return ct.includes('application/json') ? res.json() : res.text();
  };

  const confirmDialog = (message, title = '确认操作') => new Promise((resolve) => {
    const dialog = document.getElementById('confirm-dialog');
    const ok = dialog.querySelector('#confirm-ok');
    const cancel = dialog.querySelector('[data-confirm-cancel]');
    dialog.querySelector('#confirm-title').textContent = title;
    dialog.querySelector('#confirm-message').textContent = message;
    const finish = (value) => {
      ok.onclick = null;
      cancel.onclick = null;
      dialog.onclose = null;
      if (dialog.open) dialog.close();
      resolve(value);
    };
    ok.onclick = () => finish(true);
    cancel.onclick = () => finish(false);
    dialog.onclose = () => finish(false);
    dialog.showModal();
  });

  const openDialog = (id) => {
    const dialog = document.getElementById(id);
    if (dialog && !dialog.open) dialog.showModal();
  };

  const fmtDate = (value) => {
    if (!value) return '—';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return date.toLocaleString('zh-CN', { hour12: false });
  };

  const casePicker = (root) => {
    const search = root.querySelector('[data-case-search]');
    const options = [...root.querySelectorAll('[data-case-option]')];
    const checkboxes = () => [...root.querySelectorAll('[data-case-checkbox]')];
    const refresh = () => {
      const keyword = (search?.value || '').trim().toLowerCase();
      options.forEach((option) => {
        option.hidden = !!keyword && !option.dataset.search.includes(keyword);
      });
      const selected = checkboxes().filter((checkbox) => checkbox.checked).length;
      const count = root.querySelector('[data-case-count]');
      if (count) count.textContent = `${selected} / ${checkboxes().length} 已选择`;
    };
    search?.addEventListener('input', refresh);
    root.querySelector('[data-case-select-all]')?.addEventListener('click', () => {
      checkboxes().forEach((checkbox) => { checkbox.checked = true; });
      refresh();
    });
    root.querySelector('[data-case-clear]')?.addEventListener('click', () => {
      checkboxes().forEach((checkbox) => { checkbox.checked = false; });
      refresh();
    });
    root.addEventListener('change', (event) => {
      if (event.target.matches('[data-case-checkbox]')) refresh();
    });
    refresh();
    return { getSelected: () => checkboxes().filter((checkbox) => checkbox.checked).map((checkbox) => Number(checkbox.value)) };
  };

  document.addEventListener('click', (event) => {
    const opener = event.target.closest('[data-open-dialog]');
    if (opener) openDialog(opener.dataset.openDialog);
    const closer = event.target.closest('[data-close-dialog]');
    if (closer) {
      const dialog = closer.closest('dialog');
      if (dialog) dialog.close();
    }
  });

  document.querySelectorAll('dialog:not([data-managed-close])').forEach((dialog) => {
    dialog.addEventListener('click', (event) => {
      if (event.target === dialog) dialog.close();
    });
  });

  document.addEventListener('DOMContentLoaded', () => {
    const logoutBtn = document.getElementById('logout-btn');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', async () => {
        try {
          await fetch('/api/v1/auth/logout', { method: 'POST' });
        } finally {
          location.href = '/login';
        }
      });
    }
  });

  window.TDF = { toast, api, confirm: confirmDialog, openDialog, fmtDate, casePicker };
})();
