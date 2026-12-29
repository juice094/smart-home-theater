(async () => {
  document.getElementById('ai-fab')?.click();
  await new Promise(r => setTimeout(r, 300));
  document.getElementById('ai-settings-btn')?.click();
  await new Promise(r => setTimeout(r, 300));
  for (let i = 0; i < 20 && !window.AIAssistant._providers.length; i++) {
    await new Promise(r => setTimeout(r, 100));
  }
  const sel = document.getElementById('ai-provider-select');
  if (sel) {
    sel.value = 'deepseek';
    sel.dispatchEvent(new Event('change', {bubbles: true}));
  }
  for (let i = 0; i < 50; i++) {
    await new Promise(r => setTimeout(r, 100));
    const modelSelect = document.getElementById('ai-model');
    const opts = modelSelect ? Array.from(modelSelect.options).map(o => o.value).filter(v => v && v !== '__custom__') : [];
    if (opts.length > 0) break;
  }
  const modelSelect = document.getElementById('ai-model');
  const status = document.getElementById('ai-settings-status');
  return JSON.stringify({
    providersLen: window.AIAssistant._providers.length,
    providerValue: sel ? sel.value : null,
    modelRowDisplay: document.getElementById('ai-settings-model')?.style.display,
    modelOptions: modelSelect ? Array.from(modelSelect.options).map(o => o.value) : null,
    status: status ? status.textContent : null,
  });
})()
