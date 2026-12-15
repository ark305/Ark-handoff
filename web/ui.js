'use strict';
const form = document.querySelector('#ask'), field = document.querySelector('#question');
const result = document.querySelector('#result'), status = document.querySelector('#progress');
const submit = form.querySelector('button[type=submit]');
function el(tag, text, parent) {
  const node = document.createElement(tag); node.textContent = text; parent.append(node); return node;
}
document.querySelector('#fresh').addEventListener('click', () => {
  result.replaceChildren(); result.hidden = true; status.textContent = 'Fresh view. No conversation history is sent to memory.'; field.focus();
});
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  submit.disabled = true; result.hidden = true; result.replaceChildren();
  status.textContent = 'Retrieving project evidence from Cognee…';
  try {
    const response = await fetch('/api/ask', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({question:field.value})});
    const data = await response.json();
    if (!response.ok) throw new Error(data.reason || 'Could not query memory.');
    el('h2', data.status, result);
    if (data.reason) el('p', data.reason, result);
    const cols = el('div', '', result); cols.className = 'columns';
    for (const [title, items] of [['Already received', data.received], ['Still needed', data.needed]]) {
      const col = el('div', '', cols); el('h3', title, col); const ul = el('ul','',col);
      for (const item of items || []) el('li', item, ul);
    }
    if (data.draft) {
      el('h3', 'Unsent client follow-up', result); el('pre',data.draft,result);
      const copy = el('button','Copy draft',result); copy.type='button';
      copy.onclick = async () => {
        try { await navigator.clipboard.writeText(data.draft); copy.textContent='Copied'; }
        catch { copy.textContent='Select draft text to copy'; }
      };
    }
    for (const [source, excerpts] of Object.entries(data.evidence || {})) {
      const item = el('details','',result); el('summary','Retrieved source: ' + source,item);
      el('pre',excerpts.join('\n\n'),item);
    }
    if ((data.graph_context || []).length) {
      const graph = el('details','',result); el('summary','Cognee graph context',graph);
      el('pre',data.graph_context.join('\n\n'),graph);
    }
    result.hidden = false; status.textContent = '';
  } catch (error) { status.textContent = error.message; }
  finally { submit.disabled = false; }
});
